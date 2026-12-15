"""Command line entry point: python3 -m babelforever escuchar"""
from __future__ import annotations

import argparse
import time

from . import capture

WINDOW_REFRESH_SECONDS = 2.0
CAPTURE_INTERVAL_SECONDS = 0.04


def listen() -> int:
    print("Escuchando el chat del juego. Pulsa Ctrl+C para salir.")
    deduper = capture.Deduper()
    grid = None
    origin = None
    next_window_check = 0.0
    warned_missing = False
    while True:
        now = time.monotonic()
        if now >= next_window_check:
            try:
                origin = capture.game_window_origin()
                warned_missing = False
            except capture.GameWindowNotFound:
                origin = None
                if not warned_missing:
                    print("No encuentro la ventana del juego. Esperando a que se abra...")
                    warned_missing = True
            next_window_check = now + WINDOW_REFRESH_SECONDS
        if origin is None:
            time.sleep(WINDOW_REFRESH_SECONDS)
            continue
        img = capture.grab(origin)
        if grid is None or not capture.calibration_ok(img, grid):
            grid = capture.find_grid(img)
        if grid is not None:
            msg = capture.read_message(img, grid)
            if msg is not None and deduper.is_new(msg.seq, now):
                print(capture.format_line(msg), flush=True)
        time.sleep(CAPTURE_INTERVAL_SECONDS)


def main() -> int:
    parser = argparse.ArgumentParser(prog="babelforever", description="Traductor de chat para WoW Forever.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("escuchar", help="Muestra en la terminal los susurros que pinta el addon.")
    args = parser.parse_args()
    if args.command == "escuchar":
        try:
            return listen()
        except KeyboardInterrupt:
            print("\nHasta luego.")
            return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
