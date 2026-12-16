"""Config tests (S2, S3): defaults, file loading, env override, key never exposed, template permissions."""
import os
import pathlib
import stat
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app"))

from babelforever import config  # noqa: E402

SECRET = "gsk_test_SECRET_value_123"


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, text):
        path = self.dir / "config.toml"
        path.write_text(text, encoding="utf-8")
        return path

    def test_missing_file_gives_defaults(self):
        cfg = config.load(self.dir / "nope.toml", env={})
        self.assertEqual((cfg.my_lang, cfg.their_lang), ("es", "en"))
        self.assertEqual(cfg.api.key, "")
        self.assertEqual(cfg.requests_per_minute, 30)

    def test_file_values_are_loaded(self):
        path = self.write(f'timeout = 3\n[api]\nmodel = "m1"\nkey = "{SECRET}"\n')
        cfg = config.load(path, env={})
        self.assertEqual(cfg.timeout, 3.0)
        self.assertEqual(cfg.api.model, "m1")
        self.assertEqual(cfg.api.key, SECRET)

    def test_reserve_models_default_and_override(self):
        self.assertEqual(config.load(self.dir / "nope.toml", env={}).api.fallback_models,
                         ("openai/gpt-oss-120b", "qwen/qwen3.8-27b"))
        path = self.write('[api]\nfallback_models = []\n')
        self.assertEqual(config.load(path, env={}).api.fallback_models, ())
        path = self.write('[api]\nfallback_models = "openai/gpt-oss-120b"\n')
        with self.assertRaises(config.ConfigError):
            config.load(path, env={})

    def test_template_lists_the_reserve_models(self):
        self.assertIn("fallback_models", config.TEMPLATE)

    def test_file_saved_with_bom_by_notepad_loads(self):
        # Verifier F8: Windows Notepad may save "UTF-8" with a BOM.
        path = self.write(f'\ufeff[api]\nkey = "{SECRET}"\n')
        self.assertEqual(config.load(path, env={}).api.key, SECRET)

    def test_env_key_overrides_file(self):
        path = self.write('[api]\nkey = "from-file"\n')
        cfg = config.load(path, env={"BABELFOREVER_API_KEY": SECRET})
        self.assertEqual(cfg.api.key, SECRET)

    def test_key_never_in_repr(self):
        cfg = config.load(self.write(f'[api]\nkey = "{SECRET}"\n'), env={})
        self.assertNotIn(SECRET, repr(cfg))
        self.assertNotIn(SECRET, str(cfg))

    def test_invalid_toml_error_does_not_leak_content(self):
        path = self.write(f'[api]\nkey = "{SECRET}\n')  # unterminated string
        with self.assertRaises(config.ConfigError) as ctx:
            config.load(path, env={})
        self.assertNotIn(SECRET, str(ctx.exception))

    def test_old_file_with_engines_line_still_loads(self):
        cfg = config.load(self.write(f'engines = ["api", "google", "mymemory"]\n[api]\nkey = "{SECRET}"\n'), env={})
        self.assertEqual(cfg.api.key, SECRET)

    @unittest.skipIf(os.name != "posix", "POSIX permissions and symlinks")
    def test_template_created_with_private_permissions_and_not_overwritten(self):
        path = self.dir / "sub" / "config.toml"
        self.assertTrue(config.write_template(path))
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        path.write_text("# mine\n", encoding="utf-8")
        self.assertFalse(config.write_template(path))
        self.assertEqual(path.read_text(encoding="utf-8"), "# mine\n")
        self.assertEqual(config.load(path, env={}).api.key, "")  # template loads as valid TOML


if __name__ == "__main__":
    unittest.main()


class ConfigHardeningTest(unittest.TestCase):
    """Regression tests from the independent key-handling verification (findings 3, 4, 5)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_bad_values_raise_config_error_without_content(self):
        for text in ['timeout = "abc"\n', 'api = "str"\n', f'[api]\nkey = ["{SECRET}"]\n']:
            with self.subTest(text):
                path = self.dir / "config.toml"
                path.write_text(text, encoding="utf-8")
                with self.assertRaises(config.ConfigError) as ctx:
                    config.load(path, env={})
                self.assertNotIn(SECRET, str(ctx.exception))

    @unittest.skipIf(os.name != "posix", "POSIX permissions and symlinks")
    def test_template_is_private_even_with_open_umask(self):
        old = os.umask(0)
        try:
            path = self.dir / "new" / "config.toml"
            config.write_template(path)
        finally:
            os.umask(old)
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(path.parent).st_mode), 0o700)

    @unittest.skipIf(os.name != "posix", "POSIX permissions and symlinks")
    def test_dangling_symlink_is_not_followed(self):
        target = self.dir / "victim.txt"
        path = self.dir / "config.toml"
        path.symlink_to(target)
        self.assertFalse(config.write_template(path))
        self.assertFalse(target.exists())
