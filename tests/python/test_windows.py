"""Windows platform tests (Windows S1, S2). The logic runs everywhere with a fake Win32 API;
the ctypes layer is checked on Windows only (CI windows-latest)."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app"))

from babelforever import platform  # noqa: E402
from babelforever.platform import windows  # noqa: E402


class FakeApi:
    def __init__(self, title="World of Warcraft", clipboard="user text", fail_clipboard=False):
        self.title, self.clipboard, self.fail_clipboard = title, clipboard, fail_clipboard
        self.keys = []

    def foreground_title(self):
        return self.title

    def get_clipboard_text(self):
        if self.fail_clipboard:
            raise OSError("clipboard busy")
        return self.clipboard

    def set_clipboard_text(self, text):
        if self.fail_clipboard:
            raise OSError("clipboard busy")
        self.clipboard = text

    def send_ctrl_v(self):
        self.keys.append("ctrl+v")


class EntryPointTest(unittest.TestCase):
    def test_main_enables_dpi_awareness_on_windows_only(self):
        from babelforever import __main__ as entry
        calls = []
        entry.prepare_system("win32", enable_dpi=lambda: calls.append("dpi"))
        entry.prepare_system("linux", enable_dpi=lambda: calls.append("dpi"))
        self.assertEqual(calls, ["dpi"])


    def test_piped_output_becomes_utf8(self):
        import io
        from babelforever import __main__ as entry
        raw = io.BytesIO()
        piped = io.TextIOWrapper(raw, encoding="cp1252")
        entry.use_utf8_output([piped, None])
        print("✓ Addon", file=piped)
        piped.flush()
        self.assertEqual(raw.getvalue().decode("utf-8").strip(), "✓ Addon")


class WindowsPlatformTest(unittest.TestCase):
    def test_game_active_only_when_foreground_window_is_the_game(self):
        self.assertTrue(windows.Windows(FakeApi()).is_game_active())
        self.assertFalse(windows.Windows(FakeApi(title="Notepad")).is_game_active())
        self.assertFalse(windows.Windows(FakeApi(title="World of Warcraft - Notes")).is_game_active())
        self.assertFalse(windows.Windows(FakeApi(title="")).is_game_active())

    def test_clipboard_round_trip(self):
        plat = windows.Windows(FakeApi())
        self.assertEqual(plat.clipboard_get(), "user text")
        plat.clipboard_set("BF1|DONE|3")
        self.assertEqual(plat.clipboard_get(), "BF1|DONE|3")

    def test_clipboard_failure_reads_as_nothing_and_set_does_not_crash(self):
        plat = windows.Windows(FakeApi(fail_clipboard=True))
        self.assertIsNone(plat.clipboard_get())
        plat.clipboard_set("x")  # must not raise: the injector restores the clipboard afterwards

    def test_paste_sends_ctrl_v_only_when_game_active(self):
        api = FakeApi()
        self.assertTrue(windows.Windows(api).paste_if_game_active())
        self.assertEqual(api.keys, ["ctrl+v"])
        api = FakeApi(title="Discord")
        self.assertFalse(windows.Windows(api).paste_if_game_active())
        self.assertEqual(api.keys, [])

    def test_no_enter_key(self):
        self.assertFalse(hasattr(windows.Windows, "paste_and_enter"))
        self.assertFalse(hasattr(windows.Win32Api, "send_enter"))

    def test_get_platform_picks_windows_on_win32(self):
        plat = platform.get_platform("win32", api_factory=FakeApi)
        self.assertIsInstance(plat, windows.Windows)

    def test_get_platform_unknown_system(self):
        with self.assertRaises(platform.PlatformUnavailable):
            platform.get_platform("darwin")


@unittest.skipUnless(sys.platform == "win32", "Win32 API only on Windows")
class Win32ApiTest(unittest.TestCase):
    def test_input_struct_matches_the_system_size(self):
        import ctypes
        expected = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
        self.assertEqual(ctypes.sizeof(windows.INPUT), expected)

    def test_ctrl_v_is_four_key_events(self):
        sent = []
        api = windows.Win32Api()
        api._send_input = lambda events: sent.extend(events)  # never press real keys in tests
        api.send_ctrl_v()
        self.assertEqual([(e.vk, e.up) for e in sent],
                         [(windows.VK_CONTROL, False), (windows.VK_V, False),
                          (windows.VK_V, True), (windows.VK_CONTROL, True)])

    def test_dpi_awareness_is_enabled(self):
        self.assertTrue(windows.enable_dpi_awareness())
        self.assertTrue(windows.is_dpi_aware())

    def test_foreground_title_is_a_string(self):
        self.assertIsInstance(windows.Win32Api().foreground_title(), str)


if __name__ == "__main__":
    unittest.main()
