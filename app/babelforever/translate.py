"""Translation through a single OpenAI-compatible API (Groq) and the translator pipeline (S1, S4, S5)."""
from __future__ import annotations

import collections
import http.client
import json
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Callable, Protocol

USER_AGENT = "BabelForever/0.2"
LANGUAGE_NAMES = {"es": "Spanish", "en": "English", "pt": "Portuguese", "fr": "French", "de": "German",
                  "ru": "Russian", "it": "Italian"}

# WoW escape sequences that must never be translated: coloured links, plain links, textures, colour codes,
# and "%t", the target's name in the player's own phrases (filled in by the addon when sent).
_PROTECTED_RE = re.compile(
    r"%t"
    r"|\|c[0-9a-fA-F]{8}\|H.*?\|h.*?\|h\|r"
    r"|\|H.*?\|h.*?\|h"
    r"|\|T.*?\|t"
    r"|\|c[0-9a-fA-F]{8}"
    r"|\|r"
)
_SLANG = {
    "lfg": "looking for group",
    "lfm": "looking for more",
    "wts": "want to sell",
    "wtb": "want to buy",
    "ty": "thank you",
    "np": "no problem",
    "brb": "be right back",
    "afk": "away from keyboard",
    "heals": "healer",
    "dps": "damage dealer",
    "tank": "tank",
}
_SLANG_RE = re.compile(r"\b(" + "|".join(_SLANG) + r")\b", re.IGNORECASE)


class EngineError(Exception):
    """An engine could not translate. Messages never include the API key.

    retry_after (seconds) is set on HTTP 429: the model's rate limit was reached.
    """

    def __init__(self, message: str = "", retry_after: float | None = None):
        super().__init__(message)
        self.retry_after = retry_after


class TranslationFailed(Exception):
    pass


@dataclass(frozen=True)
class Result:
    text: str
    source: str


@dataclass(frozen=True)
class Translation:
    original: str
    text: str
    source: str
    engine: str
    already_own: bool = False
    cached: bool = False


class Engine(Protocol):
    def translate(self, text: str, target: str) -> Result: ...


Fetch = Callable[[urllib.request.Request, float], bytes]


DEFAULT_COOLDOWN = 60.0  # seconds a rate-limited model is skipped when the API does not say how long


class Body(bytes):
    """A response body that also carries the response headers (lower-case names)."""

    def __new__(cls, raw: bytes, headers=None):
        body = super().__new__(cls, raw)
        body.headers = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
        return body


def _remaining(raw) -> int | None:
    """Requests left today, from Groq's x-ratelimit-remaining-requests header (None when absent)."""
    try:
        return int(getattr(raw, "headers", {}).get("x-ratelimit-remaining-requests", ""))
    except (TypeError, ValueError):
        return None


def default_fetch(request: urllib.request.Request, timeout: float) -> bytes:
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return Body(response.read(), dict(response.headers.items()))
    except urllib.error.HTTPError as exc:
        retry_after = None
        if exc.code == 429:
            try:
                retry_after = float(exc.headers.get("retry-after", ""))
            except (TypeError, ValueError, AttributeError):
                retry_after = None
            retry_after = retry_after if retry_after is not None else DEFAULT_COOLDOWN
        raise EngineError(f"HTTP {exc.code}", retry_after) from None
    except (OSError, http.client.HTTPException, ValueError) as exc:
        # URLError, timeouts, SSL errors, IncompleteRead, InvalidURL... never escape as raw exceptions.
        reason = getattr(exc, "reason", exc)
        if isinstance(reason, (socket.timeout, TimeoutError)):
            raise EngineError("tiempo agotado") from None
        raise EngineError("sin conexión") from None


def _loads(raw: bytes):
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise EngineError("respuesta no válida") from None


class ApiEngine:
    """OpenAI-compatible chat completions (Groq, Gemini...)."""

    def __init__(self, base_url: str, model: str, key: str, timeout: float, fetch: Fetch = default_fetch,
                 reasoning_effort: str = ""):
        self.base_url, self.model, self._key, self.timeout, self.fetch = base_url.rstrip("/"), model, key, timeout, fetch
        self.reasoning_effort = reasoning_effort
        self.remaining: int | None = None  # requests left today, as the API last reported

    def __repr__(self):
        return f"ApiEngine(base_url={self.base_url!r}, model={self.model!r})"

    def list_models(self) -> list[str]:
        if not self._key:
            raise EngineError("sin clave de API")
        try:
            request = urllib.request.Request(f"{self.base_url}/models", headers={
                "Authorization": f"Bearer {self._key}", "User-Agent": USER_AGENT})
        except ValueError:
            raise EngineError("la URL de la API no es válida (revisa base_url)") from None
        data = _loads(self.fetch(request, self.timeout))
        try:
            return sorted(str(m["id"]) for m in data["data"])
        except (KeyError, TypeError):
            raise EngineError("respuesta no válida") from None

    def translate(self, text: str, target: str) -> Result:
        if not self._key:
            raise EngineError("sin clave de API")
        language = LANGUAGE_NAMES.get(target, target)
        system = (
            f"You translate World of Warcraft chat messages into {language}. "
            'Reply only with a JSON object: {"source": "<ISO 639-1 code of the original language>", '
            '"translation": "<the translation>"}. Keep player names, numbers and tokens like {0} unchanged. '
            "Keep the tone and meaning of gamer slang. No explanations."
        )
        body = {
            "model": self.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": text}],
        }
        if self.reasoning_effort:
            body["reasoning_effort"] = self.reasoning_effort
        try:
            request = urllib.request.Request(
                f"{self.base_url}/chat/completions",
                data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {self._key}",
                         "User-Agent": USER_AGENT},
                method="POST",
            )
        except ValueError:
            raise EngineError("la URL de la API no es válida (revisa base_url)") from None
        raw = self.fetch(request, self.timeout)
        left = _remaining(raw)
        if left is not None:
            self.remaining = left
        data = _loads(raw)
        try:
            content = data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError, AttributeError):
            raise EngineError("respuesta no válida") from None
        content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content)
        answer = _loads(content.encode("utf-8"))
        translation = answer.get("translation") if isinstance(answer, dict) else None
        source = answer.get("source") if isinstance(answer, dict) else None
        if not isinstance(translation, str) or not isinstance(source, str):
            raise EngineError("respuesta no válida")
        return Result(translation, source.lower())



class RateLimiter:
    """At most `per_minute` acquisitions in any 60 s window; waits instead of rejecting."""

    def __init__(self, per_minute: int, clock=time.monotonic, sleep=time.sleep):
        self.per_minute, self.clock, self.sleep = max(1, per_minute), clock, sleep
        self._stamps: collections.deque[float] = collections.deque()

    def acquire(self) -> None:
        while True:
            now = self.clock()
            while self._stamps and now - self._stamps[0] >= 60.0:
                self._stamps.popleft()
            if len(self._stamps) < self.per_minute:
                self._stamps.append(now)
                return
            self.sleep(60.0 - (now - self._stamps[0]))


def worth_translating(text: str) -> bool:
    return any(ch.isalpha() for ch in _PROTECTED_RE.sub("", text or ""))


def protect(text: str) -> tuple[str, list[str]]:
    links: list[str] = []

    def keep(match):
        links.append(match.group(0))
        return "{" + str(len(links) - 1) + "}"

    return _PROTECTED_RE.sub(keep, text), links


def restore(text: str, links: list[str]) -> str:
    for i, link in enumerate(links):
        token = "{" + str(i) + "}"
        text = text.replace(token, link) if token in text else text.rstrip() + " " + link
    return text


def expand_slang(text: str) -> str:
    return _SLANG_RE.sub(lambda m: _SLANG[m.group(1).lower()], text)


class Translator:
    def __init__(self, engines: list[tuple[str, Engine]], my_lang: str, limiter: RateLimiter, cache_size: int = 500,
                 their_lang: str = "en", clock=time.monotonic):
        self.engines, self.my_lang, self.their_lang, self.limiter = engines, my_lang, their_lang, limiter
        self.clock = clock
        self._resting: dict[str, float] = {}  # engine name -> when its rate limit resets
        self.cache_size = cache_size
        # (target, text with link placeholders) -> Translation whose text still has the placeholders,
        # so a hit restores the links of the message being translated, not those of the cached one.
        self._cache: collections.OrderedDict[tuple[str, str], Translation] = collections.OrderedDict()

    def remaining_today(self) -> int | None:
        """Translations left today: the sum over the models that reported it, None when none did."""
        known = [r for r in (getattr(engine, "remaining", None) for _, engine in self.engines) if isinstance(r, int)]
        return sum(known) if known else None

    def usage_by_model(self) -> list[tuple[str, int | None, bool]]:
        """Per model: name, requests left today (None until it reports them) and whether its limit has it resting."""
        now = self.clock()
        return [(name, getattr(engine, "remaining", None), self._resting.get(name, 0.0) > now)
                for name, engine in self.engines]

    def translate_reply(self, text: str, lang: str | None = None) -> Translation | None:
        """The player's own text, into `lang` (/pt, /fr...) or the other players' language (/en)."""
        return self.translate(text, target=lang or self.their_lang)

    def translate(self, text: str, target: str | None = None) -> Translation | None:
        """Into `target` (default: my language). already_own means the text was already in `target`."""
        target = target or self.my_lang
        if not worth_translating(text):
            return None
        protected, links = protect(text)
        # Slang shortcuts are English; the player's own Spanish replies go as typed.
        prepared = expand_slang(protected) if target == self.my_lang else protected
        key = (target, prepared)
        hit = self._cache.get(key)
        if hit is not None:
            self._cache.move_to_end(key)
            translated = text if hit.already_own else restore(hit.text, links)
            return Translation(text, translated, hit.source, hit.engine, hit.already_own, cached=True)
        errors = []
        for name, engine in self.engines:
            if self._resting.get(name, 0.0) > self.clock():
                errors.append(f"{name}: límite de uso alcanzado")
                continue
            self.limiter.acquire()
            try:
                result = engine.translate(prepared, target)
            except EngineError as exc:
                if exc.retry_after is not None:  # rate limited: skip this model until it resets
                    self._resting[name] = self.clock() + (exc.retry_after or DEFAULT_COOLDOWN)
                errors.append(f"{name}: {exc}")
                continue
            except Exception:  # noqa: BLE001 - an engine bug must not stop the others; no details (may hold URLs)
                errors.append(f"{name}: error inesperado")
                continue
            already_own = result.source == target
            translated = text if already_own else restore(result.text, links)
            translation = Translation(text, translated, result.source, name, already_own)
            self._cache[key] = Translation(prepared, result.text, result.source, name, already_own)
            if len(self._cache) > self.cache_size:
                self._cache.popitem(last=False)
            return translation
        raise TranslationFailed("; ".join(errors) or "no hay motores configurados")


def reasoning_effort_for(model: str, configured: str) -> str:
    """Qwen models only accept "none" or "default"; "none" is also their fastest for chat."""
    return "none" if model.startswith("qwen/") else configured


def build_engine(cfg, model: str | None = None) -> ApiEngine:
    model = model or cfg.api.model
    return ApiEngine(cfg.api.base_url, model, cfg.api.key, cfg.timeout,
                     reasoning_effort=reasoning_effort_for(model, cfg.api.reasoning_effort))


def build_translator(cfg) -> Translator:
    """The OpenAI-compatible API (Groq): the main model, then the reserve models when one hits its limit.
    Without a key it reports "sin clave de API"."""
    models = [cfg.api.model] + [m for m in cfg.api.fallback_models if m != cfg.api.model]
    engines = [(model.split("/")[-1], build_engine(cfg, model)) for model in dict.fromkeys(models)]
    return Translator(engines, cfg.my_lang, RateLimiter(cfg.requests_per_minute), their_lang=cfg.their_lang)
