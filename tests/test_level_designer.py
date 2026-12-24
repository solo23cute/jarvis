import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import level_designer as ld
import quick_commands as q


def test_runner_level_fair_and_themed():
    level = ld.design_special_level("Candy Rush", "food", "hard", seed=7)
    assert level["theme"] == "Pizza Party" and level["valid"]
    assert len(level["segments"]) == 6
    assert all(seg["open_lanes"] for seg in level["segments"])


def test_city_and_habitat_levels():
    city = ld.design_special_level("Armyverse", "dinosaur", seed=3)
    assert city["kind"] == "city" and len(city["blocks"]) == 16 and city["valid"]
    hab = ld.design_special_level("SpriteHollow", "holiday", seed=3)
    assert hab["kind"] == "habitat" and hab["zones"]


def test_exports():
    level = ld.design_special_level("Puffle Rush", "snow", seed=1)
    assert json.loads(ld.export_level(level, "json"))["theme"] == "Snowy Hills"
    assert "LEVEL = " in ld.export_level(level, "python")
    assert "export const LEVEL" in ld.export_level(level, "javascript")
    assert "Segment(" in ld.export_level(level, "kotlin")
    assert ld.export_level(level, "markdown").startswith("# Snowy Hills")


def test_ideas_and_quick_commands():
    assert "Level ideas for Candy Rush" in ld.level_ideas("Candy Rush", 4, seed=2)
    assert "Pizza Party" in q.handle("design a food level for candy rush")
    assert "Level ideas" in q.handle("level ideas for puffle rush")
