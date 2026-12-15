"""Translation engines and the translator pipeline (S1, S4, S5)."""
from __future__ import annotations

import collections
import html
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
LANGUAGE_NAMES = {"es": "Spanish", "en": "English"}

# WoW escape sequences that must never be translated: coloured links, plain links, textures, colour codes.
_PROTECTED_RE = re.compile(
    r"\|c[0-9a-fA-F]{8}\|H.*?\|h.*?\|h\|r"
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
    """An engine could not translate. Messages never include the API key."""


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


def default_fetch(request: urllib.request.Request, timeout: float) -> bytes:
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        raise EngineError(f"HTTP {exc.code}") from None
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

    def __init__(self, base_url: str, model: str, key: str, timeout: float, fetch: Fetch = default_fetch):
        self.base_url, self.model, self._key, self.timeout, self.fetch = base_url.rstrip("/"), model, key, timeout, fetch

    def __repr__(self):
        return f"ApiEngine(base_url={self.base_url!r}, model={self.model!r})"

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
        data = _loads(self.fetch(request, self.timeout))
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


class GoogleEngine:
    URL = "https://translate.googleapis.com/translate_a/single"

    def __init__(self, timeout: float, fetch: Fetch = default_fetch):
        self.timeout, self.fetch = timeout, fetch

    def translate(self, text: str, target: str) -> Result:
        query = urllib.parse.urlencode({"client": "gtx", "sl": "auto", "tl": target, "dt": "t", "q": text})
        request = urllib.request.Request(f"{self.URL}?{query}", headers={"User-Agent": USER_AGENT})
        data = _loads(self.fetch(request, self.timeout))
        try:
            translated = "".join(segment[0] for segment in data[0] if segment and segment[0])
            source = str(data[2])
        except (IndexError, TypeError):
            raise EngineError("respuesta no válida") from None
        return Result(translated, source.lower())


class MyMemoryEngine:
    URL = "https://api.mymemory.translated.net/get"

    def __init__(self, their_lang: str, timeout: float, fetch: Fetch = default_fetch):
        self.their_lang, self.timeout, self.fetch = their_lang, timeout, fetch

    def translate(self, text: str, target: str) -> Result:
        query = urllib.parse.urlencode({"q": text, "langpair": f"{self.their_lang}|{target}"})
        request = urllib.request.Request(f"{self.URL}?{query}", headers={"User-Agent": USER_AGENT})
        data = _loads(self.fetch(request, self.timeout))
        if not isinstance(data, dict) or data.get("quotaFinished") or data.get("responseStatus") != 200:
            raise EngineError("cuota agotada o error del servicio")
        translated = (data.get("responseData") or {}).get("translatedText")
        if not isinstance(translated, str):
            raise EngineError("respuesta no válida")
        return Result(html.unescape(translated), self.their_lang)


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
    def __init__(self, engines: list[tuple[str, Engine]], my_lang: str, limiter: RateLimiter, cache_size: int = 500):
        self.engines, self.my_lang, self.limiter = engines, my_lang, limiter
        self.cache_size = cache_size
        self._cache: collections.OrderedDict[str, Translation] = collections.OrderedDict()

    def translate(self, text: str) -> Translation | None:
        if not worth_translating(text):
            return None
        protected, links = protect(text)
        prepared = expand_slang(protected)
        hit = self._cache.get(prepared)
        if hit is not None:
            self._cache.move_to_end(prepared)
            return Translation(text, hit.text, hit.source, hit.engine, hit.already_own, cached=True)
        errors = []
        for name, engine in self.engines:
            self.limiter.acquire()
            try:
                result = engine.translate(prepared, self.my_lang)
            except EngineError as exc:
                errors.append(f"{name}: {exc}")
                continue
            except Exception:  # noqa: BLE001 - an engine bug must not stop the others; no details (may hold URLs)
                errors.append(f"{name}: error inesperado")
                continue
            already_own = result.source == self.my_lang
            translated = text if already_own else restore(result.text, links)
            translation = Translation(text, translated, result.source, name, already_own)
            self._cache[prepared] = translation
            if len(self._cache) > self.cache_size:
                self._cache.popitem(last=False)
            return translation
        raise TranslationFailed("; ".join(errors) or "no hay motores configurados")


def build_engine(name: str, cfg) -> Engine:
    if name == "api":
        return ApiEngine(cfg.api.base_url, cfg.api.model, cfg.api.key, cfg.timeout)
    if name == "google":
        return GoogleEngine(cfg.timeout)
    if name == "mymemory":
        return MyMemoryEngine(cfg.their_lang, cfg.timeout)
    raise ValueError(name)


def build_translator(cfg) -> Translator:
    """Engines in configured order; the API engine is left out when there is no key."""
    engines = [(name, build_engine(name, cfg)) for name in cfg.engines if name != "api" or cfg.api.key]
    return Translator(engines, cfg.my_lang, RateLimiter(cfg.requests_per_minute))
