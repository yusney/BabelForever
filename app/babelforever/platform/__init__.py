"""Platform layer (phase 3 S5, Windows S1): game window, clipboard and keystrokes on Linux X11 and Windows."""
from __future__ import annotations

import sys


class PlatformUnavailable(Exception):
    pass


def get_platform(system: str = sys.platform, api_factory=None):
    if system.startswith("linux"):
        from .linux import LinuxX11
        return LinuxX11()
    if system == "win32":
        from .windows import Win32Api, Windows
        try:
            return Windows((api_factory or Win32Api)())
        except OSError as exc:
            raise PlatformUnavailable(f"No se pudo usar el teclado y el portapapeles de Windows ({exc}).") from exc
    raise PlatformUnavailable("Devolver las traducciones al juego todavía no funciona en este sistema "
                              "(solo Linux X11 y Windows). La ventana del programa sí las muestra.")
