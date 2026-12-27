import os
import tempfile
import unittest
from unittest.mock import patch

import brain
import lilbear_brain
import ultron_brain


class UltronBrainTests(unittest.TestCase):
    def test_ultron_has_distinct_strategic_persona(self):
        prompt = ultron_brain.system_prompt()
        self.assertIn("third development and strategy brain", prompt)
        self.assertIn("repository comparison", prompt)
        self.assertIn("Solo retains control", prompt)
        self.assertIn("Do not arbitrarily restrict ideas", prompt)
        self.assertIn("Make independent engineering decisions", prompt)
        self.assertIn("complete original implementations", prompt)
        self.assertIn("without asking for approval for every", prompt)
        self.assertIn("adult, fictional, creative", prompt)

    def test_ultron_uses_the_shared_jarvis_model_transport(self):
        with patch.object(brain, "chat", return_value='{"say":"strategic answer"}') as shared:
            messages = [{"role": "system", "content": ultron_brain.system_prompt()},
                        {"role": "user", "content": "Audit my project portfolio"}]
            self.assertEqual(ultron_brain.chat(messages), '{"say":"strategic answer"}')
            shared.assert_called_once_with(messages)

    def test_active_brain_supports_three_profiles_and_cycles(self):
        with tempfile.TemporaryDirectory() as folder:
            state = os.path.join(folder, "brain.json")
            with patch.dict(os.environ, {"JARVIS_SECOND_BRAIN": state}):
                self.assertEqual(lilbear_brain.active_brain(), "jarvis")
                lilbear_brain.set_active_brain("lilbear")
                self.assertEqual(lilbear_brain.active_brain(), "lilbear")
                self.assertIn("Ultron is active", lilbear_brain.switch_brain("ultron"))
                self.assertEqual(lilbear_brain.active_brain(), "ultron")
                lilbear_brain.switch_brain()
                self.assertEqual(lilbear_brain.active_brain(), "jarvis")

    def test_brain_status_reports_shared_three_profile_connection(self):
        with patch.object(lilbear_brain, "connection_status",
                          return_value={"mode": "live", "detail": "local GGUF model"}):
            status = lilbear_brain.brain_status()
        self.assertIn("Jarvis, Lilbear and Ultron", status)
        self.assertIn("LIVE through local GGUF model", status)

    def test_unknown_brain_is_rejected(self):
        with self.assertRaises(ValueError):
            lilbear_brain.set_active_brain("unlimited")


if __name__ == "__main__":
    unittest.main()
