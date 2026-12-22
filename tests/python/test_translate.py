"""Translation tests (S1, S4, S5): Groq API engine with simulated HTTP, filters, links, slang, cache, rate limit."""
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app"))

from babelforever import config, translate  # noqa: E402

SECRET = "gsk_test_SECRET_value_123"


class FakeFetch:
    """Records requests and answers with a canned body or raises an EngineError."""

    def __init__(self, body=None, error=None):
        self.body, self.error, self.requests = body, error, []

    def __call__(self, request, timeout):
        self.requests.append(request)
        if self.error:
            raise translate.EngineError(self.error)
        return self.body if isinstance(self.body, bytes) else json.dumps(self.body).encode("utf-8")


def api_body(content):
    return {"choices": [{"message": {"content": content}}]}


class ApiEngineTest(unittest.TestCase):
    def test_parses_json_answer_and_sends_key_only_in_header(self):
        fetch = FakeFetch(api_body('{"source": "en", "translation": "¿Vienes?"}'))
        engine = translate.ApiEngine("https://api.example/v1", "m1", SECRET, 5, fetch)
        result = engine.translate("Are you coming?", "es")
        self.assertEqual(result, translate.Result("¿Vienes?", "en"))
        req = fetch.requests[0]
        self.assertEqual(req.full_url, "https://api.example/v1/chat/completions")
        self.assertEqual(req.get_header("Authorization"), f"Bearer {SECRET}")
        body = json.loads(req.data)
        self.assertEqual(body["model"], "m1")
        self.assertNotIn(SECRET, req.full_url + req.data.decode())

    def test_accepts_answer_wrapped_in_code_fence(self):
        fetch = FakeFetch(api_body('```json\n{"source": "en", "translation": "hola"}\n```'))
        engine = translate.ApiEngine("https://api.example/v1", "m1", SECRET, 5, fetch)
        self.assertEqual(engine.translate("hi", "es").text, "hola")

    def test_invalid_answer_raises_engine_error(self):
        for content in ["not json", '{"translation": 5}', "{}"]:
            with self.subTest(content):
                fetch = FakeFetch(api_body(content))
                engine = translate.ApiEngine("https://api.example/v1", "m", SECRET, 5, fetch)
                with self.assertRaises(translate.EngineError) as ctx:
                    engine.translate("hi", "es")
                self.assertEqual(len(fetch.requests), 1)  # failed on the answer, not before sending
                self.assertEqual(str(ctx.exception), "respuesta no válida")

    def test_remaining_daily_requests_from_groq_headers(self):
        # mejoras-juego S2: Groq sends the requests left today in x-ratelimit-remaining-requests.
        raw = json.dumps(api_body('{"source": "en", "translation": "hola"}')).encode("utf-8")
        engine = translate.ApiEngine("https://api.example/v1", "m1", SECRET, 5,
                                     FakeFetch(translate.Body(raw, {"x-ratelimit-remaining-requests": "87"})))
        self.assertIsNone(engine.remaining)
        engine.translate("hello", "es")
        self.assertEqual(engine.remaining, 87)

    def test_remaining_unknown_without_the_header(self):
        engine = translate.ApiEngine("https://api.example/v1", "m1", SECRET, 5,
                                     FakeFetch(api_body('{"source": "en", "translation": "hola"}')))
        engine.translate("hello", "es")
        self.assertIsNone(engine.remaining)

    def test_bad_base_url_is_an_engine_error(self):
        fetch = FakeFetch(api_body("{}"))
        with self.assertRaises(translate.EngineError):
            translate.ApiEngine("api.example/v1", "m", SECRET, 5, fetch).translate("hi", "es")
        self.assertEqual(fetch.requests, [])

    def test_without_key_is_unavailable(self):
        fetch = FakeFetch(api_body("{}"))
        with self.assertRaises(translate.EngineError):
            translate.ApiEngine("https://api.example/v1", "m", "", 5, fetch).translate("hi", "es")
        self.assertEqual(fetch.requests, [])

    def test_reasoning_effort_sent_only_when_set(self):
        fetch = FakeFetch(api_body('{"source": "en", "translation": "hola"}'))
        translate.ApiEngine("https://api.example/v1", "m", SECRET, 5, fetch, reasoning_effort="low").translate("hi", "es")
        translate.ApiEngine("https://api.example/v1", "m", SECRET, 5, fetch).translate("hi", "es")
        self.assertEqual(json.loads(fetch.requests[0].data)["reasoning_effort"], "low")
        self.assertNotIn("reasoning_effort", json.loads(fetch.requests[1].data))

    def test_list_models(self):
        fetch = FakeFetch({"data": [{"id": "b-model"}, {"id": "a-model"}]})
        engine = translate.ApiEngine("https://api.example/v1", "m", SECRET, 5, fetch)
        self.assertEqual(engine.list_models(), ["a-model", "b-model"])
        self.assertEqual(fetch.requests[0].full_url, "https://api.example/v1/models")

    def test_repr_hides_key(self):
        engine = translate.ApiEngine("https://api.example/v1", "m", SECRET, 5, FakeFetch())
        self.assertNotIn(SECRET, repr(engine))



class StubEngine:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls = result, error, []

    def translate(self, text, target):
        self.calls.append(text)
        if self.error:
            raise translate.EngineError(self.error)
        return self.result if callable(self.result) is False else self.result(text)


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.slept = []

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


def make_translator(*engines, limit=30, clock=None):
    clock = clock or FakeClock()
    limiter = translate.RateLimiter(limit, clock=clock.time, sleep=clock.sleep)
    named = [(f"e{i}", e) for i, e in enumerate(engines)]
    return translate.Translator(named, my_lang="es", limiter=limiter)


class TranslatorTest(unittest.TestCase):
    def test_remaining_today_sums_the_models_that_reported(self):
        main, reserve, unknown = StubEngine(), StubEngine(), StubEngine()
        main.remaining, reserve.remaining = 87, 100
        self.assertEqual(make_translator(main, reserve, unknown).remaining_today(), 187)
        self.assertIsNone(make_translator(unknown).remaining_today())

    def test_falls_back_to_next_engine_and_reports_engine(self):
        first = StubEngine(error="HTTP 429")
        second = StubEngine(translate.Result("hola", "en"))
        t = make_translator(first, second).translate("hello")
        self.assertEqual((t.text, t.engine, t.already_own), ("hola", "e1", False))

    def test_all_engines_failing_raises_with_reasons_and_no_secret(self):
        tr = make_translator(StubEngine(error="HTTP 429"), StubEngine(error="sin conexión"))
        with self.assertRaises(translate.TranslationFailed) as ctx:
            tr.translate("hello")
        self.assertIn("HTTP 429", str(ctx.exception))
        self.assertIn("sin conexión", str(ctx.exception))

    def test_skips_text_without_letters(self):
        engine = StubEngine(translate.Result("x", "en"))
        tr = make_translator(engine)
        for text in ["", "   ", "123 456", "!!! ??", "😀😀", "|cff1eff00|Hitem:2589::|h[Linen Cloth]|h|r"]:
            with self.subTest(text):
                self.assertIsNone(tr.translate(text))
        self.assertEqual(engine.calls, [])

    def test_already_own_language_shows_original(self):
        t = make_translator(StubEngine(translate.Result("hola amigos", "es"))).translate("hola amigos")
        self.assertTrue(t.already_own)
        self.assertEqual(t.text, "hola amigos")

    def test_links_are_kept_verbatim(self):
        link = "|cff1eff00|Hitem:2589::|h[Linen Cloth]|h|r"
        engine = StubEngine(lambda text: translate.Result(text.replace("selling", "vendo"), "en"))
        t = make_translator(engine).translate(f"selling {link} cheap")
        self.assertNotIn("Linen", engine.calls[0])
        self.assertEqual(t.text, f"vendo {link} cheap")

    def test_missing_link_token_is_appended(self):
        link = "|cff1eff00|Hitem:2589::|h[Linen Cloth]|h|r"
        t = make_translator(StubEngine(translate.Result("vendo barato", "en"))).translate(f"selling {link} cheap")
        self.assertEqual(t.text, f"vendo barato {link}")

    def test_target_token_survives_the_translation(self):
        # mejoras-juego S4: "%t" is the target's name in the player's own phrases; the model never sees it.
        engine = StubEngine(lambda text: translate.Result(text.replace("gracias", "thanks"), "es"))
        t = make_translator(engine).translate_reply("gracias, %t")
        self.assertNotIn("%t", engine.calls[0])
        self.assertEqual(t.text, "thanks, %t")

    def test_slang_is_expanded_before_translating(self):
        engine = StubEngine(lambda text: translate.Result(text, "en"))
        make_translator(engine).translate("LFG need heals, ty")
        self.assertEqual(engine.calls[0], "looking for group need healer, thank you")

    def test_repeated_text_comes_from_cache(self):
        engine = StubEngine(translate.Result("hola", "en"))
        tr = make_translator(engine)
        tr.translate("hello")
        again = tr.translate("hello")
        self.assertEqual(len(engine.calls), 1)
        self.assertTrue(again.cached)

    def test_rate_limit_waits_instead_of_dropping(self):
        clock = FakeClock()
        engine = StubEngine(lambda text: translate.Result(text, "en"))
        tr = make_translator(engine, limit=2, clock=clock)
        for text in ["one", "two", "three"]:
            self.assertIsNotNone(tr.translate(text))
        self.assertEqual(len(engine.calls), 3)
        self.assertEqual(clock.slept, [60.0])


if __name__ == "__main__":
    unittest.main()


class RobustnessTest(unittest.TestCase):
    """Regression tests from the independent key-handling verification (finding 2)."""

    def test_unusual_network_errors_become_engine_errors(self):
        import http.client
        import ssl
        import unittest.mock as mock
        for exc in [http.client.IncompleteRead(b"x"), ssl.SSLError("bad"), http.client.InvalidURL("bad"),
                    http.client.BadStatusLine("x")]:
            with self.subTest(type(exc).__name__), mock.patch("urllib.request.urlopen", side_effect=exc):
                with self.assertRaises(translate.EngineError):
                    translate.default_fetch(translate.urllib.request.Request("https://x.example"), 1)

    def test_unexpected_engine_exception_falls_back(self):
        class Broken:
            def translate(self, text, target):
                raise RuntimeError(SECRET)

        t = make_translator(Broken(), StubEngine(translate.Result("hola", "en"))).translate("hello")
        self.assertEqual((t.text, t.engine), ("hola", "e1"))

    def test_unexpected_failure_message_hides_details(self):
        class Broken:
            def translate(self, text, target):
                raise RuntimeError(SECRET)

        with self.assertRaises(translate.TranslationFailed) as ctx:
            make_translator(Broken()).translate("hello")
        self.assertNotIn(SECRET, str(ctx.exception))


class TranslateReplyTest(unittest.TestCase):
    def test_reply_targets_their_language_and_cache_keeps_directions_apart(self):
        seen = []

        class Echo:
            def translate(self, text, target):
                seen.append(target)
                return translate.Result(f"<{target}>", "es" if target == "en" else "en")

        tr = translate.Translator([("api", Echo())], "es", translate.RateLimiter(100), their_lang="en")
        self.assertEqual(tr.translate_reply("vale voy").text, "<en>")
        self.assertEqual(tr.translate("vale voy").text, "<es>")
        self.assertEqual(seen, ["en", "es"])

    def test_reply_already_in_their_language(self):
        class Same:
            def translate(self, text, target):
                return translate.Result("ok", "en")

        tr = translate.Translator([("api", Same())], "es", translate.RateLimiter(100), their_lang="en")
        result = tr.translate_reply("ok then")
        self.assertTrue(result.already_own)
        self.assertEqual(result.text, "ok then")


class CacheLinksTest(unittest.TestCase):
    def test_cache_hit_keeps_the_links_of_the_new_message(self):
        class Echo:
            def translate(self, text, target):
                return translate.Result(text.replace("mira", "look at"), "es")

        tr = translate.Translator([("api", Echo())], "es", translate.RateLimiter(100), their_lang="en")
        tr.translate_reply("mira |cff0070dd|Hitem:111|h[Espada]|h|r")
        second = tr.translate_reply("mira |cff0070dd|Hitem:222|h[Hacha]|h|r")
        self.assertTrue(second.cached)
        self.assertEqual(second.text, "look at |cff0070dd|Hitem:222|h[Hacha]|h|r")

    def test_cache_hit_already_own_returns_the_new_text(self):
        class Same:
            def translate(self, text, target):
                return translate.Result(text, "en")

        tr = translate.Translator([("api", Same())], "es", translate.RateLimiter(100), their_lang="en")
        tr.translate_reply("look |cff0070dd|Hitem:111|h[A]|h|r")
        second = tr.translate_reply("look |cff0070dd|Hitem:222|h[B]|h|r")
        self.assertEqual(second.text, "look |cff0070dd|Hitem:222|h[B]|h|r")

    def test_slang_is_not_expanded_in_replies(self):
        seen = []

        class Spy:
            def translate(self, text, target):
                seen.append(text)
                return translate.Result("x", "es")

        tr = translate.Translator([("api", Spy())], "es", translate.RateLimiter(100), their_lang="en")
        tr.translate_reply("ty tank")
        self.assertEqual(seen, ["ty tank"])


class ReplyLanguageTest(unittest.TestCase):
    def test_reply_goes_into_the_chosen_language(self):
        engine = StubEngine(lambda text: translate.Result("vamos lá", "es"))
        seen = []
        original = engine.translate
        engine.translate = lambda text, target: (seen.append(target), original(text, target))[1]
        tr = translate.Translator([("api", engine)], "es", translate.RateLimiter(100), their_lang="en")
        self.assertEqual(tr.translate_reply("vamos", "pt").text, "vamos lá")
        tr.translate_reply("vamos")
        self.assertEqual(seen, ["pt", "en"])

    def test_reply_in_spanish_for_a_player_who_writes_another_language(self):
        engine = StubEngine(lambda text: translate.Result("gracias, voy", "en"))
        seen = []
        original = engine.translate
        engine.translate = lambda text, target: (seen.append(target), original(text, target))[1]
        tr = translate.Translator([("api", engine)], "es", translate.RateLimiter(100), their_lang="en")
        result = tr.translate_reply("thanks, coming", "es")
        self.assertEqual((result.text, result.already_own), ("gracias, voy", False))
        self.assertEqual(seen, ["es"])

    def test_prompt_names_each_reply_language(self):
        for code, name in (("pt", "Portuguese"), ("fr", "French"), ("de", "German"), ("ru", "Russian"),
                           ("it", "Italian"), ("es", "Spanish")):
            fetch = FakeFetch(api_body('{"source": "es", "translation": "x"}'))
            translate.ApiEngine("https://api.example/v1", "m", SECRET, 5, fetch).translate("hola", code)
            system = json.loads(fetch.requests[0].data)["messages"][0]["content"]
            self.assertIn(f"into {name}.", system)


class ReserveModelsTest(unittest.TestCase):
    """Free Groq accounts get 100 requests a day per model: use the reserve models when one runs out."""

    def setUp(self):
        self.clock = FakeClock()

    def make(self, *engines):
        limiter = translate.RateLimiter(100, clock=self.clock.time, sleep=self.clock.sleep)
        return translate.Translator([(f"e{i}", e) for i, e in enumerate(engines)], "es", limiter, clock=self.clock.time)

    def exhausted(self, retry_after=3600.0):
        engine = StubEngine()
        engine.translate = lambda text, target: (engine.calls.append(text),
                                                 (_ for _ in ()).throw(translate.EngineError("HTTP 429", retry_after)))[1]
        return engine

    def test_exhausted_model_is_skipped_until_its_limit_resets(self):
        first, second = self.exhausted(retry_after=600), StubEngine(translate.Result("hola", "en"))
        tr = self.make(first, second)
        self.assertEqual(tr.translate("hi").engine, "e1")
        self.assertEqual(tr.translate("hello").engine, "e1")
        self.assertEqual(len(first.calls), 1)  # not asked again while exhausted
        self.clock.now += 601
        tr.translate("hey")
        self.assertEqual(len(first.calls), 2)  # asked again once the limit resets

    def fetch_429(self, headers_text):
        import email.message
        import urllib.error
        import urllib.request
        headers = email.message.Message()
        for name, value in headers_text.items():
            headers[name] = value
        error = urllib.error.HTTPError("https://api.example", 429, "Too Many Requests", headers, None)
        original = urllib.request.urlopen
        urllib.request.urlopen = lambda *a, **k: (_ for _ in ()).throw(error)
        try:
            with self.assertRaises(translate.EngineError) as ctx:
                translate.default_fetch(urllib.request.Request("https://api.example"), 5)
        finally:
            urllib.request.urlopen = original
        return ctx.exception

    def test_429_without_retry_after_rests_a_minute(self):
        self.assertEqual(self.fetch_429({}).retry_after, translate.DEFAULT_COOLDOWN)
        self.assertEqual(translate.DEFAULT_COOLDOWN, 60.0)

    def test_other_errors_do_not_skip_the_model(self):
        first, second = StubEngine(error="tiempo agotado"), StubEngine(translate.Result("hola", "en"))
        tr = self.make(first, second)
        tr.translate("hi")
        tr.translate("hello")
        self.assertEqual(len(first.calls), 2)

    def test_usage_by_model_reports_each_one_and_pauses_the_limited(self):
        first, second, third = self.exhausted(retry_after=600), StubEngine(translate.Result("hola", "en")), StubEngine()
        first.remaining, second.remaining = 5, 100
        tr = self.make(first, second, third)
        self.assertEqual(tr.usage_by_model(), [("e0", 5, False), ("e1", 100, False), ("e2", None, False)])
        tr.translate("hi")
        self.assertEqual(tr.usage_by_model(), [("e0", 5, True), ("e1", 100, False), ("e2", None, False)])
        self.clock.now += 601
        self.assertEqual(tr.usage_by_model()[0], ("e0", 5, False))  # the pause ends with the limit

    def test_all_models_exhausted_says_so(self):
        tr = self.make(self.exhausted(), self.exhausted())
        with self.assertRaises(translate.TranslationFailed):
            tr.translate("hi")
        with self.assertRaises(translate.TranslationFailed) as ctx:
            tr.translate("hello")
        self.assertIn("límite", str(ctx.exception))

    def test_build_translator_uses_the_main_model_then_the_reserves(self):
        cfg = config.Config(api=config.ApiSettings(key=SECRET))
        engines = [engine for _, engine in translate.build_translator(cfg).engines]
        self.assertEqual([e.model for e in engines],
                         ["openai/gpt-oss-20b", "openai/gpt-oss-120b", "qwen/qwen3.8-27b"])
        self.assertEqual([e.reasoning_effort for e in engines], ["low", "low", "none"])

    def test_reserve_equal_to_main_model_is_not_repeated(self):
        cfg = config.Config(api=config.ApiSettings(model="qwen/qwen3.8-27b", key=SECRET))
        models = [engine.model for _, engine in translate.build_translator(cfg).engines]
        self.assertEqual(models, ["qwen/qwen3.8-27b", "openai/gpt-oss-120b"])

    def test_http_429_carries_retry_after(self):
        error = self.fetch_429({"retry-after": "42"})
        self.assertEqual(str(error), "HTTP 429")
        self.assertEqual(error.retry_after, 42.0)
