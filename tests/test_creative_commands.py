import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import agent  # registers the creative commands in the shared PC/phone tool registry
import brain
import creative_commands
import creative_builder
import tools


class CreativeCommandIntegrationTests(unittest.TestCase):
    def test_commands_are_registered_for_conversation_router(self):
        expected = {
            "create_character_animation", "build_character_animation_with_blender",
            "discover_creative_applications", "explain_creative_workflow",
            "launch_creative_application", "get_country_holidays",
            "get_worldwide_upcoming_holidays", "tell_jarvis_joke", "cheer_user_up",
        }
        self.assertTrue(expected.issubset(set(tools.TOOLS)))
        prompt = brain.system_prompt()
        self.assertIn("create_character_animation", prompt)
        self.assertIn("get_worldwide_upcoming_holidays", prompt)

    def test_native_creation_writes_project_and_valid_python_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(creative_commands, "WORKSPACE", Path(tmp)):
                result = json.loads(creative_commands.create_character_animation(
                    "Test Hero", ["idle", "walk", "jump"], "hero-test"))
            project = Path(result["project_dir"])
            self.assertTrue(result["created"])
            self.assertTrue((project / "project_spec.json").is_file())
            script = (project / "generate_character.py").read_text(encoding="utf-8")
            compile(script, "generate_character.py", "exec")
            self.assertIn("export_animation_mode=\"ACTIONS\"", script)
            self.assertIn("bpy.data.actions.new", script)

    def test_generated_actions_are_kept_as_distinct_clips(self):
        script = creative_builder._blender_script("Hero", ["idle", "walk", "jump"])
        self.assertIn("for clip_name in clip_names", script)
        self.assertIn("bpy.data.actions.new(name=clip_name)", script)

    def test_blender_execution_is_not_requested_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = creative_builder.create_character_animation_project(
                str(Path(tmp) / "project"), actions=["idle"])
        self.assertFalse(result["blender_executed"])

    def test_joke_and_supportive_response(self):
        self.assertIsInstance(creative_commands.tell_jarvis_joke(), str)
        self.assertIsInstance(creative_commands.cheer_user_up(), str)

    def test_creative_launch_requires_confirmation(self):
        with patch.object(tools, "confirm_callback", None):
            result = creative_commands.launch_creative_application("blender")
        self.assertFalse(result["launched"])


if __name__ == "__main__":
    unittest.main()
