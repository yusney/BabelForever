"""BabelForever.exe entry point (Windows S4, verifier F5): output goes to a log, errors to a dialog."""
import importlib.util
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app"))
spec = importlib.util.spec_from_file_location("ventana", ROOT / "packaging" / "windows" / "ventana.py")
ventana = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ventana)


class VentanaTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.log = pathlib.Path(self.tmp.name) / "babelforever.log"
        self.shown = []
        self.saved = sys.stdout, sys.stderr

    def tearDown(self):
        sys.stdout, sys.stderr = self.saved
        self.tmp.cleanup()

    def run_with(self, main):
        return ventana.run(main=main, show_error=self.shown.append, log_path=self.log, argv=[])

    def test_clean_exit_shows_nothing(self):
        self.assertEqual(self.run_with(lambda argv: 0), 0)
        self.assertEqual(self.shown, [])

    def test_error_exit_shows_the_printed_message(self):
        def main(argv):
            print("No puedo leer config.toml")
            return 2
        self.assertEqual(self.run_with(main), 2)
        self.assertIn("No puedo leer config.toml", self.shown[0])

    def test_crash_keeps_the_traceback_in_the_log(self):
        def main(argv):
            raise RuntimeError("boom")
        self.assertEqual(self.run_with(main), 1)
        self.assertIn("boom", self.shown[0])
        self.assertIn("Traceback", self.log.read_text(encoding="utf-8"))

    def test_window_is_the_default_command(self):
        seen = []
        self.run_with(lambda argv: seen.append(argv) or 0)
        self.assertEqual(seen, [["ventana"]])


if __name__ == "__main__":
    unittest.main()
