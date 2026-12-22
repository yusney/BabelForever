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

MAX_LINES = 8
HISTORY_LINES = 30
IDLE_SECONDS = 30.0
WIDTH = 520
OFFSET = (20, 140)  # default place, from the game window's top left corner


def remaining_text(remaining: int | None) -> str:
    """The box footer: translations left today (empty while unknown)."""
    if remaining is None:
        return ""
    if remaining <= 0:
        return "No quedan traducciones hoy"
    if remaining == 1:
        return "Queda 1 traducción hoy"
    return f"Quedan {remaining} traducciones hoy"


def usage_text(usage: list[tuple[str, int | None, bool]]) -> str:
    """The program window's bottom line: requests left today for each model."""
    if not usage:
        return ""
    states = [f"{name} " + ("en pausa" if resting else "sin usar" if left is None else str(left))
              for name, left, resting in usage]
    return "Quedan hoy: " + " · ".join(states)


class Subtitles:
    """A chat-like box: the last `max_lines` translations, newest last.

    It is hidden once `idle_seconds` pass without a new translation; the next one shows the
    earlier lines again, as a chat would.
    """

    def __init__(self, max_lines: int = MAX_LINES, idle_seconds: float = IDLE_SECONDS, clock=time.monotonic,
                 history_lines: int = HISTORY_LINES):
        self.idle_seconds, self.clock = idle_seconds, clock
        self._lines: deque[str] = deque(maxlen=max_lines)
        self._history: deque[str] = deque(maxlen=history_lines)  # mejoras-juego S5
        self.history_on = False
        self._last = float("-inf")

    def add(self, entry: pipeline.Entry) -> bool:
        """Adds a received message's translation; False when there is nothing to show."""
        msg, tr = entry.message, entry.translation
        if not isinstance(msg, protocol.Message) or tr is None or tr.already_own:
            return False
        line = f"[{protocol.label(msg.chat_type)}] {msg.sender}: {' '.join(tr.text.split())}"
        self._lines.append(line)
        self._history.append(line)
        self._last = self.clock()
        return True

    def dismiss(self) -> None:
        """The player closed the box: these lines were read, the next translation starts afresh."""
        self._lines.clear()
        self._last = float("-inf")
        self.history_on = False

    def has_history(self) -> bool:
        return bool(self._history)

    def toggle_history(self) -> None:
        """Shows the last translations (they stay until toggled off or closed), or goes back."""
        self.history_on = not self.history_on and self.has_history()

    def clear_history(self) -> None:
        """The player cleared the history: nothing old is shown again, the next translation starts afresh."""
        self._history.clear()
        self._lines.clear()
        self._last = float("-inf")
        self.history_on = False

    def visible(self) -> list[str]:
        if self.history_on:
            return list(self._history)
        if self.clock() - self._last >= self.idle_seconds:
            return []
        return list(self._lines)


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
    """Borderless, always-on-top box that moves with the game window; drag it to place it.

    Its place is kept relative to the game window's top left corner, so moving the game moves it too.
    """

    def __init__(self, root, position_path: Path, on_close=None, on_history=None, on_clear=None):
        import tkinter as tk
        self.position_path = position_path
        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        try:
            self.window.attributes("-alpha", 0.8)
        except tk.TclError:
            pass
        self.window.configure(bg="#000000")
        self.label = tk.Label(self.window, bg="#000000", fg="#ffffff", justify="left", anchor="nw",
                              font=("TkDefaultFont", 11, "bold"), wraplength=WIDTH - 44, width=1,
                              padx=10, pady=6)
        # Footer: translations left today (mejoras-juego S2).
        self.bottom = tk.Frame(self.window, bg="#000000")
        self.footer = tk.Label(self.bottom, text="", bg="#000000", fg="#8a8a96", anchor="w",
                               font=("TkDefaultFont", 9), padx=10, pady=0)
        self.footer.pack(side="left")
        # History (mejoras-juego S5): in the footer while the box shows, and a small tab while it is hidden.
        self.on_history = on_history
        self.history_button = self._link(self.bottom, "Historial", 9, self._history)
        self.history_button.pack(side="right", padx=8)
        # Clear the history: only while it shows, next to "Volver".
        self.on_clear = on_clear
        self.clear_button = self._link(self.bottom, "Limpiar", 9, self._clear)
        self.bottom.pack(side="bottom", fill="x")
        self.tab = tk.Toplevel(root)
        self.tab.withdraw()
        self.tab.overrideredirect(True)
        self.tab.attributes("-topmost", True)
        try:
            self.tab.attributes("-alpha", 0.6)
        except tk.TclError:
            pass
        self.tab_label = self._link(self.tab, "Historial", 9, self._history)
        self.tab_label.pack()
        _never_activate(self.tab)
        self.label.pack(fill="both", expand=True)
        # Close mark in the top right corner: the player read the lines and wants the box gone.
        self.on_close = on_close
        self.close_button = tk.Label(self.window, text="✕", bg="#000000", fg="#bbbbbb", cursor="hand2",
                                     font=("TkDefaultFont", 11, "bold"), padx=4, pady=0)
        self.close_button.place(relx=1.0, x=-2, y=2, anchor="ne")
        self.close_button.bind("<Enter>", lambda _e: self.close_button.configure(fg="#ffffff"))
        self.close_button.bind("<Leave>", lambda _e: self.close_button.configure(fg="#bbbbbb"))
        self.close_button.bind("<ButtonRelease-1>", self._close)
        self.relative = load_position(position_path) or OFFSET
        self.origin = (0, 0)
        _never_activate(self.window)
        self._lines: list[str] = []
        self._placed: tuple[int, int] | None = None
        self._drag = None
        for widget in (self.window, self.label):
            widget.bind("<ButtonPress-1>", self._start_drag)
            widget.bind("<B1-Motion>", self._drag_to)
            widget.bind("<ButtonRelease-1>", self._end_drag)

    def _link(self, parent, text: str, size: int, command):
        import tkinter as tk
        link = tk.Label(parent, text=text, bg="#000000", fg="#bbbbbb", cursor="hand2",
                        font=("TkDefaultFont", size, "underline"), padx=4, pady=0)
        link.bind("<Enter>", lambda _e: link.configure(fg="#ffffff"))
        link.bind("<Leave>", lambda _e: link.configure(fg="#bbbbbb"))
        link.bind("<ButtonRelease-1>", command)
        return link

    def _history(self, _event=None) -> None:
        if self.on_history is not None:
            self.on_history()

    def _clear(self, _event=None) -> None:
        if self.on_clear is not None:
            self.on_clear()

    def text(self) -> str:
        return self.label.cget("text")

    def place(self) -> tuple[int, int]:
        return self.origin[0] + self.relative[0], self.origin[1] + self.relative[1]

    def show(self, lines: list[str], game_origin: tuple[int, int] | None, footer: str = "",
             history: bool = False, tab: bool = False) -> None:
        """Shows these lines next to the game (hides the box when there are none) and keeps it on top.

        history: the lines are the history (the footer button goes back); tab: while the box is hidden,
        show the small History tab in its place.
        """
        if game_origin is not None:
            self.origin = game_origin
        button = "Volver" if history else "Historial"
        if self.history_button.cget("text") != button:
            self.history_button.configure(text=button)
        if history and not self.clear_button.winfo_manager():
            self.clear_button.pack(side="right", after=self.history_button)
        elif not history and self.clear_button.winfo_manager():
            self.clear_button.pack_forget()
        self._show_tab(tab and not lines)
        if footer != self.footer.cget("text"):
            self.footer.configure(text=footer)
            self._placed = None  # the height follows the footer too
        if lines != self._lines:
            self._lines = list(lines)
            self.label.configure(text="\n".join(lines))
            self._placed = None  # the height follows the number of lines
            if lines:
                if self.window.state() == "withdrawn":
                    # X11 maps an override-redirect window at 0,0: place it before and again after mapping.
                    self._move()
                    self.window.deiconify()
                    self.window.update_idletasks()
                    self._placed = None
            else:
                self.window.withdraw()
                self._placed = None
        if lines:
            self._move()
            self.window.lift()

    def _show_tab(self, wanted: bool) -> None:
        if not wanted:
            if self.tab.state() != "withdrawn":
                self.tab.withdraw()
            return
        x, y = self.place()
        if self.tab.state() == "withdrawn":
            self.tab.geometry(f"+{x}+{y}")  # X11 maps an override-redirect window at 0,0
            self.tab.deiconify()
            self.tab.update_idletasks()
        self.tab.geometry(f"+{x}+{y}")
        self.tab.lift()

    def _move(self) -> None:
        place = self.place()
        if place != self._placed:
            self._placed = place
            self.window.update_idletasks()
            height = self.label.winfo_reqheight() + self.bottom.winfo_reqheight()
            self.window.geometry(f"{WIDTH}x{height}+{place[0]}+{place[1]}")

    def _close(self, _event=None) -> None:
        self._lines = []
        self._placed = None
        self.window.withdraw()
        if self.on_close is not None:
            self.on_close()

    def _start_drag(self, event) -> None:
        x, y = self.place()
        self._drag = (event.x_root - x, event.y_root - y)

    def _drag_to(self, event) -> None:
        if self._drag is None:
            return
        x, y = event.x_root - self._drag[0], event.y_root - self._drag[1]
        self.relative = (x - self.origin[0], y - self.origin[1])
        self._move()

    def _end_drag(self, _event) -> None:
        if self._drag is not None:
            self._drag = None
            save_position(self.position_path, *self.relative)
