"""Platform layer (phase 3 S5): game window, clipboard and keystrokes. Only Linux X11 for now."""
from __future__ import annotations

import sys


class PlatformUnavailable(Exception):
    pass


def get_platform():
    if sys.platform.startswith("linux"):
        from .linux import LinuxX11
        return LinuxX11()
    raise PlatformUnavailable("Devolver las traducciones al juego todavía no funciona en este sistema "
                              "(solo Linux X11). La ventana del programa sí las muestra.")
