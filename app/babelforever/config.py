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
KNOWN_ENGINES = ("api", "google", "mymemory")

TEMPLATE = """\
# BabelForever: configuración. Este archivo guarda tu clave: no lo compartas.

# Tu idioma y el de los demás jugadores.
my_lang = "es"
their_lang = "en"

# Orden de los motores de traducción: api (con clave), google, mymemory.
engines = ["api", "google", "mymemory"]

# Segundos de espera por traducción y peticiones máximas por minuto.
timeout = 5
requests_per_minute = 30

[api]
# Groq (por defecto). Para Gemini usa:
#   base_url = "https://generativelanguage.googleapis.com/v1beta/openai"
base_url = "https://api.groq.com/openai/v1"
model = "llama-3.3-70b-versatile"
# Pega tu clave entre las comillas (o usa la variable BABELFOREVER_API_KEY).
key = ""
"""


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class ApiSettings:
    base_url: str = "https://api.groq.com/openai/v1"
    model: str = "llama-3.3-70b-versatile"
    key: str = field(default="", repr=False)


@dataclass(frozen=True)
class Config:
    my_lang: str = "es"
    their_lang: str = "en"
    engines: tuple[str, ...] = KNOWN_ENGINES
    timeout: float = 5.0
    requests_per_minute: int = 30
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
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError, OSError):
            # Never include the file content: it may hold the key.
            raise ConfigError(f"No puedo leer {path}: revisa que el formato TOML sea correcto.") from None
    try:
        return _build(data, env)
    except ConfigError:
        raise
    except (TypeError, ValueError, AttributeError):
        raise ConfigError(f"Hay un valor con formato incorrecto en {path} (números, listas o la sección [api]).") from None


def _build(data: dict, env) -> Config:
    api_data = data.get("api", {})
    if not isinstance(api_data, dict):
        raise TypeError("api")
    engines = tuple(data.get("engines", KNOWN_ENGINES))
    unknown = [e for e in engines if e not in KNOWN_ENGINES]
    if unknown:
        raise ConfigError(f"Motor desconocido en la configuración: {', '.join(unknown)}. "
                          f"Válidos: {', '.join(KNOWN_ENGINES)}.")
    defaults = ApiSettings()
    api = ApiSettings(
        base_url=str(api_data.get("base_url", defaults.base_url)).rstrip("/"),
        model=str(api_data.get("model", defaults.model)),
        key=_key(env.get(ENV_KEY) or api_data.get("key", "")),
    )
    return Config(
        my_lang=str(data.get("my_lang", "es")),
        their_lang=str(data.get("their_lang", "en")),
        engines=engines,
        timeout=float(data.get("timeout", 5.0)),
        requests_per_minute=int(data.get("requests_per_minute", 30)),
        api=api,
    )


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
