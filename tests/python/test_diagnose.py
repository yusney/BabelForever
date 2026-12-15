"""Diagnostics tests (phase 5 S3): every check explains itself in Spanish and never shows the key."""
import os
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app"))

from babelforever import config, diagnose, translate  # noqa: E402

KEY = "gsk_secret_value_123"


def write_config(folder, mode=0o600, key=KEY):
    path = pathlib.Path(folder) / "config.toml"
    path.write_text(config.TEMPLATE.replace('key = ""', f'key = "{key}"'), encoding="utf-8")
    os.chmod(path, mode)
    return path


class ConfigCheckTest(unittest.TestCase):
    def test_private_file_with_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            check = diagnose.check_config(write_config(tmp), env={})
        self.assertTrue(check.ok)
        self.assertNotIn(KEY, check.detail)

    def test_missing_file_explains_how_to_create_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            check = diagnose.check_config(pathlib.Path(tmp) / "config.toml", env={})
        self.assertFalse(check.ok)
        self.assertIn("crear-config", check.detail)

    @unittest.skipIf(os.name != "posix", "POSIX permissions")
    def test_readable_by_others_fails_with_chmod_hint(self):
        with tempfile.TemporaryDirectory() as tmp:
            check = diagnose.check_config(write_config(tmp, mode=0o644), env={})
        self.assertFalse(check.ok)
        self.assertIn("chmod 600", check.detail)
        self.assertNotIn(KEY, check.detail)

    def test_without_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            check = diagnose.check_config(write_config(tmp, key=""), env={})
        self.assertFalse(check.ok)
        self.assertIn("clave", check.detail)


class ApiCheckTest(unittest.TestCase):
    def cfg(self, key=KEY, model="openai/gpt-oss-20b"):
        return config.Config(api=config.ApiSettings(model=model, key=key))

    def test_model_available(self):
        engine = type("E", (), {"list_models": lambda self: ["openai/gpt-oss-20b", "x"]})()
        check = diagnose.check_api(self.cfg(), lambda cfg: engine)
        self.assertTrue(check.ok)
        self.assertNotIn(KEY, check.detail)

    def test_model_missing(self):
        engine = type("E", (), {"list_models": lambda self: ["x"]})()
        check = diagnose.check_api(self.cfg(), lambda cfg: engine)
        self.assertFalse(check.ok)
        self.assertIn("openai/gpt-oss-20b", check.detail)

    def test_api_error_is_explained_without_key(self):
        def fail(self):
            raise translate.EngineError("HTTP 401")
        engine = type("E", (), {"list_models": fail})()
        check = diagnose.check_api(self.cfg(), lambda cfg: engine)
        self.assertFalse(check.ok)
        self.assertIn("HTTP 401", check.detail)
        self.assertNotIn(KEY, check.detail)


class ToolsAndSessionTest(unittest.TestCase):
    def test_missing_tools_give_apt_line(self):
        check = diagnose.check_tools(which=lambda name: None if name == "xclip" else "/usr/bin/" + name)
        self.assertFalse(check.ok)
        self.assertIn("sudo apt install xclip", check.detail)

    def test_wayland_fails(self):
        self.assertFalse(diagnose.check_session({"XDG_SESSION_TYPE": "wayland"}).ok)
        self.assertTrue(diagnose.check_session({"XDG_SESSION_TYPE": "x11"}).ok)

    def test_old_python_fails(self):
        self.assertFalse(diagnose.check_python((3, 10, 2)).ok)
        self.assertTrue(diagnose.check_python((3, 12, 1)).ok)


class AddonCheckTest(unittest.TestCase):
    def test_reads_installed_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            game = pathlib.Path(tmp) / "_forever_"
            addon = game / "Interface" / "AddOns" / "BabelForever"
            addon.mkdir(parents=True)
            (addon / "BabelForever.toc").write_text("## Interface: 16001\n## Version: 0.2.0\n", encoding="utf-8")
            record = pathlib.Path(tmp) / "juego"
            record.write_text(str(game) + "\n", encoding="utf-8")
            check = diagnose.check_addon(record)
        self.assertTrue(check.ok)
        self.assertIn("0.2.0", check.detail)

    def test_unknown_game_folder_points_to_installer(self):
        with tempfile.TemporaryDirectory() as tmp:
            check = diagnose.check_addon(pathlib.Path(tmp) / "juego")
        self.assertFalse(check.ok)
        self.assertIn("instalar.sh", check.detail)


class ReportTest(unittest.TestCase):
    def test_exit_code_follows_required_checks(self):
        ok = diagnose.Check("A", True, "bien")
        optional = diagnose.Check("Juego abierto", False, "abre el juego", required=False)
        broken = diagnose.Check("B", False, "mal")
        lines, code = diagnose.report([ok, optional])
        self.assertEqual(code, 0)
        self.assertIn("abre el juego", "\n".join(lines))
        self.assertEqual(diagnose.report([ok, broken])[1], 1)


class CommandTest(unittest.TestCase):
    def test_flag_alias_is_accepted(self):
        from babelforever import __main__ as cli
        self.assertEqual(cli.normalize_args(["--diagnostico"]), ["diagnostico"])
        self.assertEqual(cli.normalize_args(["escuchar"]), ["escuchar"])


if __name__ == "__main__":
    unittest.main()
