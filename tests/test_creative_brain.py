import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import creative_brain
import lilbear_brain


class CreativeBrainTests(unittest.TestCase):
    def test_brain_is_a_separate_persistent_selection(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder) / "second_brain.json"
            with patch.object(lilbear_brain, "state_path", return_value=str(state)):
                self.assertEqual(lilbear_brain.active_brain(), "jarvis")
                lilbear_brain.set_active_brain("creative")
                self.assertEqual(lilbear_brain.active_brain(), "creative")
                lilbear_brain.set_active_brain("lilbear")
                self.assertEqual(lilbear_brain.active_brain(), "lilbear")

    def test_model_path_is_separate_from_jarvis_profile(self):
        self.assertEqual(creative_brain.MODEL_PATH.name, "jarvis-creative-4b-q4_k_m.gguf")
        self.assertEqual(creative_brain.status()["credentials_required"], False)
        self.assertEqual(creative_brain.status()["external_server_required"], False)

    def test_missing_model_reports_install_requirement(self):
        with patch.object(creative_brain, "MODEL_PATH", Path("/missing/creative.gguf")):
            with self.assertRaisesRegex(RuntimeError, "not installed"):
                creative_brain._load()


if __name__ == "__main__":
    unittest.main()
