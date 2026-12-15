"""Entry point of BabelForever.exe (no console): opens the window, and shows startup errors in a dialog."""
import io
import sys

from babelforever.__main__ import main


def run() -> int:
    captured = io.StringIO()
    sys.stdout = sys.stderr = captured  # a windowed exe has no console: None would crash on print
    try:
        code = main(sys.argv[1:] or ["ventana"])
    except Exception as exc:  # noqa: BLE001 - last resort, the user must see something
        print(f"Error inesperado: {exc}")
        code = 1
    if code and captured.getvalue().strip():
        import tkinter
        from tkinter import messagebox
        root = tkinter.Tk()
        root.withdraw()
        messagebox.showerror("BabelForever", captured.getvalue().strip())
    return code


if __name__ == "__main__":
    sys.exit(run())
