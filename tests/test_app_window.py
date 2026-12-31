import unittest
from pathlib import Path
from unittest.mock import patch
import app_window

ROOT = Path(__file__).resolve().parents[1]


class AppWindowTests(unittest.TestCase):
    def test_gui_launcher_and_hologram_use_app_window(self):
        gui = (ROOT / "gui.py").read_text(encoding="utf-8")
        launcher = (ROOT / "launcher.py").read_text(encoding="utf-8")
        hologram = (ROOT / "hologram.py").read_text(encoding="utf-8")
        self.assertIn("spawn_full_app", gui)
        self.assertIn("--full-app-window", launcher)
        self.assertIn("app_window.show_url", hologram)
        self.assertNotIn("webbrowser", hologram)

    def test_local_uri_allowlist(self):
        self.assertTrue(app_window._is_local_uri("http://127.0.0.1:8765/?token=x"))
        self.assertTrue(app_window._is_local_uri("https://localhost/"))
        self.assertTrue(app_window._is_local_uri("file:///C:/jarvis/web/hologram.html"))
        self.assertFalse(app_window._is_local_uri("https://github.com/login/device"))
        self.assertFalse(app_window._is_local_uri("http://192.168.1.20:8765/"))
        self.assertFalse(app_window._is_local_uri("https://localhost.evil.example/"))
        self.assertFalse(app_window._is_local_uri("http://127.0.0.1.evil.example/"))
        self.assertFalse(app_window._is_local_uri(""))

    def test_spawn_uses_child_process_and_url(self):
        calls = []
        def fake_popen(command):
            calls.append(command)
            return object()
        with patch.object(app_window.subprocess, "Popen", side_effect=fake_popen):
            proc = app_window.spawn_full_app("http://127.0.0.1:8765/")
        self.assertIsNotNone(proc)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], app_window.sys.executable)
        self.assertTrue(calls[0][1].endswith("app_window.py"))
        self.assertEqual(calls[0][2], "http://127.0.0.1:8765/")


if __name__ == "__main__":
    unittest.main()
