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

    def paste_if_game_active(self):
        if not self.is_game_active():
            return False
        self.pasted.append(self.clipboard)
        return True


def entry(seq, text="Are you coming?", translated="¿Vienes?", already_own=False, error=None):
    msg = protocol.Message(seq, "WHISPER", "Kara", text)
    tr = None if translated is None else translate.Translation(text, translated, "en", "api", already_own)
    return pipeline.Entry(msg, tr, error, 100)


def reply(seq, translated="OK, coming"):
    msg = protocol.Reply(seq, "WHISPER", "Kara", "vale, voy")
    return pipeline.Entry(msg, translate.Translation("vale, voy", translated, "es", "api"), None, 100)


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


def reply_entry(seq, text="vale, voy", translated="OK, coming", already_own=False, error=None):
    reply = protocol.Reply(seq, "WHISPER", "Kara-Mograine", text)
    tr = None if translated is None else translate.Translation(text, translated, "es", "api", already_own)
    return pipeline.Entry(reply, tr, error, 100)


class ReplyPayloadTest(unittest.TestCase):
    def test_translated_reply_is_sent(self):
        self.assertEqual(injector.payload_for(reply_entry(3)), "BF1|SEND|3|OK, coming")

    def test_reply_already_english_or_untranslatable_is_sent_as_typed(self):
        self.assertEqual(injector.payload_for(reply_entry(4, text="ok", translated="ok", already_own=True)),
                         "BF1|SEND|4|ok")
        self.assertEqual(injector.payload_for(reply_entry(5, text="123", translated=None)), "BF1|SEND|5|123")

    def test_empty_translation_gives_done(self):
        self.assertEqual(injector.payload_for(reply_entry(7, translated="  ")), "BF1|DONE|7")

    def test_failed_reply_gives_done(self):
        self.assertEqual(injector.payload_for(reply_entry(6, translated=None, error="api: HTTP 429")),
                         "BF1|DONE|6")


class InjectTest(unittest.TestCase):
    def test_pastes_when_ready_and_active_and_restores_clipboard(self):
        inj, plat = make()
        inj.add(reply(1), now=0.0)
        self.assertTrue(inj.step(ready=True, now=0.5))
        self.assertEqual(plat.pasted, ["BF1|SEND|1|OK, coming"])
        self.assertEqual(plat.clipboard, "user text")

    def test_waits_while_not_ready_or_game_inactive(self):
        inj, plat = make(FakePlatform(active=False))
        inj.add(reply(1), now=0.0)
        self.assertFalse(inj.step(ready=False, now=0.5))
        self.assertFalse(inj.step(ready=True, now=0.6))
        plat.active = True
        self.assertTrue(inj.step(ready=True, now=0.7))

    def test_keeps_order_and_spacing(self):
        inj, plat = make()
        inj.add(reply(1), now=0.0)
        inj.add(reply(2, translated="Two"), now=0.0)
        self.assertTrue(inj.step(ready=True, now=1.0))
        self.assertFalse(inj.step(ready=True, now=1.2))  # under 400 ms since last paste
        self.assertTrue(inj.step(ready=True, now=1.5))
        self.assertEqual([p.split("|")[2] for p in plat.pasted], ["1", "2"])

    def test_expired_results_are_dropped(self):
        inj, plat = make()
        inj.add(reply(1), now=0.0)
        self.assertFalse(inj.step(ready=True, now=13.0))
        self.assertEqual(plat.pasted, [])

    def test_age_counts_from_capture_not_translation(self):
        inj, plat = make()
        slow = pipeline.Entry(protocol.Reply(1, "WHISPER", "Kara", "hola"),
                              translate.Translation("hola", "hi", "es", "api"), None, 5000)
        inj.add(slow, now=10.0)  # captured at 5.0
        self.assertFalse(inj.step(ready=True, now=17.5))
        self.assertEqual(plat.pasted, [])

    def test_window_lost_right_before_key_keeps_result_and_restores_clipboard(self):
        class Flaky(FakePlatform):
            answers = [True, False]  # active at the first check, gone right before the key

            def is_game_active(self):
                return self.answers.pop(0) if self.answers else True

        plat = Flaky()
        inj, _ = make(plat)
        inj.add(reply(1), now=0.0)
        self.assertFalse(inj.step(ready=True, now=0.5))
        self.assertEqual(plat.pasted, [])
        self.assertEqual(plat.clipboard, "user text")
        self.assertTrue(inj.step(ready=True, now=1.0))  # retried later
        self.assertEqual(len(plat.pasted), 1)

    def test_incoming_messages_are_not_pasted(self):
        # subtitulos S6: they are shown as subtitles; pasting them would make the addon wait for the keyboard.
        inj, plat = make()
        inj.add(entry(1), now=0.0)
        inj.add(entry(2, translated=None), now=0.0)
        self.assertFalse(inj.step(ready=True, now=0.5))
        self.assertEqual(plat.pasted, [])

    def test_platform_has_no_enter_key(self):
        from babelforever.platform import linux
        self.assertFalse(hasattr(linux.LinuxX11, "paste_and_enter"))

    def test_no_clipboard_to_restore_leaves_payload_cleared(self):
        inj, plat = make(FakePlatform(clipboard=None))
        inj.add(reply(1), now=0.0)
        inj.step(ready=True, now=0.5)
        self.assertEqual(plat.clipboard, "")


if __name__ == "__main__":
    unittest.main()
