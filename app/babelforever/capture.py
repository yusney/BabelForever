"""Reads the addon's pixel block from the game window (S6)."""
from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass

from PIL import Image, ImageGrab

from . import protocol

SEARCH_W, SEARCH_H = 600, 200
MAX_CELL = 12
MAX_OFFSET = 12


@dataclass(frozen=True)
class Grid:
    cell: int
    ox: int
    oy: int


class GameWindowNotFound(Exception):
    pass


def cell_value(rgb) -> int:
    r, g, b = rgb[:3]
    return (4 if r >= 128 else 0) | (2 if g >= 128 else 0) | (1 if b >= 128 else 0)


def _calibration_ok(px, cell: int, ox: int, oy: int) -> bool:
    half = cell // 2
    return all(cell_value(px[ox + c * cell + half, oy + half]) == c % 8 for c in range(protocol.COLS))


def calibration_ok(img: Image.Image, grid: Grid) -> bool:
    if protocol.COLS * grid.cell + grid.ox > img.width or grid.oy + grid.cell > img.height:
        return False
    return _calibration_ok(img.load(), grid.cell, grid.ox, grid.oy)


def find_grid(img: Image.Image) -> Grid | None:
    """Finds cell size and offset where row 0 reads the calibration pattern; samples near cell centres."""
    px = img.load()
    for cell in range(1, MAX_CELL + 1):
        if protocol.COLS * cell + MAX_OFFSET > img.width:
            break
        hits = [(ox, oy) for oy in range(MAX_OFFSET) for ox in range(MAX_OFFSET)
                if _calibration_ok(px, cell, ox, oy)]
        if hits:
            xs = sorted({h[0] for h in hits})
            ys = sorted({h[1] for h in hits})
            return Grid(cell, xs[len(xs) // 2], ys[len(ys) // 2])
    return None


def read_message(img: Image.Image, grid: Grid) -> protocol.Message | None:
    frame = read_frame(img, grid)
    return frame if isinstance(frame, protocol.Message) else None


def read_frame(img: Image.Image, grid: Grid) -> protocol.Message | protocol.Ready | None:
    px = img.load()
    half = grid.cell // 2
    rows = (img.height - grid.oy) // grid.cell - 1
    cells = [cell_value(px[grid.ox + c * grid.cell + half, grid.oy + (r + 1) * grid.cell + half])
             for r in range(rows) for c in range(protocol.COLS)]
    payload, reason = protocol.decode_cells(cells)
    if reason != "ok":
        return None
    return protocol.parse_frame(payload.decode("utf-8", errors="replace"))


class Deduper:
    """Drops repeated captures of the same frame; a seq seen again after the window counts as new."""

    def __init__(self, window_seconds: float = 3.0):
        self.window = window_seconds
        self._seen: dict[int, float] = {}

    def is_new(self, seq: int, now: float) -> bool:
        self._seen = {s: t for s, t in self._seen.items() if now - t <= self.window}
        if seq in self._seen:
            return False
        self._seen[seq] = now
        return True


def format_line(msg: protocol.Message) -> str:
    return f"[{protocol.label(msg.chat_type)}] {msg.sender}: {msg.text}"


def game_window_origin() -> tuple[int, int]:
    """Screen position of the game window's client area."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, "World of Warcraft")
        if not hwnd:
            raise GameWindowNotFound
        pt = wintypes.POINT(0, 0)
        user32.ClientToScreen(hwnd, ctypes.byref(pt))
        return pt.x, pt.y
    found = subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "^World of Warcraft$"],
                           capture_output=True, text=True).stdout.split()
    if not found:
        raise GameWindowNotFound
    geometry = subprocess.run(["xdotool", "getwindowgeometry", "--shell", found[-1]],
                              capture_output=True, text=True).stdout
    values = dict(line.split("=", 1) for line in geometry.split())
    return int(values["X"]), int(values["Y"])


def grab(origin: tuple[int, int]) -> Image.Image:
    x, y = origin
    bbox = (x, y, x + SEARCH_W, y + SEARCH_H)
    if sys.platform == "win32":
        return ImageGrab.grab(bbox=bbox, all_screens=True)
    return ImageGrab.grab(bbox=bbox)
