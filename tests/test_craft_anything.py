import os
import tempfile
import unittest
from unittest.mock import patch

import craft_anything


class CraftAnythingTests(unittest.TestCase):
    def test_empty_analysis_requests_input_without_crashing(self):
        result = craft_anything.craft_anything(action="analyze")
        self.assertIn("Tell me what the app should do", result)

    def test_analysis_saves_shared_blueprint_for_recraft(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(craft_anything.reengineer, "reengineer_dir", return_value=os.path.join(tmp, "analysis")), \
                 patch.object(craft_anything.recraft, "recraft_dir", return_value=os.path.join(tmp, "recraft")):
                result = craft_anything.craft_anything(
                    action="analyze",
                    name="Garden Planner",
                    description="A garden planner with plant collections, calendar reminders, and photo gallery."
                )
                self.assertIn("Craft Anything saved", result)
                self.assertTrue(os.path.isfile(os.path.join(tmp, "analysis", "BLUEPRINT.json")))
                self.assertTrue(os.path.isfile(os.path.join(tmp, "recraft", "last-blueprint", "BLUEPRINT.json")))
                self.assertIsNotNone(craft_anything.recraft.load_last_blueprint())

    def test_build_delegates_to_existing_recraft_generator(self):
        with patch.object(craft_anything.recraft, "recraft", return_value="Project ZIP: demo.zip") as build:
            result = craft_anything.craft_anything(
                action="build", name="Fresh App", theme="ocean", brief="soft blue design"
            )
        self.assertEqual(result, "Project ZIP: demo.zip")
        build.assert_called_once_with(
            action="build", path="", name="Fresh App", theme="ocean", brief="soft blue design"
        )

    def test_inspect_requires_a_path(self):
        self.assertIn("Give me the APK", craft_anything.craft_anything(action="inspect"))


if __name__ == "__main__":
    unittest.main()
