"""Entry point of BabelForever.exe (no console): opens the window, and shows startup errors in a dialog.

A windowed exe has no console, so output goes to %APPDATA%\\babelforever\\babelforever.log (rewritten on each
start). It never contains the API key: the program does not print it.
"""
import os
import sys
import traceback
from pathlib import Path

from babelforever.__main__ import main as program_main


def default_log_path() -> Path:
    return Path(os.environ.get("APPDATA", Path.home())) / "babelforever" / "babelforever.log"


def show_dialog(text: str) -> None:
    try:
        import tkinter
        from tkinter import messagebox
        root = tkinter.Tk()
        root.withdraw()
        messagebox.showerror("BabelForever", text)
        root.destroy()
    except Exception:  # noqa: BLE001 - no dialog possible: the log still has the message
        pass


def run(main=program_main, show_error=show_dialog, log_path: Path | None = None, argv=None) -> int:
    log_path = log_path or default_log_path()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "w", encoding="utf-8", errors="replace") as log:
        sys.stdout = sys.stderr = log  # tkinter callback errors land here too
        try:
            code = main((sys.argv[1:] if argv is None else argv) or ["ventana"])
        except Exception as exc:  # noqa: BLE001 - last resort, the user must see something
            traceback.print_exc()
            print(f"Error inesperado: {exc}")
            code = 1
        log.flush()
    if code:
        text = log_path.read_text(encoding="utf-8", errors="replace").strip()
        lines = [line for line in text.splitlines() if not line.startswith((" ", "Traceback"))]
        show_error("\n".join(lines[-5:]) + f"\n\nDetalles en {log_path}")
    return code


if __name__ == "__main__":
    sys.exit(run())
