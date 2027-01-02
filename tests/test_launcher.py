"""Launcher: no run path may prompt for a model download.

Jarvis ships with his brain inside (config.BUNDLED_MODEL_PATH), so the
launcher's old first-run ensure_model() download prompt is gone for
good. These tests assert the prompt no longer exists, and drive both
run paths that used to call it (console mode and the terminal
fallback) with input() rigged to explode — the assistant must still
start without ever asking.
"""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import launcher  # noqa: E402


class NoModelPromptTests(unittest.TestCase):
    def test_launcher_has_no_model_prompt(self):
        self.assertFalse(hasattr(launcher, "ensure_model"))
        source = Path(launcher.__file__).read_text(encoding="utf-8")
        self.assertNotIn("get_model", source)
        self.assertNotIn("Download now?", source)

    def test_console_run_never_prompts(self):
        with mock.patch.object(sys, "argv", ["launcher.py", "--console"]), \
                mock.patch.object(launcher, "start_web_app"), \
                mock.patch.object(launcher, "_start_speech_server"), \
                mock.patch.object(launcher, "_stop_speech_server"), \
                mock.patch.object(launcher.jarvis_voice, "main") as voice_main, \
                mock.patch("builtins.input",
                           side_effect=AssertionError("prompted for input")):
            launcher.run()
        voice_main.assert_called_once()

    def test_terminal_fallback_run_never_prompts(self):
        app_window = mock.MagicMock()
        app_window.show_url.side_effect = RuntimeError("no window")
        gui = mock.MagicMock()
        gui.enable_crisp_dpi = lambda: None
        gui.run.side_effect = RuntimeError("no panel")
        with mock.patch.dict(sys.modules,
                             {"app_window": app_window, "gui": gui}), \
                mock.patch.object(sys, "argv", ["launcher.py"]), \
                mock.patch.dict(os.environ, {"JARVIS_CONSOLE": "0"}), \
                mock.patch.object(launcher, "start_web_app"), \
                mock.patch.object(launcher, "_start_speech_server"), \
                mock.patch.object(launcher, "_stop_speech_server"), \
                mock.patch.object(launcher, "_app_url",
                                  return_value="http://127.0.0.1/"), \
                mock.patch.object(launcher.jarvis_voice, "main") as voice_main, \
                mock.patch("builtins.input",
                           side_effect=AssertionError("prompted for input")):
            launcher.run()
        voice_main.assert_called_once()


if __name__ == "__main__":
    unittest.main()
