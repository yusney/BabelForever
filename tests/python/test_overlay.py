"""Subtitles over the game (subtitulos S2-S5): translations shown at once, without keyboard focus."""
import os
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app"))

from babelforever import config, overlay, pipeline, protocol, translate  # noqa: E402


def entry(text="Are you coming?", translated="¿Vienes?", chat_type="PARTY", sender="Kara", already_own=False,
          error=None):
    tr = None if translated is None else translate.Translation(text, translated, "en", "api", already_own)
    return pipeline.Entry(protocol.Message(1, chat_type, sender, text), tr, error, 300)


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class SubtitlesTest(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.subs = overlay.Subtitles(max_lines=3, seconds=10, clock=self.clock)

    def test_translation_line(self):
        self.assertTrue(self.subs.add(entry()))
        self.assertEqual(self.subs.visible(), ["[Grupo] Kara: ¿Vienes?"])

    def test_lines_expire(self):
        self.subs.add(entry())
        self.clock.now = 9.9
        self.assertEqual(len(self.subs.visible()), 1)
        self.clock.now = 10.1
        self.assertEqual(self.subs.visible(), [])

    def test_at_most_three_lines_newest_last(self):
        for n in range(5):
            self.subs.add(entry(translated=f"línea {n}", sender=f"P{n}"))
        self.assertEqual(self.subs.visible(), ["[Grupo] P2: línea 2", "[Grupo] P3: línea 3", "[Grupo] P4: línea 4"])

    def test_nothing_to_show(self):
        reply = pipeline.Entry(protocol.Reply(2, "WHISPER", "Kara", "vale"),
                               translate.Translation("vale", "ok", "es", "api"), None, 300)
        for skipped in (entry(already_own=True), entry(translated=None, error="sin red"), reply):
            self.assertFalse(self.subs.add(skipped))
        self.assertEqual(self.subs.visible(), [])

    def test_whisper_label(self):
        self.subs.add(entry(chat_type="WHISPER", sender="Bob", translated="hola"))
        self.assertEqual(self.subs.visible(), ["[Susurro] Bob: hola"])


class PositionTest(unittest.TestCase):
    def test_saved_and_loaded(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "sub" / "subtitulos"
            self.assertIsNone(overlay.load_position(path))
            overlay.save_position(path, 120, 45)
            self.assertEqual(overlay.load_position(path), (120, 45))

    def test_bad_file_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "subtitulos"
            path.write_text("basura", encoding="utf-8")
            self.assertIsNone(overlay.load_position(path))


class SubtitlesConfigTest(unittest.TestCase):
    def test_on_by_default_and_can_be_turned_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "config.toml"
            self.assertTrue(config.load(path, env={}).subtitles)
            path.write_text("subtitles = false\n", encoding="utf-8")
            self.assertFalse(config.load(path, env={}).subtitles)
            path.write_text('subtitles = "no"\n', encoding="utf-8")
            with self.assertRaises(config.ConfigError):
                config.load(path, env={})
        self.assertIn("subtitles = true", config.TEMPLATE)


def _display():
    if sys.platform == "win32":
        return True
    return bool(os.environ.get("DISPLAY"))


@unittest.skipUnless(_display(), "needs a display")
class StripTest(unittest.TestCase):
    def test_shown_with_lines_hidden_when_empty(self):
        import tkinter as tk
        root = tk.Tk()
        root.withdraw()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                strip = overlay.Strip(root, pathlib.Path(tmp) / "subtitulos", game_origin=lambda: (100, 50))
                self.assertEqual(strip.window.state(), "withdrawn")
                strip.show(["[Grupo] Kara: ¿Vienes?"])
                root.update()
                self.assertEqual(strip.window.state(), "normal")
                self.assertTrue(strip.window.overrideredirect())
                self.assertEqual(strip.text(), "[Grupo] Kara: ¿Vienes?")
                self.assertEqual((strip.x, strip.y), (160, 190))  # over the game window
                strip.show([])
                root.update()
                self.assertEqual(strip.window.state(), "withdrawn")
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
