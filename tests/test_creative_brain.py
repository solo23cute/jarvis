import json
import unittest
from unittest.mock import patch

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

    def test_model_free_status(self):
        status = creative_brain.status()
        self.assertTrue(status["ready"])
        self.assertFalse(status["model_required"])
        self.assertFalse(status["credentials_required"])
        self.assertFalse(status["external_server_required"])
        self.assertTrue(status["offline"])

    def test_intent_and_constraints(self):
        result = creative_cognition.think("Build this offline with no API key and preserve existing features")
        self.assertEqual(result["intent"], "build")
        self.assertIn("must work offline", result["constraints"])
        self.assertIn("must not require API credentials", result["constraints"])
        self.assertIn("preserve existing behavior and files", result["constraints"])

    def test_reply_protocol_is_json(self):
        raw = creative_brain.chat([{"role": "user", "content": "Plan a new app"}])
        data = json.loads(raw)
        self.assertIn("say", data)
        self.assertEqual(data["cognition"]["intent"], "plan")

    def test_personality_is_distinct_and_stable(self):\n        profile = creative_cognition.personality_profile()\n        self.assertEqual(profile["name"], "Creative Brain")\n        self.assertIn("honesty", profile["values"])\n        self.assertIn("curiosity", profile["values"])\n        self.assertIn("never invent completed actions", profile["boundaries"])\n\n    def test_no_model_download_or_runtime_dependency(self):
        self.assertFalse(hasattr(creative_brain, "MODEL_PATH"))
        self.assertFalse(hasattr(creative_brain, "_load"))


if __name__ == "__main__":
    unittest.main()
