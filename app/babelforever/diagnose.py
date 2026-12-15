"""`babelforever diagnostico` (phase 5 S3): checks everything the program needs and explains it in Spanish.

The API key is never shown: checks only say whether it is set.
"""
from __future__ import annotations

import importlib
import os
import re
import shutil
import stat
import sys
from dataclasses import dataclass
from pathlib import Path

from . import config, translate

TOOLS = ("xdotool", "xclip")


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str
    required: bool = True


def game_record_path() -> Path:
    """File where instalar.sh writes the game folder (one line)."""
    return config.default_path().parent / "juego"


def check_python(version=sys.version_info) -> Check:
    text = ".".join(str(part) for part in version[:3])
    if tuple(version[:2]) >= (3, 11):
        return Check("Python", True, text)
    return Check("Python", False, f"{text}: hace falta 3.11 o más nuevo.")


PIP_NAMES = {"python3-pil": "pillow"}


def check_module(module: str, name: str, package: str, system: str = sys.platform) -> Check:
    try:
        importlib.import_module(module)
    except ImportError:
        if system == "win32":
            if module == "tkinter":
                return Check(name, False, "falta. Reinstala Python marcando la opción «tcl/tk and IDLE».")
            return Check(name, False, f"falta. Instálalo con: py -m pip install {PIP_NAMES.get(package, package)}")
        return Check(name, False, f"falta. Instálalo con: sudo apt install {package}")
    return Check(name, True, "instalado")


def check_session(env=os.environ) -> Check:
    session = env.get("XDG_SESSION_TYPE", "").lower()
    if session == "wayland":
        return Check("Sesión gráfica", False, "Wayland no está admitido: entra en la sesión «Xorg» o «X11».")
    return Check("Sesión gráfica", True, session.upper() or "X11 (no se pudo confirmar)")


def check_tools(which=shutil.which) -> Check:
    missing = [tool for tool in TOOLS if which(tool) is None]
    if missing:
        return Check("Teclas y portapapeles", False,
                     f"faltan {', '.join(missing)}. Instálalos con: sudo apt install {' '.join(missing)}")
    return Check("Teclas y portapapeles", True, ", ".join(TOOLS))


def system_checks(system: str = sys.platform, env=os.environ, which=shutil.which) -> list[Check]:
    """Desktop session and key/clipboard tools: X11 with xdotool and xclip on Linux, built-in on Windows."""
    if system == "win32":
        return [Check("Sistema", True, "Windows"),
                Check("Teclas y portapapeles", True, "incluidos en Windows")]
    return [check_session(env), check_tools(which)]


def check_config(path: Path, env=os.environ) -> Check:
    name = "Configuración"
    if not path.exists():
        return Check(name, False, f"no existe {path}. Créala con: babelforever crear-config")
    try:
        cfg = config.load(path, env)
    except config.ConfigError as exc:
        return Check(name, False, str(exc))
    if os.name == "posix" and path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        return Check(name, False, f"otros usuarios pueden leer tu clave. Arréglalo con: chmod 600 {path}")
    if not cfg.api.key:
        return Check(name, False, f"no hay clave de API. Pégala en key = \"...\" dentro de {path}")
    return Check(name, True, f"{path} (clave puesta)")


def check_api(cfg, engine_factory=translate.build_engine) -> Check:
    name = "Groq"
    if not cfg.api.key:
        return Check(name, False, "sin clave de API, no se puede comprobar.")
    try:
        models = engine_factory(cfg).list_models()
    except translate.EngineError as exc:
        return Check(name, False, f"no responde ({exc}). Revisa la conexión y la clave.")
    if cfg.api.model not in models:
        return Check(name, False, f"tu clave no tiene el modelo {cfg.api.model}. "
                                  "Mira los disponibles con: babelforever probar-motor --modelos")
    return Check(name, True, f"responde, modelo {cfg.api.model} disponible")


def check_game(origin_fn) -> Check:
    try:
        x, y = origin_fn()
    except Exception:  # noqa: BLE001 - any failure means the window was not found
        return Check("Juego abierto", False, "no encuentro la ventana del juego; ábrelo para comprobarlo.",
                     required=False)
    return Check("Juego abierto", True, f"ventana en {x},{y}", required=False)


_VERSION_RE = re.compile(r"^## Version:\s*(\S+)", re.MULTILINE)


def check_addon(record: Path, system: str = sys.platform) -> Check:
    name = "Addon en el juego"
    installer = "instalar.ps1" if system == "win32" else "./instalar.sh"
    if not record.exists():
        return Check(name, False, f"no sé dónde está el juego. Ejecuta {installer} "
                                  f"(o {installer} {'-Juego' if system == 'win32' else '--juego'} <carpeta>).")
    game = Path(record.read_text(encoding="utf-8-sig").strip())
    toc = game / "Interface" / "AddOns" / "BabelForever" / "BabelForever.toc"
    if not toc.exists():
        return Check(name, False, f"no está en {toc.parent}. Ejecuta {installer} otra vez.")
    match = _VERSION_RE.search(toc.read_text(encoding="utf-8", errors="replace"))
    return Check(name, True, f"versión {match.group(1) if match else 'desconocida'} en {toc.parent}")


def check_capture(origin_fn, grab) -> Check:
    try:
        image = grab(origin_fn())
    except Exception as exc:  # noqa: BLE001
        return Check("Captura de pantalla", False, f"no se pudo capturar ({type(exc).__name__}).", required=False)
    return Check("Captura de pantalla", True, f"funciona ({image.width}x{image.height} px)", required=False)


def report(checks: list[Check]) -> tuple[list[str], int]:
    lines = []
    for check in checks:
        mark = "✓" if check.ok else ("✗" if check.required else "!")
        lines.append(f" {mark} {check.name}: {check.detail}")
    failed = [c for c in checks if c.required and not c.ok]
    lines.append("")
    lines.append("Todo listo para jugar." if not failed else
                 f"Hay {len(failed)} problema(s) que arreglar (marcados con ✗).")
    return lines, 1 if failed else 0


def run() -> int:
    checks = [check_python(), check_module("PIL", "Pillow", "python3-pil"),
              check_module("tkinter", "Tkinter", "python3-tk"), *system_checks()]
    path = config.default_path()
    checks.append(check_config(path))
    try:
        cfg = config.load(path)
    except config.ConfigError:
        cfg = None
    if cfg is not None:
        checks.append(check_api(cfg))
    checks.append(check_addon(game_record_path()))
    try:
        from . import capture
    except ImportError:
        capture = None
    if capture is not None:
        checks.append(check_game(capture.game_window_origin))
        if checks[-1].ok:
            checks.append(check_capture(capture.game_window_origin, capture.grab))
    lines, code = report(checks)
    print("Diagnóstico de BabelForever\n")
    print("\n".join(lines))
    return code
