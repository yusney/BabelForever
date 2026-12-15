"""Phase 0: reads the BabelProbe pixel frame from the game window and measures reliability.

Usage: python3 captura.py [seconds]   (in game: /probe pixel)
Works on Linux X11 (needs xdotool) and Windows. Only depends on Pillow.
"""
import subprocess
import sys
import time

from PIL import ImageGrab

COLS = 64
SEARCH_W, SEARCH_H = 600, 200


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def game_window_origin():
    """Returns (x, y) of the game window client area on screen."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, "World of Warcraft")
        if not hwnd:
            sys.exit("No encuentro la ventana 'World of Warcraft'.")
        pt = wintypes.POINT(0, 0)
        user32.ClientToScreen(hwnd, ctypes.byref(pt))
        return pt.x, pt.y
    out = subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "^World of Warcraft$"],
                         capture_output=True, text=True).stdout.split()
    if not out:
        sys.exit("No encuentro la ventana 'World of Warcraft' (¿está abierto el juego?).")
    geo = subprocess.run(["xdotool", "getwindowgeometry", "--shell", out[-1]],
                         capture_output=True, text=True).stdout
    values = dict(line.split("=", 1) for line in geo.split())
    return int(values["X"]), int(values["Y"])


def cell_value(rgb):
    r, g, b = rgb[:3]
    return (4 if r >= 128 else 0) + (2 if g >= 128 else 0) + (1 if b >= 128 else 0)


def find_grid(img):
    """Finds cell size and offset where the calibration row reads 0..7 repeated."""
    px = img.load()
    for size in range(1, 13):
        if COLS * size > img.width:
            break
        hits = [(ox, oy) for oy in range(0, 12) for ox in range(0, 12)
                if all(cell_value(px[ox + c * size + size // 2, oy + size // 2]) == c % 8 for c in range(COLS))]
        if hits:
            # Sample at the middle of the valid offsets, i.e. near the cell centre.
            xs = sorted({h[0] for h in hits})
            ys = sorted({h[1] for h in hits})
            return size, xs[len(xs) // 2], ys[len(ys) // 2]
    return None


def decode(img, size, ox, oy):
    """Returns (payload bytes or None, reason)."""
    px = img.load()
    half = size // 2
    max_rows = (img.height - oy) // size

    def cells_from(row_start, count):
        values = []
        for i in range(count):
            r, c = row_start + i // COLS, i % COLS
            if r >= max_rows:
                return None
            values.append(cell_value(px[ox + c * size + half, oy + r * size + half]))
        return values

    def to_bytes(values):
        bits = "".join(format(v, "03b") for v in values)
        return bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits) - 7, 8))

    head = cells_from(1, 6)  # 18 bits -> first 2 bytes (length)
    if head is None:
        return None, "fuera de la región"
    length = int.from_bytes(to_bytes(head)[:2], "big")
    if length == 0 or length > 1000:
        return None, "longitud inválida"
    total_bytes = 2 + length + 2
    raw = cells_from(1, (total_bytes * 8 + 2) // 3)
    if raw is None:
        return None, "fuera de la región"
    data = to_bytes(raw)[:total_bytes]
    payload, crc = data[2:2 + length], int.from_bytes(data[2 + length:], "big")
    if crc16(payload) != crc:
        return None, "CRC"
    return payload, "ok"


def main():
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 60
    x, y = game_window_origin()
    bbox = (x, y, x + SEARCH_W, y + SEARCH_H)
    print(f"Ventana del juego en ({x}, {y}). Buscando la trama...")
    img = ImageGrab.grab(bbox=bbox, all_screens=True) if sys.platform == "win32" else ImageGrab.grab(bbox=bbox)
    grid = find_grid(img)
    if not grid:
        img.save("captura_fallida.png")
        sys.exit("No encuentro la fila de calibración. ¿Escribiste /probe pixel? Guardé captura_fallida.png.")
    size, ox, oy = grid
    px = img.load()
    colors = sorted({px[ox + c * size + size // 2, oy + size // 2][:3] for c in range(8)})
    print(f"Celda de {size} px, desplazamiento ({ox}, {oy}). Colores reales de calibración: {colors}")

    grabs = ok = 0
    errors = {}
    seqs = []
    first_text = None
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        img = ImageGrab.grab(bbox=bbox)
        grabs += 1
        payload, reason = decode(img, size, ox, oy)
        if payload is None:
            errors[reason] = errors.get(reason, 0) + 1
            continue
        ok += 1
        parts = payload.decode("utf-8", errors="replace").split("|", 2)
        if len(parts) == 3:
            seq = int(parts[1])
            if not seqs or seqs[-1] != seq:
                seqs.append(seq)
            first_text = first_text or parts[2]

    elapsed = seconds
    expected = (seqs[-1] - seqs[0] + 1) if seqs else 0
    print(f"\nCapturas: {grabs} en {elapsed:.0f} s ({grabs / elapsed:.1f} por segundo)")
    print(f"Tramas válidas: {ok} ({100 * ok / max(grabs, 1):.1f} %). Errores: {errors or 'ninguno'}")
    print(f"Secuencias distintas: {len(seqs)} de {expected} emitidas ({100 * len(seqs) / max(expected, 1):.1f} %)")
    print(f"Texto decodificado: {first_text!r}")
    print("Esperado:            'Hola ñ áéíóú ¿¡ test 123'")


if __name__ == "__main__":
    main()
