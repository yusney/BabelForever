"""Windows implementation: foreground window title, the Win32 clipboard and SendInput (Ctrl+V only, never Enter).

`Windows` holds the logic and takes the Win32 calls from a small API object, so tests run on any system
with a fake one. `Win32Api` is the real ctypes layer and only loads on Windows.
"""
from __future__ import annotations

import ctypes
import time
from ctypes import wintypes
from dataclasses import dataclass

GAME_TITLE = "World of Warcraft"
# File Explorer showing the "World of Warcraft" folder has the same title (verifier F1).
EXPLORER_CLASSES = ("CabinetWClass", "ExploreWClass")

VK_CONTROL = 0x11
VK_V = 0x56
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002

ULONG_PTR = ctypes.c_size_t


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):  # only here so the union has the size Windows expects
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


@dataclass(frozen=True)
class KeyEvent:
    vk: int
    up: bool


class Win32Api:
    """Thin ctypes wrapper. Raises OSError when a clipboard call fails."""

    def __init__(self):
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        u, k = self.user32, self.kernel32
        u.GetForegroundWindow.restype = wintypes.HWND
        u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        u.GetWindowTextLengthW.argtypes = [wintypes.HWND]
        u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        u.OpenClipboard.argtypes = [wintypes.HWND]
        u.GetClipboardData.argtypes = [wintypes.UINT]
        u.GetClipboardData.restype = wintypes.HANDLE
        u.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
        u.SetClipboardData.restype = wintypes.HANDLE
        u.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
        k.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        k.GlobalAlloc.restype = wintypes.HGLOBAL
        k.GlobalLock.argtypes = [wintypes.HGLOBAL]
        k.GlobalLock.restype = ctypes.c_void_p
        k.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        k.GlobalFree.argtypes = [wintypes.HGLOBAL]

    def foreground_title(self) -> str:
        hwnd = self.user32.GetForegroundWindow()
        if not hwnd:
            return ""
        length = self.user32.GetWindowTextLengthW(hwnd)
        buffer = ctypes.create_unicode_buffer(length + 1)
        self.user32.GetWindowTextW(hwnd, buffer, length + 1)
        return buffer.value

    def foreground_class(self) -> str:
        hwnd = self.user32.GetForegroundWindow()
        return window_class(self.user32, hwnd) if hwnd else ""

    def _open_clipboard(self) -> None:
        for _ in range(10):  # another program may hold it for a moment
            if self.user32.OpenClipboard(None):
                return
            time.sleep(0.02)
        raise OSError("no se pudo abrir el portapapeles")

    def get_clipboard_text(self) -> str | None:
        self._open_clipboard()
        try:
            handle = self.user32.GetClipboardData(CF_UNICODETEXT)
            if not handle:
                return None
            pointer = self.kernel32.GlobalLock(handle)
            if not pointer:
                return None
            try:
                return ctypes.wstring_at(pointer)
            finally:
                self.kernel32.GlobalUnlock(handle)
        finally:
            self.user32.CloseClipboard()

    def set_clipboard_text(self, text: str) -> None:
        data = ctypes.create_unicode_buffer(text)
        size = ctypes.sizeof(data)
        self._open_clipboard()
        try:
            self.user32.EmptyClipboard()
            handle = self.kernel32.GlobalAlloc(GMEM_MOVEABLE, size)
            if not handle:
                raise OSError("sin memoria para el portapapeles")
            pointer = self.kernel32.GlobalLock(handle)
            ctypes.memmove(pointer, data, size)
            self.kernel32.GlobalUnlock(handle)
            if not self.user32.SetClipboardData(CF_UNICODETEXT, handle):
                self.kernel32.GlobalFree(handle)  # on success the system owns it
                raise OSError("no se pudo escribir en el portapapeles")
        finally:
            self.user32.CloseClipboard()

    def _send_input(self, events: list[KeyEvent]) -> int:
        inputs = (INPUT * len(events))()
        for slot, event in zip(inputs, events):
            slot.type = INPUT_KEYBOARD
            slot.u.ki = KEYBDINPUT(event.vk, 0, KEYEVENTF_KEYUP if event.up else 0, 0, 0)
        return self.user32.SendInput(len(events), inputs, ctypes.sizeof(INPUT))

    def send_ctrl_v(self) -> bool:
        """False when Windows blocked the keys (e.g. the game runs as administrator and we do not)."""
        events = [KeyEvent(VK_CONTROL, False), KeyEvent(VK_V, False),
                  KeyEvent(VK_V, True), KeyEvent(VK_CONTROL, True)]
        return self._send_input(events) == len(events)


class Windows:
    def __init__(self, api=None):
        self.api = api if api is not None else Win32Api()

    def is_game_active(self) -> bool:
        try:
            return (self.api.foreground_title() == GAME_TITLE
                    and self.api.foreground_class() not in EXPLORER_CLASSES)
        except OSError:
            return False

    def clipboard_get(self) -> str | None:
        try:
            return self.api.get_clipboard_text()
        except OSError:
            return None

    def clipboard_set(self, text: str) -> None:
        try:
            self.api.set_clipboard_text(text)
        except OSError:
            pass  # same as Linux: a failed write only means this paste is skipped by the addon's checks

    def paste_if_game_active(self) -> bool:
        """Sends Ctrl+V only (never Enter), re-checking the active window right before the key."""
        if not self.is_game_active():
            return False
        return bool(self.api.send_ctrl_v())


def enable_dpi_awareness(user32=None, shcore=None) -> bool:
    """Makes window coordinates real pixels, as in Pillow's screenshots, when Windows scales the display.

    Without it, ClientToScreen returns scaled coordinates at 125% or 150% and the capture misses the block.
    Returns True when the process is DPI aware (already or now).
    """
    user32 = user32 if user32 is not None else ctypes.WinDLL("user32", use_last_error=True)
    set_context = getattr(user32, "SetProcessDpiAwarenessContext", None)
    if set_context is not None:
        set_context.argtypes = [ctypes.c_void_p]
        if set_context(ctypes.c_void_p(-4)):  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 (Windows 10 1703+)
            return True
    try:
        shcore = shcore if shcore is not None else ctypes.WinDLL("shcore")
        if shcore.SetProcessDpiAwareness(2) == 0:  # PROCESS_PER_MONITOR_DPI_AWARE (Windows 8.1+)
            return True
    except (OSError, AttributeError):  # old Windows builds lack these functions (verifier F7)
        pass
    return is_dpi_aware(user32)


def is_dpi_aware(user32=None) -> bool:
    user32 = user32 if user32 is not None else ctypes.WinDLL("user32", use_last_error=True)
    try:
        user32.GetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        user32.GetAwarenessFromDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        return user32.GetAwarenessFromDpiAwarenessContext(user32.GetThreadDpiAwarenessContext()) != 0
    except AttributeError:
        return False


def window_class(user32, hwnd) -> str:
    buffer = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buffer, 256)
    return buffer.value


def find_game_window():
    """Handle of the game window, skipping File Explorer windows with the same title (verifier F1, F3)."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowExW.restype = wintypes.HWND
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    hwnd = None
    while True:
        hwnd = user32.FindWindowExW(None, hwnd, None, GAME_TITLE)
        if not hwnd:
            return None
        if window_class(user32, hwnd) not in EXPLORER_CLASSES:
            return hwnd


def client_origin(hwnd) -> tuple[int, int]:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    point = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(point))
    return point.x, point.y
