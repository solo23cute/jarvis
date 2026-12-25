"""Tests for the PolyForge engine: polyforge.py, skin_recolor.py,
engine_pipeline.py, godot_pack.py (see docs/POLYFORGE-ENGINE.md).

Written for this PR but NOT executed — the jarvis repo has no test CI
(only build-exe.yml), and this work was authored through the GitHub
connector without running code, the same honesty as PRs #18 and #20.
Run them once before merging:

    python -m pytest tests/test_polyforge_engine.py

(or: python -m unittest tests.test_polyforge_engine)
"""
import json
import struct
import unittest

import engine_pipeline
import polyforge
import skin_recolor


def _blueprint(shapes):
    return {"name": "Test Rig", "detail": "low",
            "parts": [{"name": f"part {i}", "shape": shape,
                       "position": [i * 2.0, 0, 0], "rotation": [0, 0, 0],
                       "scale": [1, 1, 1],
                       "material": {"name": f"mat {i}", "color": "#3366cc",
                                    "finish": "matte"}}
                      for i, shape in enumerate(shapes)]}


class TestPolyForge(unittest.TestCase):
    def test_all_nine_primitives_compile_with_uvs(self):
        mesh = polyforge.compile_blueprint(_blueprint(polyforge.PRIMITIVES))
        self.assertEqual(len(mesh["groups"]), 9)
        self.assertEqual(len(mesh["positions"]), len(mesh["uvs"]))
        self.assertEqual(len(mesh["positions"]), len(mesh["normals"]))
        for u, v in mesh["uvs"]:
            self.assertTrue(-0.001 <= u <= 1.001 and -0.001 <= v <= 1.001, (u, v))
        self.assertLess(max(mesh["indices"]), len(mesh["positions"]))
        self.assertTrue(all(len(mesh["indices"][i:i + 3]) == 3
                            for i in range(0, len(mesh["indices"]), 3)))

    def test_part_transform_moves_geometry(self):
        bp = {"name": "Moved", "detail": "low", "parts": [
            {"name": "box", "shape": "box", "position": [5, 0, 0],
             "rotation": [0, 0, 0], "scale": [2, 1, 1],
             "material": {"name": "m", "color": "#ff0000", "finish": "gloss"}}]}
        mesh = polyforge.compile_blueprint(bp)
        xs = [p[0] for p in mesh["positions"]]
        self.assertAlmostEqual(min(xs), 4.0, places=3)
        self.assertAlmostEqual(max(xs), 6.0, places=3)

    def test_atlas_cells_do_not_overlap(self):
        mesh = polyforge.unwrap_atlas(
            polyforge.compile_blueprint(_blueprint(["box", "sphere", "cone", "torus"])), "smart")
        ranges = []
        for group in mesh["groups"]:
            uvs = mesh["uvs"][group["start_vertex"]:group["start_vertex"] + group["vertex_count"]]
            ranges.append((min(u for u, v in uvs), max(u for u, v in uvs),
                           min(v for u, v in uvs), max(v for u, v in uvs)))
        for i, a in enumerate(ranges):
            self.assertTrue(0 <= a[0] and a[1] <= 1 and 0 <= a[2] and a[3] <= 1)
            for b in ranges[i + 1:]:
                overlap = a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]
                self.assertFalse(overlap, (a, b))

    def test_glb_round_trip_with_texture(self):
        bp = _blueprint(["box", "sphere"])
        bp["parts"][0]["material"]["texture"] = "fur.png"
        mesh = polyforge.unwrap_atlas(polyforge.compile_blueprint(bp), "smart")
        data = polyforge.export_glb(mesh, {"fur.png": b"\x89PNG\r\n\x1a\nfake"})
        info = polyforge.parse_glb(data)
        self.assertEqual(info["version"], 2)
        self.assertEqual(info["total"], len(data))
        gltf = info["gltf"]
        self.assertEqual(gltf["asset"]["version"], "2.0")
        self.assertEqual(len(gltf["meshes"][0]["primitives"]), 2)
        self.assertEqual(gltf["buffers"][0]["byteLength"], info["bin_length"])
        self.assertEqual(gltf["images"][0]["name"], "fur.png")
        prim = gltf["meshes"][0]["primitives"][0]
        self.assertIn("TEXCOORD_0", prim["attributes"])
        pos_acc = gltf["accessors"][prim["attributes"]["POSITION"]]
        self.assertEqual(pos_acc["count"], mesh["groups"][0]["vertex_count"])
        self.assertEqual(len(pos_acc["min"]), 3)

    def test_stl_and_obj_exports(self):
        mesh = polyforge.compile_blueprint(_blueprint(["box"]))
        stl = polyforge.export_stl(mesh)
        self.assertEqual(struct.unpack_from("<I", stl, 80)[0], len(mesh["indices"]) // 3)
        self.assertEqual(len(stl), 84 + 50 * (len(mesh["indices"]) // 3))
        obj, mtl = polyforge.export_obj(mesh)
        self.assertIn("vt ", obj)
        self.assertIn("usemtl", obj)
        self.assertIn("newmtl", mtl)

    def test_vertex_paint_lands_in_glb(self):
        bp = _blueprint(["box"])
        bp["parts"][0]["vertex_color"] = "#ff0000"
        mesh = polyforge.compile_blueprint(bp)
        self.assertIsNotNone(mesh["colors"])
        info = polyforge.parse_glb(polyforge.export_glb(mesh))
        prim = info["gltf"]["meshes"][0]["primitives"][0]
        self.assertIn("COLOR_0", prim["attributes"])


class TestSkinRecolor(unittest.TestCase):
    def test_twenty_five_skins_transcribed(self):
        self.assertEqual(len(skin_recolor.SKINS), 25)
        self.assertIn("rainbow", skin_recolor.SKIN_BY_ID)
        self.assertEqual(skin_recolor.SKIN_BY_ID["fire"]["hue"], 0.02)
        self.assertEqual(skin_recolor.SKIN_BY_ID["shadow"]["light_mult"], 0.34)

    def test_fur_rule_and_eye_islands(self):
        self.assertTrue(skin_recolor.is_fur(128, 0, 255))     # saturated purple fur
        self.assertFalse(skin_recolor.is_fur(255, 255, 255))  # white sclera
        self.assertFalse(skin_recolor.is_fur(0, 0, 0))        # black pupil
        fire = skin_recolor.SKIN_BY_ID["fire"]
        self.assertEqual(skin_recolor.recolor_pixel(255, 255, 255, fire), (255, 255, 255))
        self.assertEqual(skin_recolor.recolor_pixel(0, 0, 0, fire), (0, 0, 0))

    def test_fur_pixel_takes_the_skin_hue(self):
        import colorsys
        fire = skin_recolor.SKIN_BY_ID["fire"]
        r, g, b = skin_recolor.recolor_pixel(128, 0, 255, fire)
        hue, _lum, _sat = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        self.assertAlmostEqual(hue, 0.02, delta=0.03)

    def test_rainbow_varies_across_the_picture(self):
        rainbow = skin_recolor.SKIN_BY_ID["rainbow"]
        left = skin_recolor.recolor_pixel(128, 0, 255, rainbow, x=0, y=0, width=100, height=100)
        right = skin_recolor.recolor_pixel(128, 0, 255, rainbow, x=99, y=0, width=100, height=100)
        self.assertNotEqual(left, right)

    def test_recolor_rgba_buffer(self):
        pixels = bytes([128, 0, 255, 255, 255, 255, 255, 255])
        out = skin_recolor.recolor_rgba(pixels, 2, 1, "fire")
        self.assertEqual(len(out), 8)
        self.assertEqual(out[4:8], bytes([255, 255, 255, 255]))  # eye pixel untouched


class TestEnginePipeline(unittest.TestCase):
    DESC = ("a candy runner where a bear collects coins and a timer, "
            "with a red tree and a house")

    def test_parse_binds_everything_named(self):
        spec = engine_pipeline.parse_description(self.DESC)
        self.assertEqual(spec["genre"], "runner")
        keys = {f["key"] for f in spec["features"]}
        self.assertIn("coins", keys)
        self.assertIn("timer", keys)
        self.assertIn("tree", spec["models"])
        self.assertIn("house", spec["models"])
        self.assertIn("bear", spec["characters"])
        self.assertIn("red", spec["colors"])

    def test_refused_features_are_named_not_built(self):
        spec = engine_pipeline.parse_description("an online multiplayer shooter with in-app purchases")
        refused = {r["key"] for r in spec["refused"]}
        self.assertIn("multiplayer", refused)
        self.assertIn("payments", refused)

    def test_checklist_verification_reports_present_and_missing(self):
        spec = engine_pipeline.parse_description(self.DESC + " and swimming")
        checklist = engine_pipeline.build_checklist(spec)
        facts = {"genre_built": "runner",
                 "design": {"theme_key": "candy", "theme": "Candy Kingdom", "mood": "bouncy and sweet"},
                 "palette_hex": ["#d43a2f", "#7fd8a4"],
                 "models_built": {"tree", "house"}, "page": "<html></html>",
                 "skin_made": False, "map_pieces": {}}
        verified = {v["item"]: v for v in engine_pipeline.verify_checklist(spec, checklist, facts)}
        by_kind = {}
        for v in verified.values():
            by_kind.setdefault(v["kind"], []).append(v)
        self.assertTrue(all(v["status"] == "present" for v in by_kind["model"]))
        swim = [v for v in by_kind["feature"] if v["key"] == "swimming"][0]
        self.assertEqual(swim["status"], "missing")  # reported, never faked
        self.assertTrue(swim["why"])
        bear = by_kind["character"][0]
        self.assertEqual(bear["status"], "missing")

    def test_store_entry_shape_matches_the_catalog(self):
        spec = engine_pipeline.parse_description(self.DESC)
        entry = engine_pipeline.store_entry(spec, complete=True)
        for field in ("id", "name", "emoji", "category", "status", "price",
                      "desc", "repo", "download", "web", "version", "android"):
            self.assertIn(field, entry)
        self.assertEqual(entry["price"], "FREE")
        self.assertEqual(entry["status"], "Playable")
        self.assertEqual(engine_pipeline.store_entry(spec, complete=False)["status"],
                         "In Progress")

    def test_design_map_is_exact_and_deterministic(self):
        desc = "a room with a table, two chairs and a bed, door on the left"
        first = engine_pipeline.design_map(desc)
        second = engine_pipeline.design_map(desc)
        self.assertEqual(first, second)  # same words, same map — no dice
        self.assertEqual(first["pieces"], {"table": 1, "chair": 2, "bed": 1})
        self.assertEqual(first["door"], "left")
        self.assertTrue(any(row.startswith("D") for row in first["grid"]))
        chars = "".join(first["grid"])
        self.assertEqual(chars.count("t"), 1)
        self.assertEqual(chars.count("c"), 2)
        self.assertEqual(chars.count("b"), 1)

    def test_builder_genre_is_picked_up(self):
        spec = engine_pipeline.parse_description(
            "a remodel game where you decorate rooms with furniture")
        self.assertEqual(spec["genre"], "builder")


if __name__ == "__main__":
    unittest.main()
