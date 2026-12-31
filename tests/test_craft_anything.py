import unittest
from unittest.mock import patch
import craft_anything


class CraftAnythingTests(unittest.TestCase):
    def test_analyze_requires_a_description_or_file_list(self):
        self.assertIn("Tell me what the app should do", craft_anything.craft_anything(action="analyze"))

    def test_analyze_saves_the_shared_blueprint(self):
        blueprint = {"appLabel": "Example", "screens": [], "features": []}
        with patch.object(craft_anything.reengineer, "reengineer", return_value="Blueprint ready"), \
             patch.object(craft_anything.reengineer, "load_last_blueprint", return_value=blueprint), \
             patch.object(craft_anything.recraft, "save_last_blueprint") as save:
            result = craft_anything.craft_anything(action="analyze", name="Example", description="A notes app")
        self.assertIn("shared blueprint", result)
        save.assert_called_once_with(blueprint)

    def test_build_delegates_and_passes_optional_source_path(self):
        with patch.object(craft_anything.recraft, "recraft", return_value="Build complete") as build:
            result = craft_anything.craft_anything(action="build", path="owned-app.zip", name="Example", theme="bear")
        self.assertEqual(result, "Build complete")
        build.assert_called_once_with(action="build", path="owned-app.zip", name="Example", theme="bear", brief="")

    def test_inspect_requires_a_path(self):
        self.assertIn("Give me the APK", craft_anything.craft_anything(action="inspect"))

    def test_themes_uses_shared_catalog(self):
        with patch.object(craft_anything.recraft, "recraft", return_value="Re-craft themes:") as themes:
            craft_anything.craft_anything(action="themes")
        themes.assert_called_once_with(action="themes")


if __name__ == "__main__":
    unittest.main()
