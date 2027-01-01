"""Item H: the level designer SHOWS the level — a picture rendered from
the design's own data (lanes, blocked lanes, blocks, zones, palette),
saved as a file and referenced by the design reply."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_TMP = tempfile.mkdtemp(prefix="jarvis-level-render-test-")
os.environ["JARVIS_LEVEL_DESIGNS"] = str(Path(_TMP) / "designs")

import level_designer  # noqa: E402
import level_render  # noqa: E402


class LevelRenderTest(unittest.TestCase):
    def test_runner_picture_is_the_design(self):
        level = level_designer.design_special_level("Candy Rush", "candy", "normal", seed=7)
        svg = level_render.render_svg(level)
        self.assertTrue(svg.startswith("<svg"))
        self.assertIn(level["theme"], svg)
        # every segment's beat and obstacle is in the picture
        for seg in level["segments"]:
            self.assertIn(seg["beat"], svg)
            self.assertIn(seg["scenery"], svg)
        # blocked lanes are drawn as blocked (one ✕ per blocked lane)
        blocked = sum(len(s["blocked_lanes"]) for s in level["segments"])
        self.assertEqual(svg.count("✕"), blocked)
        # the theme's own palette paints the picture
        for name in level["palette"]:
            self.assertIn(level_render.color(name), svg)

    def test_city_and_habitat_pictures(self):
        city = level_designer.design_special_level("Armyverse", "neon", seed=3)
        svg = level_render.render_svg(city)
        for block in city["blocks"]:
            self.assertIn(block["place"].title(), svg)
        habitat = level_designer.design_special_level("SpriteHollow", "jungle", seed=3)
        svg = level_render.render_svg(habitat)
        for zone in habitat["zones"]:
            self.assertIn(zone["zone"], svg)

    def test_design_reply_references_a_real_picture_file(self):
        reply = level_designer.design_level_reply("Candy Rush", "snow", "normal")
        self.assertIn("drew the level", reply)
        latest = level_render.latest_design()
        self.assertIsNotNone(latest)
        self.assertTrue(Path(latest["file"]).exists())
        self.assertIn("Snowy Hills", latest["svg"])

    def test_design_and_render_returns_artifact(self):
        level, description, rendered = level_render.design_and_render(
            "Puffle Rush", "galaxy", seed=11)
        self.assertTrue(Path(rendered["file"]).exists())
        self.assertEqual(level["render"]["name"], rendered["name"])
        self.assertIn(level["theme"], description)


if __name__ == "__main__":
    unittest.main()
