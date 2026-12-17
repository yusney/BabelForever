"""Program configuration (S3) and API key handling (S2).

The key comes from BABELFOREVER_API_KEY or from config.toml; it is never printed or kept in repr.
"""
from __future__ import annotations

import os
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ENV_KEY = "BABELFOREVER_API_KEY"

TEMPLATE = """\
# BabelForever: configuración. Este archivo guarda tu clave: no lo compartas.

# Tu idioma y el de los demás jugadores.
my_lang = "es"
their_lang = "en"

# Segundos de espera por traducción y peticiones máximas por minuto.
timeout = 5
requests_per_minute = 30

# Subtítulos: muestra cada traducción al momento en una franja encima del juego
# (puedes moverla con el ratón). Pon false para no usarlos.
subtitles = true

[api]
# Groq: la API más rápida. Crea tu clave gratis en https://console.groq.com
base_url = "https://api.groq.com/openai/v1"
model = "openai/gpt-oss-20b"
# Razonamiento del modelo: "low" es más barato y igual de rápido para traducir chat.
reasoning_effort = "low"
# Modelos de reserva: se usan cuando el principal llega a su límite diario
# (en la cuenta gratis de Groq, 100 traducciones al día por modelo). Pon [] para no usarlos.
fallback_models = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"]
# Pega tu clave entre las comillas (o usa la variable BABELFOREVER_API_KEY).
key = ""
"""


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class ApiSettings:
    base_url: str = "https://api.groq.com/openai/v1"
    model: str = "openai/gpt-oss-20b"
    reasoning_effort: str = "low"
    # Used in order when the main model hits its daily limit (free Groq accounts: 100 requests a day per model).
    fallback_models: tuple[str, ...] = ("openai/gpt-oss-120b", "qwen/qwen3.8-27b")
    key: str = field(default="", repr=False)


@dataclass(frozen=True)
class Config:
    my_lang: str = "es"
    their_lang: str = "en"
    timeout: float = 5.0
    requests_per_minute: int = 30
    subtitles: bool = True
    api: ApiSettings = field(default_factory=ApiSettings)


def default_path() -> Path:
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home())) / "babelforever" / "config.toml"
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "babelforever" / "config.toml"


def load(path: Path | None = None, env=os.environ) -> Config:
    path = path or default_path()
    data: dict = {}
    if path.exists():
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8-sig"))  # Notepad may add a BOM
        except (tomllib.TOMLDecodeError, UnicodeDecodeError, OSError):
            # Never include the file content: it may hold the key.
            raise ConfigError(f"No puedo leer {path}: revisa que el formato TOML sea correcto.") from None
    try:
        return _build(data, env)
    except ConfigError:
        raise
    except (TypeError, ValueError, AttributeError):
        raise ConfigError(f"Hay un valor con formato incorrecto en {path} (números, listas, true/false o la sección [api]).") from None


def _models(value) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)) or not all(isinstance(m, str) for m in value):
        raise TypeError("fallback_models")
    return tuple(m.strip() for m in value if m.strip())


def _build(data: dict, env) -> Config:
    api_data = data.get("api", {})
    if not isinstance(api_data, dict):
        raise TypeError("api")
    defaults = ApiSettings()
    api = ApiSettings(
        base_url=str(api_data.get("base_url", defaults.base_url)).rstrip("/"),
        model=str(api_data.get("model", defaults.model)),
        reasoning_effort=str(api_data.get("reasoning_effort", defaults.reasoning_effort)),
        fallback_models=_models(api_data.get("fallback_models", defaults.fallback_models)),
        key=_key(env.get(ENV_KEY) or api_data.get("key", "")),
    )
    return Config(
        my_lang=str(data.get("my_lang", "es")),
        their_lang=str(data.get("their_lang", "en")),
        timeout=float(data.get("timeout", 5.0)),
        requests_per_minute=int(data.get("requests_per_minute", 30)),
        subtitles=_flag(data.get("subtitles", True), "subtitles"),
        api=api,
    )


def _flag(value, name: str) -> bool:
    if not isinstance(value, bool):
        raise TypeError(name)
    return value


def _key(value) -> str:
    if not isinstance(value, str):
        raise TypeError("key")
    return value.strip()


def write_template(path: Path | None = None) -> bool:
    """Creates the commented template with owner-only permissions. Never overwrites."""
    path = path or default_path()
    if path.exists() or path.is_symlink():
        return False
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(TEMPLATE)
    return True
