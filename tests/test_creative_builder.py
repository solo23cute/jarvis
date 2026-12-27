import tempfile
import unittest
from pathlib import Path
import creative_builder

class CreativeBuilderTests(unittest.TestCase):
    def test_creates_editable_project_without_external_app(self):
        with tempfile.TemporaryDirectory() as tmp:
            result=creative_builder.create_character_animation_project(
                str(Path(tmp)/"character_project"),"Test Hero",["idle","walk","jump"])
            self.assertTrue(result["created"])
            self.assertFalse(result["blender_executed"])
            self.assertTrue((Path(result["project_dir"])/"generate_character.py").exists())
            self.assertTrue((Path(result["project_dir"])/"project_spec.json").exists())
    def test_rejects_empty_actions(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                creative_builder.create_character_animation_project(str(Path(tmp)/"empty"),actions=[])

if __name__=="__main__": unittest.main()
