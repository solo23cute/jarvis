"""Tests for the designer upgrade: concept_art, designer_upgrade,
model_forge and idea_to_game.

Written for the designer-upgrade PR but NOT run by CI (the jarvis repo has
no test workflow — only build-exe.yml). Run them on a PC with:

    python -m pytest tests/test_designer_upgrade.py
    # or
    python -m unittest discover -s tests -p "test_designer_upgrade.py"

Everything here is pure logic: no network, no picture downloads.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import concept_art as ca
import designer_upgrade as du
import idea_to_game as ig
import level_designer as ld
import model_forge as mf


# ---------------------------------------------------------------- concept art
def test_prompt_and_url():
    prompt = ca.build_prompt("a snowy pine forest with a frozen pond")
    assert "snowy pine forest" in prompt
    assert "concept art" in prompt and "no text" in prompt
    url = ca.image_url(prompt, seed=7)
    assert url.startswith("https://image.pollinations.ai/prompt/")
    assert "seed=7" in url and "width=1024" in url


def test_palette_from_samples_buckets_and_orders():
    samples = [((240, 120, 160), 50), ((245, 125, 165), 30),  # one pink bucket
               ((60, 160, 90), 20),                            # green
               ((250, 240, 220), 10)]                          # cream
    palette = ca.palette_from_samples(samples, count=3)
    assert palette[0] == ca.rgb_to_hex((240, 120, 160))
    assert len(palette) == 3
    assert all(c.startswith("#") and len(c) == 7 for c in palette)


def test_palette_fallbacks():
    assert "#bfe3f2" in ca.palette_from_description("an ice blue pond")
    filled = ca.expand_palette(["#d43a2f"], count=5)
    assert 3 <= len(filled) <= 5 and filled[0] == "#d43a2f"
    assert ca.palette_words(["#f278a8"]) == "pink"


# ---------------------------------------------------------------- image-first levels
def test_enrich_keeps_old_fields_and_adds_layers():
    base = ld.design_special_level("Candy Rush", "snow", "normal", seed=4)
    level, spec = du.design_from_spec("a snowy pine forest with a frozen pond",
                                      game="Candy Rush", seed=4)
    for key in ("theme", "segments", "palette", "secret_route", "finale", "music"):
        assert level[key] == base[key] or key == "palette"
    assert level["valid"] and level["design_source"] == "concept-image"
    assert len(level["palette_hex"]) >= 3
    for seg in level["segments"]:
        layers = seg["layers"]
        assert set(layers) >= {"background", "midground", "foreground"}
        assert layers["detail_count"] >= 4
        assert layers["background"]["color"].startswith("#")
    assert ld.validate_level(level)


def test_enrich_city_and_targets():
    level, _ = du.design_from_spec("a neon city night", game="Armyverse", target="pc")
    assert level["kind"] == "city" and level["target"]["name"] == "computer"
    assert all("layers" in b for b in level["blocks"])
    phone, _ = du.design_from_spec("a neon city night", game="Armyverse", target="phone")
    assert phone["target"]["max_on_screen"] < level["target"]["max_on_screen"]


def test_inject_concept_image_is_additive():
    page = "<html><body><canvas></canvas><script>game()</script></body></html>"
    out = du.inject_concept_image(page, "assets/concept.jpg", mode="title")
    assert "assets/concept.jpg" in out and "conceptCover" in out
    assert "<script>game()</script>" in out  # the game itself is untouched
    backdrop = du.inject_concept_image(page, "assets/concept.jpg", mode="backdrop")
    assert "background-image" in backdrop
    assert du.inject_concept_image("<html></html>", "x.jpg") == "<html></html>"


# ---------------------------------------------------------------- model forge
def test_model_is_multi_part_with_materials():
    model = mf.build_model("a red castle tower")
    assert model["kind"] == "tower" and len(model["parts"]) >= 4
    assert len(model["materials"]) >= 3
    finishes = {p["finish"] for p in model["parts"]}
    assert "glow" in finishes  # the window glows; parts are not one flat block
    roof = [p for p in model["parts"] if p["name"] == "roof"][0]
    assert roof["material"]["name"] == "red"  # Solo's colour word wins


def test_obj_export_has_geometry_and_materials():
    model = mf.build_model("a cozy house")
    obj, mtl = mf.export_obj(model)
    assert obj.count("\nv ") > 40 and "\nf " in obj
    assert obj.count("usemtl") == len(model["parts"])
    assert "newmtl" in mtl and "Kd " in mtl
    assert mf.build_model("a rocket")["kind"] == "rocket"
    assert mf.build_model("something entirely new")["kind"] == "house"


# ---------------------------------------------------------------- idea to game
def test_idea_game_is_original():
    design = ig.design_from_idea("Zorp Blaster Deluxe: blast the zorps in space", seed=2)
    title = design["title"].lower()
    for banned in ("zorp", "blaster", "deluxe"):
        assert banned not in title
    assert design["recommended_genre"] in ("topdown", "platformer", "runner",
                                            "shooter", "openworld", "3d", "human3d")
    assert len(design["mechanics"]) == 2
    assert "No code, art, music" in design["originality"]
    text = ig.game_from_idea("a game where you stack cakes as high as you can")
    assert "original game" in text and "stack" in text.lower()
