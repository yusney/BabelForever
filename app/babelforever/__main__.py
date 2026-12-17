"""Command line entry point: babelforever [ventana|escuchar|crear-config|probar-motor|diagnostico]"""
from __future__ import annotations

import argparse
import queue
import sys
import time

from . import config, pipeline, translate

NO_KEY_NOTICE = ("Sin clave de API no se puede traducir. Ejecuta 'python3 -m babelforever crear-config' "
                 "y pon tu clave de Groq en el archivo.")


def _translator(cfg):
    tr = translate.build_translator(cfg)
    names = [f"Groq ({', '.join(name for name, _ in tr.engines)})"]
    notice = None if cfg.api.key else NO_KEY_NOTICE
    return tr, names, notice


def _injector():
    """Returns (injector or None, notice or None)."""
    from . import injector, platform
    try:
        return injector.Injector(platform.get_platform()), None
    except platform.PlatformUnavailable as exc:
        return None, str(exc)


def _join(*notices):
    return "\n".join(n for n in notices if n) or None


def cmd_window(cfg) -> int:
    from . import window
    tr, names, notice = _translator(cfg)
    inj, inj_notice = _injector()
    window.run(tr, names, _join(notice, inj_notice), injector=inj, subtitles=cfg.subtitles)
    return 0


def cmd_listen(cfg) -> int:
    tr, names, notice = _translator(cfg)
    inj, inj_notice = _injector()
    for line in (notice, inj_notice):
        if line:
            print(line)
    print(f"Motores: {', '.join(names) or 'ninguno'}. Escuchando el chat del juego. Pulsa Ctrl+C para salir.")
    events: queue.Queue = queue.Queue()
    pipeline.Pipeline(tr, on_entry=lambda e: events.put(e), on_status=lambda s: events.put(s),
                      injector=inj).start()
    while True:
        item = events.get()
        lines = [item] if isinstance(item, str) else pipeline.terminal_lines(item)
        print("\n".join(lines), flush=True)


def cmd_create_config(_cfg) -> int:
    path = config.default_path()
    if config.write_template(path):
        print(f"Creado {path} (solo tú puedes leerlo). Ábrelo y pega tu clave en key = \"...\".")
    else:
        print(f"Ya existe {path}; no lo he tocado.")
    return 0


def cmd_probe(cfg, text: str, models: list[str], list_models: bool) -> int:
    engine = translate.build_engine(cfg)
    if list_models:
        try:
            print("Modelos disponibles:\n  " + "\n  ".join(engine.list_models()))
        except translate.EngineError as exc:
            print(f"error: {exc}")
            return 1
        return 0
    print(f"Probando con: {text!r}")
    failed = False
    for model in models or [cfg.api.model]:
        engine.model = model
        start = time.monotonic()
        try:
            result = engine.translate(text, cfg.my_lang)
        except translate.EngineError as exc:
            print(f"  {model}: error: {exc}")
            failed = True
            continue
        ms = round((time.monotonic() - start) * 1000)
        print(f"  {model}: {result.text}  ({result.source}→{cfg.my_lang}, {ms} ms)")
    return 1 if failed else 0


def _enable_dpi() -> None:
    from .platform import windows
    windows.enable_dpi_awareness()


def use_utf8_output(streams) -> None:
    """Windows writes piped output in the old code page, where ✓ and ✗ crash print(): use UTF-8 there."""
    for stream in streams:
        if stream is not None and not stream.isatty() and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def prepare_system(system: str = sys.platform, enable_dpi=_enable_dpi) -> None:
    """On Windows, use real pixels so the game window position matches the screenshots (Windows S2)."""
    if system == "win32":
        enable_dpi()
        use_utf8_output([sys.stdout, sys.stderr])


def normalize_args(argv: list[str]) -> list[str]:
    """`--diagnostico` (PRD name) is an alias of the `diagnostico` command."""
    return ["diagnostico" if arg == "--diagnostico" else arg for arg in argv]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="babelforever", description="Traductor de chat para WoW Forever.")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("ventana", help="Abre la ventana con los susurros traducidos (por defecto).")
    sub.add_parser("escuchar", help="Muestra en la terminal los susurros traducidos.")
    sub.add_parser("crear-config", help="Crea el archivo de configuración (para poner tu clave de API).")
    probe = sub.add_parser("probar-motor", help="Traduce un texto de prueba con Groq y mide cuánto tarda.")
    probe.add_argument("texto", nargs="?", default="Hey, are you coming to the dungeon? LFG")
    probe.add_argument("--modelo", action="append", default=[], help="Modelo a probar (se puede repetir).")
    probe.add_argument("--modelos", action="store_true", help="Lista los modelos disponibles con tu clave.")
    sub.add_parser("diagnostico", help="Comprueba que todo lo necesario funciona (también: --diagnostico).")
    args = parser.parse_args(normalize_args(sys.argv[1:] if argv is None else argv))
    prepare_system()
    if args.command == "diagnostico":
        from . import diagnose
        return diagnose.run()
    if args.command == "crear-config":  # must work even when the existing file is broken
        return cmd_create_config(None)
    try:
        cfg = config.load()
    except config.ConfigError as exc:
        print(exc, file=sys.stderr)
        return 2
    try:
        if args.command == "escuchar":
            return cmd_listen(cfg)
        if args.command == "crear-config":
            return cmd_create_config(cfg)
        if args.command == "probar-motor":
            return cmd_probe(cfg, args.texto, args.modelo, args.modelos)
        return cmd_window(cfg)
    except KeyboardInterrupt:
        print("\nHasta luego.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
