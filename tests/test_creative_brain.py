import json
import unittest
from unittest.mock import patch

import brain
import creative_brain
import creative_cognition
import lilbear_brain


class CreativeBrainTests(unittest.TestCase):
    def test_brain_is_a_separate_persistent_selection(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder) / "second_brain.json"
            with patch.object(lilbear_brain, "state_path", return_value=str(state)):
                self.assertEqual(lilbear_brain.active_brain(), "jarvis")
                lilbear_brain.set_active_brain("creative")
                self.assertEqual(lilbear_brain.active_brain(), "creative")
                lilbear_brain.set_active_brain("lilbear")
                self.assertEqual(lilbear_brain.active_brain(), "lilbear")

    def test_status_uses_shared_engine_without_separate_model(self):
        status = creative_brain.status()
        self.assertTrue(status["ready"])
        self.assertFalse(status["separate_model_required"])
        self.assertFalse(status["separate_model_download_required"])
        self.assertFalse(status["separate_credentials_required"])
        self.assertFalse(status["separate_server_required"])
        self.assertTrue(status["offline_fallback"])

    def test_intent_and_constraints(self):
        result = creative_cognition.think(
            "Build this offline with no API key and preserve existing features")
        self.assertEqual(result["intent"], "build")
        self.assertIn("must work offline", result["constraints"])
        self.assertIn("must not require API credentials", result["constraints"])
        self.assertIn("preserve existing behavior and files", result["constraints"])

    def test_chat_uses_shared_jarvis_engine(self):
        expected = json.dumps({"say": "engine response"})
        with patch.object(brain, "chat", return_value=expected) as shared_chat:
            self.assertEqual(
                creative_brain.chat([{"role": "user", "content": "Build a project"}]),
                expected)
        self.assertIn("Creative Brain", shared_chat.call_args.args[0][0]["content"])
        self.assertIn("REPOSITORY AGENT WORKFLOW",
                      shared_chat.call_args.args[0][0]["content"])

    def test_offline_fallback_returns_json_and_cognition(self):
        with patch.object(brain, "chat", side_effect=brain.BrainOffline("offline")):
            raw = creative_brain.chat([
                {"role": "user", "content": "Plan a new app"}])
        data = json.loads(raw)
        self.assertIn("say", data)
        self.assertEqual(data["cognition"]["intent"], "plan")

    def test_personality_is_distinct_and_stable(self):
        profile = creative_cognition.personality_profile()
        self.assertEqual(profile["name"], "Creative Brain")
        self.assertIn("honesty", profile["values"])
        self.assertIn("curiosity", profile["values"])
        self.assertIn("never invent completed actions", profile["boundaries"])

    def test_no_separate_model_download_or_runtime_dependency(self):
        self.assertFalse(hasattr(creative_brain, "MODEL_PATH"))
        self.assertFalse(hasattr(creative_brain, "_load"))


if __name__ == "__main__":
    unittest.main()
