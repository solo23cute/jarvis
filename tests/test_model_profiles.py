import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import model_profiles


class LocalModelProfileTests(unittest.TestCase):
    def test_inventory_reports_ollama_offline_without_crashing(self):
        with patch.object(model_profiles, "_ollama_tags", return_value=(None, "offline")):
            result = model_profiles.list_local_models()
        self.assertIn("not reachable", result)
        self.assertIn("no model downloads", result)

    def test_ollama_switch_requires_exact_installed_model(self):
        with patch.object(model_profiles, "_ollama_tags", return_value=([{"name": "qwen2.5:7b"}], None)):
            with patch("brain.set_model_profile") as switch, patch.object(model_profiles, "_save_selection"):
                result = model_profiles.select_local_model("ollama", model="qwen2.5:7b")
        self.assertIn("switched", result)
        switch.assert_called_once_with("ollama", ollama_model="qwen2.5:7b")

    def test_ollama_switch_never_downloads_missing_model(self):
        with patch.object(model_profiles, "_ollama_tags", return_value=([], None)):
            with patch("brain.set_model_profile") as switch:
                result = model_profiles.select_local_model("ollama", model="missing:latest")
        self.assertIn("not installed", result)
        switch.assert_not_called()

    def test_gguf_switch_requires_existing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder) / "local.gguf"
            model.write_bytes(b"test")
            with patch("brain.set_model_profile") as switch, patch.object(model_profiles, "_save_selection"):
                result = model_profiles.select_local_model("llamacpp", model_path=str(model))
        self.assertIn("switched", result)
        switch.assert_called_once()

    def test_unknown_backend_rejected(self):
        self.assertIn("Supported backends", model_profiles.select_local_model("remote"))


if __name__ == "__main__":
    unittest.main()
