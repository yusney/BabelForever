"""Subtitles over the game (subtitulos S2-S5).

The chat paste must wait until the player is idle (the addon needs the keyboard for it), which in a
dungeon can take long. This strip shows each incoming translation at once, on top of the game,
without taking keyboard focus. It hides itself when it has nothing to show, so it never blocks clicks.
"""
from __future__ import annotations

import sys
import time
from collections import deque
from pathlib import Path

from . import pipeline, protocol

MAX_LINES = 3
LINE_SECONDS = 12.0
WIDTH = 720
OFFSET = (60, 140)  # from the game window's top left corner


def _game_origin() -> tuple[int, int]:
    from . import capture
    return capture.game_window_origin()


class Subtitles:
    """The last translations to show, each for `seconds`, at most `max_lines`, newest last."""

    def __init__(self, max_lines: int = MAX_LINES, seconds: float = LINE_SECONDS, clock=time.monotonic):
        self.seconds, self.clock = seconds, clock
        self._lines: deque[tuple[float, str]] = deque(maxlen=max_lines)

    def add(self, entry: pipeline.Entry) -> bool:
        """Adds a received message's translation; False when there is nothing to show."""
        msg, tr = entry.message, entry.translation
        if not isinstance(msg, protocol.Message) or tr is None or tr.already_own:
            return False
        line = f"[{protocol.label(msg.chat_type)}] {msg.sender}: {' '.join(tr.text.split())}"
        self._lines.append((self.clock() + self.seconds, line))
        return True

    def visible(self) -> list[str]:
        now = self.clock()
        while self._lines and self._lines[0][0] <= now:
            self._lines.popleft()
        return [line for _, line in self._lines]


def load_position(path: Path) -> tuple[int, int] | None:
    try:
        x, y = path.read_text(encoding="utf-8").split()
        return int(x), int(y)
    except (OSError, ValueError):
        return None


def save_position(path: Path, x: int, y: int) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{x} {y}\n", encoding="utf-8")
    except OSError:
        pass  # the place is a convenience: never stop the program for it


def _never_activate(window) -> None:
    """Windows: a click or a show must not take focus from the game (the paste needs it active)."""
    if sys.platform != "win32":
        return  # X11 gives no focus to override-redirect windows
    try:
        import ctypes
        user32 = ctypes.windll.user32
        hwnd = user32.GetParent(window.winfo_id())
        gwl_exstyle, ws_ex_toolwindow, ws_ex_noactivate = -20, 0x00000080, 0x08000000
        style = user32.GetWindowLongW(hwnd, gwl_exstyle)
        user32.SetWindowLongW(hwnd, gwl_exstyle, style | ws_ex_toolwindow | ws_ex_noactivate)
    except Exception:  # noqa: BLE001 - without it the strip still works, it may only take focus on click
        pass


class Strip:
    """Borderless, always-on-top strip; drag it with the mouse to move it."""

    def __init__(self, root, position_path: Path, game_origin=None):
        import tkinter as tk
        self.position_path = position_path
        self.game_origin = game_origin or _game_origin
        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        try:
            self.window.attributes("-alpha", 0.85)
        except tk.TclError:
            pass
        self.window.configure(bg="#000000")
        self.label = tk.Label(self.window, bg="#000000", fg="#ffffff", justify="left", anchor="w",
                              font=("TkDefaultFont", 13, "bold"), wraplength=WIDTH - 24, padx=12, pady=6)
        self.label.pack(fill="both", expand=True)
        # Not saved yet: placed over the game window the first time it shows (the game may open later).
        self.x, self.y = load_position(position_path) or (None, None)
        _never_activate(self.window)
        self._lines: list[str] = []
        self._drag = None
        for widget in (self.window, self.label):
            widget.bind("<ButtonPress-1>", self._start_drag)
            widget.bind("<B1-Motion>", self._drag_to)
            widget.bind("<ButtonRelease-1>", self._end_drag)

    def text(self) -> str:
        return self.label.cget("text")

    def show(self, lines: list[str]) -> None:
        """Shows these lines (hides the strip when there are none) and keeps it above the game."""
        if lines != self._lines:
            self._lines = list(lines)
            self.label.configure(text="\n".join(lines))
            if lines:
                if self.x is None:
                    self.x, self.y = self._default_place()
                self.window.deiconify()
                self.window.geometry(f"+{self.x}+{self.y}")
            else:
                self.window.withdraw()
        if lines:
            self.window.lift()

    def _default_place(self) -> tuple[int, int]:
        """Near the top left corner of the game window, below the chat-free top area."""
        try:
            gx, gy = self.game_origin()
            return gx + OFFSET[0], gy + OFFSET[1]
        except Exception:  # noqa: BLE001 - no game window yet: top left of the screen
            return OFFSET

    def _start_drag(self, event) -> None:
        self._drag = (event.x_root - self.x, event.y_root - self.y)

    def _drag_to(self, event) -> None:
        if self._drag is None:
            return
        self.x, self.y = event.x_root - self._drag[0], event.y_root - self._drag[1]
        self.window.geometry(f"+{self.x}+{self.y}")

    def _end_drag(self, _event) -> None:
        if self._drag is not None:
            self._drag = None
            save_position(self.position_path, self.x, self.y)
