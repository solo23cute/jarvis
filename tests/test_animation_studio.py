import unittest
from unittest.mock import patch
import animation_studio

class AnimationStudioTests(unittest.TestCase):
 def test_tool_discovery(self):
  with patch("animation_studio.shutil.which",return_value=None):
   result=animation_studio.discover_animation_tools()
  self.assertIn("blender",[x["id"] for x in result])
  self.assertIn("opentoonz",[x["id"] for x in result])
  self.assertTrue(all(not x["installed"] for x in result))
 def test_character_animation_workflow(self):
  steps=animation_studio.recommend_animation_workflow("make a character walk cycle and jump")
  self.assertTrue(any("AnimationTree" in x for x in steps))
 def test_2d_animation_workflow(self):
  steps=animation_studio.recommend_animation_workflow("create a hand drawn 2D sprite")
  self.assertTrue(any("OpenToonz" in x for x in steps))
 def test_vfx_workflow(self):
  steps=animation_studio.recommend_animation_workflow("create smoke and magic particles")
  self.assertTrue(any("particles" in x.lower() for x in steps))

if __name__=="__main__": unittest.main()
