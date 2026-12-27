import unittest
from unittest.mock import patch
import dictation
import computer_use
import tools


class DictationTests(unittest.TestCase):
    def test_spoken_punctuation(self):
        self.assertEqual(dictation.format_spoken_text("Hello comma world period"), "Hello, world. ")
        self.assertEqual(dictation.format_spoken_text("new paragraph"), "\n\n")
        self.assertEqual(dictation.format_spoken_text("question mark"), "?")

    def test_local_refinement_preserves_meaning(self):
        with patch("brain._chat_ollama", return_value='{"text": "Please save this file."}'):
            self.assertEqual(dictation.refine_transcript("please save this file"), "Please save this file.")

    def test_refinement_falls_back_to_original_when_local_model_is_offline(self):
        with patch("brain._chat_ollama", side_effect=RuntimeError("offline")):
            self.assertEqual(dictation.refine_transcript("my original words"), "my original words")

    def test_plain_text(self):
        self.assertEqual(dictation.format_spoken_text("Hello there"), "Hello there ")

    def test_empty_text(self):
        self.assertEqual(dictation.format_spoken_text("  "), "")

    def test_cloud_fallback_requires_opt_in(self):
        class Audio:
            def get_raw_data(self, **kwargs):
                return b""
            def get_wav_data(self, **kwargs):
                return b""
        with patch.object(dictation, "VOSK_MODEL", ""), \
             patch.dict("sys.modules", {"voice": None}), \
             patch.dict("os.environ", {}, clear=True):
            self.assertEqual(dictation.transcribe_audio(Audio()), "")


class ComputerUseIntegrationTests(unittest.TestCase):
    def test_tools_are_registered_in_shared_jarvis_registry(self):
        expected = {
            "inspect_screen", "start_desktop_task", "desktop_task_status",
            "stop_desktop_task", "start_dictation", "stop_dictation",
            "dictation_status", "computer_use_capabilities", "desktop_agent_ecosystem",
        }
        self.assertTrue(expected.issubset(set(tools.TOOLS)))

    def test_screen_inspection_returns_point_description(self):
        fake_image = object()
        with patch.object(computer_use.jarvis_vision, "capture_screen", return_value=(fake_image, 1.0)), \
             patch.object(computer_use.jarvis_vision, "ask_screen", return_value="The save button is top right. [POINT:20,30:save button]"), \
             patch.object(computer_use.jarvis_vision, "show_pointer") as pointer:
            result = computer_use.inspect_screen("Where is save?")
        self.assertIn("save button", result)
        pointer.assert_called_once_with(20, 30, "save button")

    def test_desktop_task_rejects_unknown_mode(self):
        self.assertIn("Choose guide", computer_use.start_desktop_task("open settings", "unsafe"))

    def test_desktop_task_requires_a_task(self):
        self.assertIn("Tell me", computer_use.start_desktop_task("", "guide"))

    def test_catalog_explains_sources_and_license_cautions(self):
        result = computer_use.desktop_agent_ecosystem()
        self.assertIn("OpenWhispr", result)
        self.assertIn("Open Skydive", result)
        self.assertIn("no detected license", result)

    def test_capabilities_disclose_current_gaps(self):
        result = computer_use.computer_use_capabilities()
        self.assertIn("primary display", result)
        self.assertIn("offline", result)


if __name__ == "__main__":
    unittest.main()
