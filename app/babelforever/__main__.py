"""Command line entry point: python3 -m babelforever [ventana|escuchar|crear-config|probar-motor]"""
from __future__ import annotations

import argparse
import queue
import sys
import time

from . import config, pipeline, translate

NO_KEY_NOTICE = ("Sin clave de API: se usan Google y MyMemory, que pueden fallar o traducir peor. "
                 "Ejecuta 'python3 -m babelforever crear-config' y pon tu clave en el archivo.")


def _translator(cfg):
    tr = translate.build_translator(cfg)
    names = [name for name, _ in tr.engines]
    notice = NO_KEY_NOTICE if "api" in cfg.engines and not cfg.api.key else None
    return tr, names, notice


def cmd_window(cfg) -> int:
    from . import window
    tr, names, notice = _translator(cfg)
    window.run(tr, names, notice)
    return 0


def cmd_listen(cfg) -> int:
    tr, names, notice = _translator(cfg)
    if notice:
        print(notice)
    print(f"Motores: {', '.join(names) or 'ninguno'}. Escuchando el chat del juego. Pulsa Ctrl+C para salir.")
    events: queue.Queue = queue.Queue()
    pipeline.Pipeline(tr, on_entry=lambda e: events.put(e), on_status=lambda s: events.put(s)).start()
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


def cmd_probe(cfg, text: str) -> int:
    print(f"Probando con: {text!r}")
    for name in cfg.engines:
        engine = translate.build_engine(name, cfg)
        start = time.monotonic()
        try:
            result = engine.translate(text, cfg.my_lang)
        except translate.EngineError as exc:
            print(f"  {name}: error: {exc}")
            continue
        ms = round((time.monotonic() - start) * 1000)
        print(f"  {name}: {result.text}  ({result.source}→{cfg.my_lang}, {ms} ms)")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="babelforever", description="Traductor de chat para WoW Forever.")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("ventana", help="Abre la ventana con los susurros traducidos (por defecto).")
    sub.add_parser("escuchar", help="Muestra en la terminal los susurros traducidos.")
    sub.add_parser("crear-config", help="Crea el archivo de configuración (para poner tu clave de API).")
    probe = sub.add_parser("probar-motor", help="Traduce un texto de prueba con cada motor configurado.")
    probe.add_argument("texto", nargs="?", default="Hey, are you coming to the dungeon? LFG")
    args = parser.parse_args(argv)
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
            return cmd_probe(cfg, args.texto)
        return cmd_window(cfg)
    except KeyboardInterrupt:
        print("\nHasta luego.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
