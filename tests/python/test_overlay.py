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


class RemainingTextTest(unittest.TestCase):
    def test_texts(self):
        self.assertEqual(overlay.remaining_text(None), "")
        self.assertEqual(overlay.remaining_text(87), "Quedan 87 traducciones hoy")
        self.assertEqual(overlay.remaining_text(1), "Queda 1 traducción hoy")
        self.assertEqual(overlay.remaining_text(0), "No quedan traducciones hoy")


class UsageTextTest(unittest.TestCase):
    def test_each_model_with_its_state(self):
        self.assertEqual(
            overlay.usage_text([("gpt-oss-20b", 0, False), ("gpt-oss-120b", 87, True), ("qwen3.8-27b", None, False)]),
            "Quedan hoy: gpt-oss-20b 0 · gpt-oss-120b en pausa · qwen3.8-27b sin usar")

    def test_empty_without_models(self):
        self.assertEqual(overlay.usage_text([]), "")


class SubtitlesTest(unittest.TestCase):
    """A chat-like box: the last 8 translations; hidden after 30 s without a new one."""

    def setUp(self):
        self.clock = Clock()
        self.subs = overlay.Subtitles(max_lines=8, idle_seconds=30, clock=self.clock)

    def test_translation_line(self):
        self.assertTrue(self.subs.add(entry()))
        self.assertEqual(self.subs.visible(), ["[Grupo] Kara: ¿Vienes?"])

    def test_history_shows_the_last_30_even_when_idle(self):
        # mejoras-juego S5: "volver a ver las últimas 30 traducciones".
        for i in range(35):
            self.subs.add(entry(sender=f"P{i}"))
        self.subs.toggle_history()
        shown = self.subs.visible()
        self.assertEqual(len(shown), 30)
        self.assertTrue(shown[0].startswith("[Grupo] P5:"))
        self.clock.now += 100
        self.assertEqual(len(self.subs.visible()), 30)
        self.subs.toggle_history()
        self.assertEqual(self.subs.visible(), [])

    def test_history_needs_something_to_show(self):
        self.subs.toggle_history()
        self.assertFalse(self.subs.history_on)
        self.assertFalse(self.subs.has_history())

    def test_closing_leaves_history_but_keeps_it(self):
        self.subs.add(entry())
        self.subs.toggle_history()
        self.subs.dismiss()
        self.assertFalse(self.subs.history_on)
        self.assertEqual(self.subs.visible(), [])
        self.assertTrue(self.subs.has_history())

    def test_clearing_the_history_empties_it_and_goes_back(self):
        # "un boton donde pueda limpiar el historico al lado del de volver"
        self.subs.add(entry())
        self.subs.toggle_history()
        self.subs.clear_history()
        self.assertFalse(self.subs.history_on)
        self.assertFalse(self.subs.has_history())
        self.assertEqual(self.subs.visible(), [])
        self.subs.add(entry(sender="Nuevo"))
        self.assertEqual(self.subs.visible(), ["[Grupo] Nuevo: ¿Vienes?"])

    def test_hidden_after_a_while_without_messages(self):
        self.subs.add(entry())
        self.clock.now = 29.9
        self.assertEqual(len(self.subs.visible()), 1)
        self.clock.now = 30.1
        self.assertEqual(self.subs.visible(), [])

    def test_new_message_shows_the_earlier_ones_again_like_a_chat(self):
        self.subs.add(entry(translated="uno", sender="A"))
        self.clock.now = 40
        self.assertEqual(self.subs.visible(), [])
        self.subs.add(entry(translated="dos", sender="B"))
        self.assertEqual(self.subs.visible(), ["[Grupo] A: uno", "[Grupo] B: dos"])
        self.clock.now = 65  # 25 s after the last one: all still there
        self.assertEqual(len(self.subs.visible()), 2)

    def test_at_most_eight_lines_newest_last(self):
        for n in range(10):
            self.subs.add(entry(translated=f"línea {n}", sender=f"P{n}"))
        lines = self.subs.visible()
        self.assertEqual(len(lines), 8)
        self.assertEqual((lines[0], lines[-1]), ("[Grupo] P2: línea 2", "[Grupo] P9: línea 9"))

    def test_nothing_to_show(self):
        reply = pipeline.Entry(protocol.Reply(2, "WHISPER", "Kara", "vale"),
                               translate.Translation("vale", "ok", "es", "api"), None, 300)
        for skipped in (entry(already_own=True), entry(translated=None, error="sin red"), reply):
            self.assertFalse(self.subs.add(skipped))
        self.assertEqual(self.subs.visible(), [])

    def test_closed_lines_are_not_shown_again(self):
        self.subs.add(entry(translated="uno", sender="A"))
        self.subs.dismiss()
        self.assertEqual(self.subs.visible(), [])
        self.subs.add(entry(translated="dos", sender="B"))
        self.assertEqual(self.subs.visible(), ["[Grupo] B: dos"])

    def test_whisper_label(self):
        self.subs.add(entry(chat_type="WHISPER", sender="Bob", translated="hola"))
        self.assertEqual(self.subs.visible(), ["[Susurro] Bob: hola"])


class PositionTest(unittest.TestCase):
    def test_saved_and_loaded(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "sub" / "subtitulos"
            self.assertIsNone(overlay.load_position(path))
            overlay.save_position(path, 120, -45)
            self.assertEqual(overlay.load_position(path), (120, -45))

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
    def setUp(self):
        import tkinter as tk
        self.root = tk.Tk()
        self.root.withdraw()
        self.tmp = tempfile.TemporaryDirectory()
        self.path = pathlib.Path(self.tmp.name) / "subtitulos"

    def tearDown(self):
        self.root.destroy()
        self.tmp.cleanup()

    def test_shown_with_lines_hidden_when_empty(self):
        strip = overlay.Strip(self.root, self.path)
        self.assertEqual(strip.window.state(), "withdrawn")
        strip.show(["[Grupo] Kara: ¿Vienes?"], game_origin=(100, 50))
        self.root.update()
        self.assertEqual(strip.window.state(), "normal")
        self.assertTrue(strip.window.overrideredirect())
        self.assertEqual(strip.text(), "[Grupo] Kara: ¿Vienes?")
        strip.show([], game_origin=(100, 50))
        self.root.update()
        self.assertEqual(strip.window.state(), "withdrawn")

    def test_footer_shows_the_remaining_translations(self):
        strip = overlay.Strip(self.root, self.path)
        strip.show(["línea"], game_origin=(0, 0), footer="Quedan 87 traducciones hoy")
        self.root.update()
        self.assertEqual(strip.footer.cget("text"), "Quedan 87 traducciones hoy")

    def test_clear_button_only_next_to_volver(self):
        calls = []
        strip = overlay.Strip(self.root, self.path, on_clear=lambda: calls.append("c"))
        strip.show(["línea"], game_origin=(0, 0))
        self.root.update()
        self.assertFalse(strip.clear_button.winfo_ismapped())
        strip.show(["vieja"], game_origin=(0, 0), history=True)
        self.root.update()
        self.assertTrue(strip.clear_button.winfo_ismapped())
        self.assertEqual(strip.clear_button.cget("text"), "Limpiar")
        strip.clear_button.event_generate("<ButtonRelease-1>")
        self.root.update()
        self.assertEqual(calls, ["c"])
        strip.show(["línea"], game_origin=(0, 0))
        self.root.update()
        self.assertFalse(strip.clear_button.winfo_ismapped())

    def test_history_button_and_tab(self):
        calls = []
        strip = overlay.Strip(self.root, self.path, on_history=lambda: calls.append("h"))
        strip.show(["línea"], game_origin=(0, 0))
        self.root.update()
        self.assertEqual(strip.history_button.cget("text"), "Historial")
        strip.history_button.event_generate("<ButtonRelease-1>")
        self.root.update()
        self.assertEqual(calls, ["h"])
        strip.show(["vieja"], game_origin=(0, 0), history=True)
        self.root.update()
        self.assertEqual(strip.history_button.cget("text"), "Volver")
        self.assertEqual(strip.tab.state(), "withdrawn")
        strip.show([], game_origin=(0, 0), tab=True)
        self.root.update()
        self.assertEqual(strip.window.state(), "withdrawn")
        self.assertEqual(strip.tab.state(), "normal")
        strip.tab_label.event_generate("<ButtonRelease-1>")
        self.root.update()
        self.assertEqual(calls, ["h", "h"])
        strip.show([], game_origin=(0, 0), tab=False)
        self.root.update()
        self.assertEqual(strip.tab.state(), "withdrawn")

    def test_close_button_calls_back(self):
        closed = []
        strip = overlay.Strip(self.root, self.path, on_close=lambda: closed.append(True))
        strip.show(["línea"], game_origin=(0, 0))
        self.root.update()
        strip.close_button.event_generate("<ButtonRelease-1>")
        self.root.update()
        self.assertEqual(closed, [True])
        self.assertEqual(strip.window.state(), "withdrawn")

    def test_follows_the_game_window(self):
        strip = overlay.Strip(self.root, self.path)
        strip.show(["línea"], game_origin=(100, 50))
        self.assertEqual(strip.place(), (100 + overlay.OFFSET[0], 50 + overlay.OFFSET[1]))
        self.root.update()
        self.assertEqual((strip.window.winfo_x(), strip.window.winfo_y()), strip.place())  # really there
        strip.show(["línea"], game_origin=(400, 300))  # the player moved the game window
        self.assertEqual(strip.place(), (400 + overlay.OFFSET[0], 300 + overlay.OFFSET[1]))

    def test_drag_is_saved_relative_to_the_game(self):
        strip = overlay.Strip(self.root, self.path)
        strip.show(["línea"], game_origin=(100, 50))
        x, y = strip.place()
        strip._start_drag(Event(x + 5, y + 5))
        strip._drag_to(Event(x + 5 + 30, y + 5 - 20))
        strip._end_drag(None)
        rel = (overlay.OFFSET[0] + 30, overlay.OFFSET[1] - 20)
        self.assertEqual(overlay.load_position(self.path), rel)
        again = overlay.Strip(self.root, self.path)
        again.show(["línea"], game_origin=(0, 0))
        self.assertEqual(again.place(), rel)


class Event:
    def __init__(self, x_root, y_root):
        self.x_root, self.y_root = x_root, y_root


if __name__ == "__main__":
    unittest.main()
