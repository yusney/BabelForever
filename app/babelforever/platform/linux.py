"""Linux X11 implementation with xdotool and xclip."""
from __future__ import annotations

import shutil
import subprocess

GAME_TITLE = "^World of Warcraft$"


class LinuxX11:
    def __init__(self):
        missing = [tool for tool in ("xdotool", "xclip") if shutil.which(tool) is None]
        if missing:
            from . import PlatformUnavailable
            raise PlatformUnavailable(f"Faltan programas: {', '.join(missing)}. Instálalos con: "
                                      f"sudo apt install {' '.join(missing)}")

    @staticmethod
    def _run(args, **kwargs) -> subprocess.CompletedProcess:
        return subprocess.run(args, capture_output=True, text=True, timeout=2, **kwargs)

    def is_game_active(self) -> bool:
        try:
            active = self._run(["xdotool", "getactivewindow"]).stdout.strip()
            games = self._run(["xdotool", "search", "--onlyvisible", "--name", GAME_TITLE]).stdout.split()
        except (subprocess.TimeoutExpired, OSError):
            return False
        return bool(active) and active in games

    def clipboard_get(self) -> str | None:
        try:
            result = self._run(["xclip", "-o", "-selection", "clipboard"])
        except (subprocess.TimeoutExpired, OSError):
            return None
        return result.stdout if result.returncode == 0 else None

    def clipboard_set(self, text: str) -> None:
        # xclip stays in the background to serve the selection: never keep our pipes attached to it.
        with subprocess.Popen(["xclip", "-i", "-selection", "clipboard"], stdin=subprocess.PIPE,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
            proc.communicate(text.encode("utf-8"), timeout=2)

    def paste_if_game_active(self) -> bool:
        """Sends Ctrl+V only (never Enter), re-checking the active window right before the key."""
        if not self.is_game_active():
            return False
        self._run(["xdotool", "key", "--clearmodifiers", "ctrl+v"])
        return True
