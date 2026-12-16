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

    def test_game_record_with_bom_is_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            game = pathlib.Path(tmp) / "_forever_"
            addon = game / "Interface" / "AddOns" / "BabelForever"
            addon.mkdir(parents=True)
            (addon / "BabelForever.toc").write_text("## Version: 0.2.0\n", encoding="utf-8")
            record = pathlib.Path(tmp) / "juego"
            record.write_text("\ufeff" + str(game) + "\r\n", encoding="utf-8")
            self.assertTrue(diagnose.check_addon(record).ok)

    def test_unknown_game_folder_points_to_installer(self):
        with tempfile.TemporaryDirectory() as tmp:
            check = diagnose.check_addon(pathlib.Path(tmp) / "juego", system="linux")
        self.assertFalse(check.ok)
        self.assertIn("instalar.sh", check.detail)


class WindowsChecksTest(unittest.TestCase):
    """Windows S3: no X11 tools, Windows hints instead of apt."""

    def test_system_checks_on_windows(self):
        checks = diagnose.system_checks("win32", env={}, which=lambda name: None)
        text = "\n".join(f"{c.name}: {c.detail}" for c in checks)
        self.assertTrue(all(c.ok for c in checks), text)
        self.assertIn("Windows", text)
        self.assertNotIn("xdotool", text)
        self.assertNotIn("apt", text)

    def test_system_checks_on_linux_keep_x11_tools(self):
        checks = diagnose.system_checks("linux", env={"XDG_SESSION_TYPE": "x11"},
                                        which=lambda name: "/usr/bin/" + name)
        self.assertEqual([c.name for c in checks], ["Sesión gráfica", "Teclas y portapapeles"])

    def test_missing_module_hint_on_windows_uses_pip(self):
        check = diagnose.check_module("no_such_module_bf", "Pillow", "python3-pil", system="win32")
        self.assertFalse(check.ok)
        self.assertIn("pip install pillow", check.detail)
        self.assertNotIn("apt", check.detail)

    def test_missing_module_hint_on_linux_keeps_apt(self):
        check = diagnose.check_module("no_such_module_bf", "Pillow", "python3-pil", system="linux")
        self.assertIn("sudo apt install python3-pil", check.detail)

    def test_unknown_game_folder_on_windows_points_to_powershell_installer(self):
        with tempfile.TemporaryDirectory() as tmp:
            check = diagnose.check_addon(pathlib.Path(tmp) / "juego", system="win32")
        self.assertIn("instalar.ps1", check.detail)
        self.assertNotIn("instalar.sh", check.detail)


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
