"""Pipeline tests (S6): one captured message becomes one displayable entry."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app"))

from babelforever import pipeline, protocol, translate  # noqa: E402

MSG = protocol.Message(3, "WHISPER", "Kara", "Are you coming?")


class StubTranslator:
    def __init__(self, result=None, error=None):
        self.result, self.error = result, error

    def translate(self, text):
        if self.error:
            raise translate.TranslationFailed(self.error)
        return self.result


class ProcessTest(unittest.TestCase):
    def test_translated_entry(self):
        tr = translate.Translation("Are you coming?", "¿Vienes?", "en", "api")
        entry = pipeline.process(MSG, StubTranslator(tr), captured_at=10.0, clock=lambda: 10.4)
        self.assertEqual((entry.message, entry.translation, entry.error), (MSG, tr, None))
        self.assertEqual(entry.latency_ms, 400)

    def test_failed_entry_keeps_reason(self):
        entry = pipeline.process(MSG, StubTranslator(error="api: HTTP 429"), captured_at=0.0, clock=lambda: 0.1)
        self.assertIsNone(entry.translation)
        self.assertEqual(entry.error, "api: HTTP 429")

    def test_terminal_lines(self):
        tr = translate.Translation("Are you coming?", "¿Vienes?", "en", "api")
        entry = pipeline.Entry(MSG, tr, None, 400)
        self.assertEqual(pipeline.terminal_lines(entry),
                         ["[Susurro] Kara: ¿Vienes?", "    original: Are you coming?  (api, 400 ms)"])
        untranslated = pipeline.Entry(MSG, None, "api: HTTP 429", 120)
        self.assertEqual(pipeline.terminal_lines(untranslated),
                         ["[Susurro] Kara: Are you coming?", "    sin traducir: api: HTTP 429"])
        skipped = pipeline.Entry(protocol.Message(4, "WHISPER", "Kara", "123"), None, None, 1)
        self.assertEqual(pipeline.terminal_lines(skipped), ["[Susurro] Kara: 123"])


if __name__ == "__main__":
    unittest.main()


class PipelineRobustnessTest(unittest.TestCase):
    def test_unexpected_error_does_not_escape(self):
        class Exploding:
            def translate(self, text):
                raise RuntimeError("boom")

        entry = pipeline.process(MSG, Exploding(), captured_at=0.0, clock=lambda: 0.0)
        self.assertEqual(entry.error, "error inesperado al traducir")


class ReadinessTest(unittest.TestCase):
    def test_ready_only_if_latest_capture_was_ready_and_recent(self):
        self.assertTrue(pipeline.is_ready(True, ready_seen_at=10.0, now=10.05))
        self.assertFalse(pipeline.is_ready(False, ready_seen_at=10.0, now=10.05))  # newer capture had no RDY
        self.assertFalse(pipeline.is_ready(True, ready_seen_at=10.0, now=10.3))   # stale


class MessageLanguageTest(unittest.TestCase):
    def test_message_is_shown_in_the_language_chosen_in_the_game(self):
        calls = []

        class Spy:
            def translate(self, text, target=None):
                calls.append((text, target))
                return translate.Translation(text, "hello all", "es", "api")

        pipeline.process(protocol.Message(7, "PARTY", "Kara", "hola a todos", "en"), Spy(), 0.0, clock=lambda: 0.1)
        pipeline.process(protocol.Message(8, "PARTY", "Kara", "hi all"), Spy(), 0.0, clock=lambda: 0.1)
        self.assertEqual(calls, [("hola a todos", "en"), ("hi all", None)])


class ReplyProcessTest(unittest.TestCase):
    def test_reply_is_translated_into_their_language(self):
        calls = []

        class Spy:
            def translate(self, text, target=None):
                calls.append((text, target))
                return translate.Translation(text, "OK, coming", "es", "api")

            def translate_reply(self, text, lang=None):
                return self.translate(text, target=lang or "en")

        entry = pipeline.process(protocol.Reply(3, "WHISPER", "Kara", "vale, voy"), Spy(), 0.0, clock=lambda: 0.2)
        self.assertEqual(calls, [("vale, voy", "en")])
        self.assertEqual(entry.translation.text, "OK, coming")
        pipeline.process(protocol.Reply(4, "WHISPER", "Joao", "vale, voy", "pt"), Spy(), 0.0, clock=lambda: 0.2)
        self.assertEqual(calls[-1], ("vale, voy", "pt"))

    def test_reply_in_another_language_shows_it(self):
        reply = protocol.Reply(3, "WHISPER", "Joao", "vamos", "pt")
        entry = pipeline.Entry(reply, translate.Translation("vamos", "vamos lá", "es", "api"), None, 300)
        self.assertEqual(pipeline.terminal_lines(entry)[0], "[Tú → Joao/pt] vamos lá")

    def test_reply_terminal_line(self):
        reply = protocol.Reply(3, "GUILD", None, "vamos")
        entry = pipeline.Entry(reply, translate.Translation("vamos", "let's go", "es", "api"), None, 300)
        self.assertEqual(pipeline.terminal_lines(entry)[0], "[Tú → Hermandad] let's go")
