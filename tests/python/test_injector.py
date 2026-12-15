"""Injector tests (phase 3 S4): paste only when the receiver is ready and the game is active."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app"))

from babelforever import injector, pipeline, protocol, translate  # noqa: E402


class FakePlatform:
    def __init__(self, active=True, clipboard="user text"):
        self.active, self.clipboard, self.pasted, self.history = active, clipboard, [], []

    def is_game_active(self):
        return self.active

    def clipboard_get(self):
        return self.clipboard

    def clipboard_set(self, text):
        self.history.append(text)
        self.clipboard = text

    def paste_and_enter(self):
        self.pasted.append(self.clipboard)


def entry(seq, text="Are you coming?", translated="¿Vienes?", already_own=False, error=None):
    msg = protocol.Message(seq, "WHISPER", "Kara", text)
    tr = None if translated is None else translate.Translation(text, translated, "en", "api", already_own)
    return pipeline.Entry(msg, tr, error, 100)


def make(platform=None):
    platform = platform or FakePlatform()
    return injector.Injector(platform, sleep=lambda s: None), platform


class PayloadTest(unittest.TestCase):
    def test_translated_message(self):
        self.assertEqual(injector.payload_for(entry(5)), "BF1|MSG|5|WHISPER|Kara|¿Vienes?")

    def test_nothing_to_show_gives_done(self):
        self.assertEqual(injector.payload_for(entry(6, translated="hola", already_own=True)), "BF1|DONE|6")
        self.assertEqual(injector.payload_for(entry(7, translated=None, error="api: HTTP 429")), "BF1|DONE|7")
        self.assertEqual(injector.payload_for(entry(8, text="123", translated=None)), "BF1|DONE|8")

    def test_newlines_are_flattened(self):
        self.assertEqual(injector.payload_for(entry(9, translated="hola\nqué tal\r\n")),
                         "BF1|MSG|9|WHISPER|Kara|hola qué tal")


class InjectTest(unittest.TestCase):
    def test_pastes_when_ready_and_active_and_restores_clipboard(self):
        inj, plat = make()
        inj.add(entry(1), now=0.0)
        self.assertTrue(inj.step(ready=True, now=0.5))
        self.assertEqual(plat.pasted, ["BF1|MSG|1|WHISPER|Kara|¿Vienes?"])
        self.assertEqual(plat.clipboard, "user text")

    def test_waits_while_not_ready_or_game_inactive(self):
        inj, plat = make(FakePlatform(active=False))
        inj.add(entry(1), now=0.0)
        self.assertFalse(inj.step(ready=False, now=0.5))
        self.assertFalse(inj.step(ready=True, now=0.6))
        plat.active = True
        self.assertTrue(inj.step(ready=True, now=0.7))

    def test_keeps_order_and_spacing(self):
        inj, plat = make()
        inj.add(entry(1), now=0.0)
        inj.add(entry(2, translated="Dos"), now=0.0)
        self.assertTrue(inj.step(ready=True, now=1.0))
        self.assertFalse(inj.step(ready=True, now=1.2))  # under 400 ms since last paste
        self.assertTrue(inj.step(ready=True, now=1.5))
        self.assertEqual([p.split("|")[2] for p in plat.pasted], ["1", "2"])

    def test_expired_results_are_dropped(self):
        inj, plat = make()
        inj.add(entry(1), now=0.0)
        self.assertFalse(inj.step(ready=True, now=16.0))
        self.assertEqual(plat.pasted, [])

    def test_no_clipboard_to_restore_leaves_payload_cleared(self):
        inj, plat = make(FakePlatform(clipboard=None))
        inj.add(entry(1), now=0.0)
        inj.step(ready=True, now=0.5)
        self.assertEqual(plat.clipboard, "")


if __name__ == "__main__":
    unittest.main()
