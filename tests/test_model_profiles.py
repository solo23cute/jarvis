import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import model_profiles


class LocalModelProfileTests(unittest.TestCase):
    def test_inventory_lists_jarvis_model_files(self):
        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder) / "jarvis-creative-4b-q4_k_m.gguf"
            model.write_bytes(b"x" * 100)
            with patch.object(model_profiles, "MODEL_DIR", Path(folder)):
                result = model_profiles.list_local_models()
        self.assertIn(model.name, result)

    def test_switch_requires_existing_gguf(self):
        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder) / "local.gguf"
            model.write_bytes(b"test")
            with patch("brain.set_model_profile") as switch, patch.object(model_profiles, "_save_selection"):
                result = model_profiles.select_local_model(str(model))
        self.assertIn("switched", result)
        switch.assert_called_once()

    def test_install_requires_explicit_approval(self):
        with patch("huggingface_hub.hf_hub_download") as download:
            result = model_profiles.install_local_model("example/model", "model-q4.gguf")
        self.assertIn("approve", result.lower())
        download.assert_not_called()

    def test_install_downloads_renames_verifies_and_switches(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "source.gguf"
            source.write_bytes(b"x" * 100_000_001)
            target_dir = Path(folder) / "jarvis-models"
            with patch.object(model_profiles, "MODEL_DIR", target_dir):
                with patch("huggingface_hub.hf_hub_download", return_value=str(source)) as download:
                    with patch.object(model_profiles, "select_local_model",
                                      return_value="Jarvis switched its built-in brain") as switch:
                        result = model_profiles.install_local_model(
                            "example/model", "source.gguf", approved=True
                        )
            self.assertIn("built-in brain", result)
            installed = target_dir / model_profiles.DEFAULT_MODEL_FILENAME
            self.assertTrue(installed.is_file())
            self.assertEqual(installed.stat().st_size, source.stat().st_size)
            switch.assert_not_called()
            download.assert_called_once_with(repo_id="example/model", filename="source.gguf", token=False)
            self.assertIn("Jarvis and Lilbear model selections were not changed", result)

    def test_install_rejects_paths_and_non_gguf_files(self):
        with patch("huggingface_hub.hf_hub_download") as download:
            result = model_profiles.install_local_model(
                "example/model", "../bad.gguf", approved=True
            )
        self.assertIn("single GGUF filename", result)
        download.assert_not_called()

    def test_tool_registry_exposes_embedded_installer(self):
        self.assertIn("install_local_model", model_profiles.TOOLS)
        self.assertNotIn("install_ollama_model", model_profiles.TOOLS)


if __name__ == "__main__":
    unittest.main()
