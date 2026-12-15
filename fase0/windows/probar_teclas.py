"""Phase 0 (Windows): checks that SendInput with KEYEVENTF_UNICODE can type into the WoW chat box.

Requires the BabelProbe addon enabled in the game. Run: python probar_teclas.py
"""
import ctypes
import time
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
VK_RETURN = 0x0D
ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


def send(vk=0, scan=0, flags=0):
    inp = INPUT(type=INPUT_KEYBOARD)
    inp.u.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags)
    if user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT)) != 1:
        raise ctypes.WinError(ctypes.get_last_error())


def press_enter():
    send(vk=VK_RETURN)
    send(vk=VK_RETURN, flags=KEYEVENTF_KEYUP)


def type_text(text):
    for code_unit in text.encode("utf-16-le").hex(" ", 2).split():
        unit = int.from_bytes(bytes.fromhex(code_unit), "little")
        send(scan=unit, flags=KEYEVENTF_UNICODE)
        send(scan=unit, flags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)
        time.sleep(0.03)


def type_line(text):
    press_enter()
    time.sleep(0.3)
    type_text(text)
    time.sleep(0.2)
    press_enter()
    time.sleep(0.8)


if __name__ == "__main__":
    print("Tienes 5 segundos para hacer clic en la ventana del juego (sin abrir el chat)...")
    time.sleep(5)
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(user32.GetForegroundWindow(), buf, 256)
    print("Ventana activa:", buf.value)
    type_line("/probe sendinput ascii ok 123")
    type_line("/probe sendinput no ascii: ñ á é ¿ ¡")
    print("Listo. Revisa en el chat las lineas RECIBIDO y BYTES de BabelProbe.")
