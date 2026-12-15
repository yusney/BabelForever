"""Capture tests (S6): grid location, decoding from an image, and seq deduplication."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app"))

from PIL import Image  # noqa: E402

from babelforever import capture, protocol  # noqa: E402

BACKGROUND = (26, 27, 38)


def paint(payload: str, cell: int = 4, ox: int = 0, oy: int = 0, size=(600, 200)) -> Image.Image:
    """Paints cells the way the addon does, with slightly impure colours."""
    img = Image.new("RGB", size, BACKGROUND)
    for i, v in enumerate(protocol.build_cells(payload.encode("utf-8"))):
        row, col = divmod(i, protocol.COLS)
        color = (230 if v & 4 else 20, 235 if v & 2 else 15, 240 if v & 1 else 25)
        img.paste(color, (ox + col * cell, oy + row * cell, ox + (col + 1) * cell, oy + (row + 1) * cell))
    return img


class GridTest(unittest.TestCase):
    def test_finds_grid_with_offsets_and_sizes(self):
        for cell, ox, oy in [(4, 0, 0), (4, 1, 1), (2, 3, 0), (6, 5, 2)]:
            with self.subTest(cell=cell, ox=ox, oy=oy):
                grid = capture.find_grid(paint("BF1|MSG|1|WHISPER|Kara|hola", cell, ox, oy))
                self.assertIsNotNone(grid)
                self.assertEqual(grid.cell, cell)

    def test_no_grid_when_block_hidden(self):
        self.assertIsNone(capture.find_grid(Image.new("RGB", (600, 200), BACKGROUND)))


class ReadMessageTest(unittest.TestCase):
    def test_reads_message_from_image(self):
        payload = "BF1|MSG|42|WHISPER|Don Duque|¿Vienes a la mazmorra? ñ"
        img = paint(payload, 4, 1, 1)
        msg = capture.read_message(img, capture.find_grid(img))
        self.assertEqual(msg, protocol.Message(42, "WHISPER", "Don Duque", "¿Vienes a la mazmorra? ñ"))

    def test_reads_ready_frame(self):
        img = paint("BF1|RDY|2", 4, 1, 1)
        self.assertEqual(capture.read_frame(img, capture.find_grid(img)), protocol.Ready(2))

    def test_corrupted_cell_is_rejected(self):
        img = paint("BF1|MSG|42|WHISPER|Kara|hola", 4, 0, 0)
        grid = capture.find_grid(img)
        img.paste((0, 0, 0), (5 * 4, 2 * 4, 6 * 4, 3 * 4))  # row 2, col 5 (a data cell)
        self.assertIsNone(capture.read_message(img, grid))


class DeduperTest(unittest.TestCase):
    def test_same_seq_within_window_is_duplicate(self):
        d = capture.Deduper(window_seconds=3.0)
        self.assertTrue(d.is_new(7, now=10.0))
        self.assertFalse(d.is_new(7, now=10.1))
        self.assertTrue(d.is_new(8, now=10.2))
        self.assertFalse(d.is_new(7, now=10.3))  # A-B-A flicker

    def test_seq_reused_after_window_is_new(self):
        d = capture.Deduper(window_seconds=3.0)
        self.assertTrue(d.is_new(1, now=10.0))
        self.assertTrue(d.is_new(1, now=20.0))  # addon reloaded and restarted at 1


class FormatTest(unittest.TestCase):
    def test_terminal_line(self):
        msg = protocol.Message(1, "WHISPER", "Kara", "Hola qué tal")
        self.assertEqual(capture.format_line(msg), "[Susurro] Kara: Hola qué tal")


if __name__ == "__main__":
    unittest.main()
