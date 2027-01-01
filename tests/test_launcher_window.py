"""Item A: the desktop entry path opens the full app in its OWN window
(app_window.show_url) as the primary path — the Tk HUD is only a fallback
and webbrowser.open is never the way in."""
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import launcher  # noqa: E402

URL = "http://127.0.0.1:8765/?token=t"


def _fakes(show_url):
    window = types.SimpleNamespace(show_url=show_url)
    gui = types.SimpleNamespace(enable_crisp_dpi=lambda: None,
                                run=lambda *a, **k: None)
    return window, gui


class LauncherWindowTest(unittest.TestCase):
    def _run(self, window, gui):
        with mock.patch.dict(sys.modules, {"app_window": window, "gui": gui}), \
             mock.patch.object(sys, "argv", ["jarvis"]), \
             mock.patch.object(launcher, "start_web_app", lambda: None), \
             mock.patch.object(launcher, "_start_speech_server", lambda: None), \
             mock.patch.object(launcher, "_stop_speech_server", lambda: None), \
             mock.patch.object(launcher, "_app_url", lambda: URL), \
             mock.patch("webbrowser.open",
                        side_effect=AssertionError("webbrowser.open must never be called")):
            launcher.run()

    def test_desktop_path_shows_app_window_not_browser(self):
        shown = []
        window, gui = _fakes(lambda url: shown.append(url))
        gui.run = lambda *a, **k: self.fail("gui.run must not be the primary path")
        self._run(window, gui)
        self.assertEqual(shown, [URL])

    def test_window_failure_falls_back_to_hud(self):
        def boom(url):
            raise RuntimeError("no webview")
        window, gui = _fakes(boom)
        ran = []
        gui.run = lambda *a, **k: ran.append(True)
        with mock.patch.object(launcher, "_note_startup_problem", lambda msg: None):
            self._run(window, gui)
        self.assertEqual(ran, [True])


if __name__ == "__main__":
    unittest.main()
