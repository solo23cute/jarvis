"""UI styles registry: palettes, persona-linked skins, switching, state."""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ui_styles

_REAL_WRITE_WEB = ui_styles.write_web_styles


class _StateCase(unittest.TestCase):
    """Base: isolated state files in a temp dir, no web file writes."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = str(Path(self.tmp.name) / "ui_style.json")
        self.persona_state = str(Path(self.tmp.name) / "persona_state.json")
        env = {"JARVIS_UI_STYLE_STATE": self.state,
               "JARVIS_PERSONA_STATE": self.persona_state}
        self._env = patch.dict(os.environ, env)
        self._env.start()
        self._web = patch.object(ui_styles, "write_web_styles", lambda path=None: True)
        self._web.start()

    def tearDown(self):
        self._web.stop()
        self._env.stop()
        self.tmp.cleanup()


class RegistryTests(_StateCase):
    def test_styles_in_order(self):
        self.assertEqual(ui_styles.STYLE_ORDER,
                         ["bear", "classic", "crimson", "gold",
                          "emerald", "violet", "mono", "magenta",
                          "cobalt", "solar", "glacier",
                          "ember", "royal", "gilded", "silver",
                          "bluegold", "rose", "tealgold", "aurora",
                          "peacock", "stark"])
        self.assertEqual(set(ui_styles.STYLES), set(ui_styles.STYLE_ORDER))

    def test_every_style_is_complete(self):
        palette_keys = {"bg", "panel", "line", "text", "mute", "accent",
                        "accent2", "ok", "bright", "deep", "mid",
                        "terminal", "active", "send", "talk"}
        css_keys = {"--bg", "--panel", "--line", "--text", "--mute",
                    "--accent", "--accent2", "--ok", "--bright", "--deep",
                    "--mid", "--terminal", "--btn", "--btn-hover", "--glow",
                    "--grid", "--stage"}
        for sid, style in ui_styles.STYLES.items():
            self.assertEqual(set(style["palette"]), palette_keys, sid)
            self.assertEqual(set(style["css"]), css_keys, sid)
            self.assertEqual(set(style["orb"]),
                             {"calm", "listening", "speaking", "thinking"}, sid)
            self.assertTrue(0 <= style["glow"] <= 1, sid)
            for entry in style["orb"].values():
                self.assertEqual(set(entry),
                                 {"core", "mid", "deep", "glow", "level"}, sid)

    def test_original_three_keep_solos_values(self):
        # The palettes Solo already had must not drift in the move.
        self.assertEqual(ui_styles.STYLES["bear"]["palette"]["accent"], "#ff2a3c")
        self.assertEqual(ui_styles.STYLES["bear"]["palette"]["bg"], "#0a0103")
        self.assertEqual(ui_styles.STYLES["classic"]["palette"]["accent"], "#19bfff")
        self.assertEqual(ui_styles.STYLES["violet"]["palette"]["accent"], "#a855f7")
        self.assertEqual(ui_styles.STYLES["classic"]["orb"]["calm"]["mid"], "#40c4ff")

    def test_persona_style_map(self):
        self.assertEqual(ui_styles.PERSONA_STYLES, {
            "jarvis": "classic", "ultron": "crimson", "friday": "gold",
            "jocasta": "violet", "lilbear": "bear",
            "edith": "emerald", "vision": "classic", "karen": "gold",
            "oracle": "violet", "gecko": "emerald", "veronica": "crimson",
            "forge": "mono", "heimdall": "gold", "agata": "violet",
            "wren": "gold", "sage": "emerald", "nona": "violet",
            "blip": "gold", "ada": "violet", "maya": "emerald",
            "stark": "stark", "hitachi": "bear",
            "sasuke": "violet"})

    def test_aliases(self):
        self.assertEqual(ui_styles.resolve_style("crimson"), "crimson")
        self.assertEqual(ui_styles.resolve_style("amber"), "gold")
        self.assertEqual(ui_styles.resolve_style("blue"), "classic")
        self.assertEqual(ui_styles.resolve_style("red and black"), "bear")
        self.assertEqual(ui_styles.resolve_style("black and white"), "mono")
        self.assertEqual(ui_styles.resolve_style("purple"), "violet")
        self.assertIsNone(ui_styles.resolve_style("plaid"))
        self.assertIsNone(ui_styles.resolve_style(""))


class SwitchingTests(_StateCase):
    def test_fresh_install_opens_in_bear(self):
        self.assertEqual(ui_styles.current_style(), "bear")
        self.assertEqual(ui_styles.current()["mode"], "persona")

    def test_persona_switches_reskin(self):
        self.assertEqual(ui_styles.on_persona_changed("ultron"), "crimson")
        self.assertEqual(ui_styles.current_style(), "crimson")
        self.assertEqual(ui_styles.on_persona_changed("friday"), "gold")
        self.assertEqual(ui_styles.on_persona_changed("jocasta"), "violet")
        self.assertEqual(ui_styles.on_persona_changed("jarvis"), "classic")
        self.assertEqual(ui_styles.on_persona_changed("lilbear"), "bear")

    def test_manual_pin_survives_persona_switch(self):
        ui_styles.set_style("emerald")
        self.assertIsNone(ui_styles.on_persona_changed("ultron"))
        self.assertEqual(ui_styles.current_style(), "emerald")
        ui_styles.follow_persona()
        self.assertEqual(ui_styles.current_style(), "crimson")

    def test_follow_persona_applies_immediately(self):
        ui_styles.on_persona_changed("friday")
        ui_styles.set_style("mono")
        style = ui_styles.follow_persona()
        self.assertEqual(style, ui_styles.STYLES["gold"])

    def test_persona_override_is_remembered(self):
        self.assertEqual(ui_styles.set_persona_style("friday", "emerald"), "emerald")
        self.assertEqual(ui_styles.style_for_persona("friday"), "emerald")
        self.assertEqual(ui_styles.on_persona_changed("friday"), "emerald")
        self.assertIsNone(ui_styles.set_persona_style("friday", "plaid"))
        self.assertIsNone(ui_styles.set_persona_style("nobody", "gold"))

    def test_state_survives_reload(self):
        ui_styles.set_style("violet")
        raw = json.loads(Path(self.state).read_text(encoding="utf-8"))
        self.assertEqual(raw["style"], "violet")
        self.assertEqual(raw["mode"], "manual")
        self.assertEqual(ui_styles.current_style(), "violet")

    def test_persona_state_file_is_picked_up(self):
        Path(self.persona_state).write_text(
            json.dumps({"persona": "ultron"}), encoding="utf-8")
        self.assertEqual(ui_styles.active_persona(), "ultron")
        self.assertEqual(ui_styles.sync_from_persona_state(), "crimson")
        self.assertIsNone(ui_styles.sync_from_persona_state())

    def test_auto_day_night(self):
        ui_styles.follow_time()
        noon = datetime(2026, 12, 30, 12, 0)
        night = datetime(2026, 12, 30, 23, 30)
        self.assertEqual(ui_styles.current_style(now=noon), "classic")
        self.assertEqual(ui_styles.current_style(now=night), "bear")
        ui_styles.follow_time(day="gold", night="mono")
        self.assertEqual(ui_styles.current_style(now=noon), "gold")
        self.assertEqual(ui_styles.current_style(now=night), "mono")
        self.assertIsNone(ui_styles.follow_time(day="plaid"))


class CommandAndToolTests(_StateCase):
    def test_voice_phrases(self):
        reply = ui_styles.handle_command("Jarvis, use crimson style")
        self.assertIn("Crimson", reply)
        self.assertEqual(ui_styles.current_style(), "crimson")
        reply = ui_styles.handle_command("what style is this")
        self.assertIn("Crimson", reply)
        reply = ui_styles.handle_command("follow my persona")
        self.assertIn("follows your persona", reply)
        reply = ui_styles.handle_command("list styles")
        self.assertIn("Emerald", reply)

    def test_voice_phrases_do_not_steal_other_commands(self):
        self.assertIsNone(ui_styles.handle_command("change voice style to lilbear"))
        self.assertIsNone(ui_styles.handle_command("what time is it"))
        self.assertIsNone(ui_styles.handle_command("open calculator"))

    def test_tools(self):
        out = ui_styles.TOOLS["ui_style_set"](style="gold")
        self.assertIn("Gold", out)
        self.assertIn("Gold", ui_styles.TOOLS["ui_style_current"]())
        listing = ui_styles.TOOLS["ui_style_list"]()
        for label in ("Bear Red/Black", "Crimson", "Mono"):
            self.assertIn(label, listing)
        out = ui_styles.TOOLS["ui_style_for_persona"](persona="ultron")
        self.assertIn("Crimson", out)
        out = ui_styles.TOOLS["ui_style_set"](style="plaid")
        self.assertIn("don't know", out)
        out = ui_styles.TOOLS["ui_style_set"]()
        self.assertIn("cycled", out)

    def test_tools_registered_in_tools_py(self):
        # In a clean subprocess: the full suite leaves stub modules in
        # sys.modules, so tools.py can only be imported fresh outside it.
        import subprocess

        repo = Path(__file__).resolve().parent.parent
        code = (
            "import tools\n"
            "names = ('ui_style_set', 'ui_style_current', 'ui_style_list',"
            " 'ui_style_follow_persona', 'ui_style_for_persona')\n"
            "missing = [n for n in names if n not in tools.TOOLS]\n"
            "raise SystemExit(1 if missing else 0)\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", code], cwd=str(repo),
            capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr[-500:])


class WebExportTests(_StateCase):
    def test_payload_shape(self):
        payload = ui_styles.web_payload()
        self.assertEqual(set(payload["styles"]), set(ui_styles.STYLE_ORDER))
        bear = payload["styles"]["bear"]
        self.assertEqual(bear["orb"]["ready"][1], "#ff2a3c")  # calm -> ready
        self.assertIn("--accent", bear["css"])
        self.assertEqual(payload["personaStyles"]["ultron"], "crimson")
        self.assertEqual(payload["state"]["style"], "bear")

    def test_write_web_styles_to_disk(self):
        target = Path(self.tmp.name) / "web" / "ui_styles.js"
        self.assertTrue(_REAL_WRITE_WEB(path=target))
        raw = target.read_text(encoding="utf-8")
        self.assertTrue(raw.startswith("/* Generated by ui_styles.py"))
        payload = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
        self.assertEqual(payload["order"], ui_styles.STYLE_ORDER)


class DesignRegistryTests(_StateCase):
    def test_designs_in_order(self):
        self.assertEqual(ui_styles.DESIGN_ORDER,
                         ["hologram", "angular", "soft", "workbench",
                          "galaxy", "neohead"])
        self.assertEqual(set(ui_styles.DESIGNS), set(ui_styles.DESIGN_ORDER))
        self.assertEqual(ui_styles.DEFAULT_DESIGN, "hologram")

    def test_every_design_is_complete(self):
        corners = {"square", "chamfered", "rounded", "soft"}
        edges = {"hard", "halo", "layered", "flat"}
        buttons = {"square", "chamfered", "rounded", "pill", "flat"}
        rings = {"single", "double", "segmented", "particles"}
        backgrounds = {"grid", "particles", "plain", "nebula"}
        motions = {"calm", "standard", "energetic"}
        css_keys = {"--radius", "--btn-radius", "--btn-clip",
                    "--font-display", "--font-body", "--panel-shadow",
                    "--btn-shadow", "--tracking", "--grid-size",
                    "--bgimg", "--bgsize"}
        for did, design in ui_styles.DESIGNS.items():
            self.assertIn(design["corners"], corners, did)
            self.assertIn(design["edge"], edges, did)
            self.assertIn(design["button"], buttons, did)
            self.assertIn(design["orb_ring"], rings, did)
            self.assertIn(design["background"], backgrounds, did)
            self.assertIn(design["motion"], motions, did)
            self.assertTrue(0 < design["motion_speed"] <= 2, did)
            self.assertEqual(set(design["css"]), css_keys, did)
            self.assertEqual(len(design["font_gui"]), 2, did)
            self.assertTrue(design["label"] and design["blurb"], did)
            self.assertTrue(design["source"], did)

    def test_designs_combine_with_every_colour(self):
        # The two axes are independent: any design over any colour.
        for did in ui_styles.DESIGN_ORDER:
            for sid in ui_styles.STYLE_ORDER:
                self.assertIn(did, ui_styles.DESIGNS)
                self.assertIn(sid, ui_styles.STYLES)

    def test_persona_design_map(self):
        self.assertEqual(ui_styles.PERSONA_DESIGNS, {
            "jarvis": "hologram", "ultron": "angular", "friday": "soft",
            "jocasta": "galaxy", "lilbear": "hologram",
            "edith": "angular", "vision": "workbench", "karen": "hologram",
            "oracle": "workbench", "gecko": "workbench", "veronica": "soft",
            "forge": "angular", "heimdall": "galaxy", "agata": "soft",
            "wren": "soft", "sage": "hologram", "nona": "soft",
            "blip": "soft", "ada": "workbench", "maya": "soft",
            "stark": "hologram", "hitachi": "hologram",
            "sasuke": "hologram"})

    def test_design_aliases(self):
        self.assertEqual(ui_styles.resolve_design("angular tech"), "angular")
        self.assertEqual(ui_styles.resolve_design("Angular"), "angular")
        self.assertEqual(ui_styles.resolve_design("soft orb"), "soft")
        self.assertEqual(ui_styles.resolve_design("neural galaxy"), "galaxy")
        self.assertEqual(ui_styles.resolve_design("workbench"), "workbench")
        self.assertEqual(ui_styles.resolve_design("classic hologram"), "hologram")
        self.assertIsNone(ui_styles.resolve_design("plaid"))
        self.assertIsNone(ui_styles.resolve_design(""))


class DesignSwitchingTests(_StateCase):
    def test_fresh_install_design_is_hologram(self):
        self.assertEqual(ui_styles.current_design(), "hologram")
        self.assertEqual(ui_styles.current()["design_label"], "Classic Hologram")

    def test_persona_switch_applies_colour_and_design(self):
        ui_styles.on_persona_changed("ultron")
        self.assertEqual(ui_styles.current_style(), "crimson")
        self.assertEqual(ui_styles.current_design(), "angular")
        ui_styles.on_persona_changed("friday")
        self.assertEqual(ui_styles.current_design(), "soft")
        ui_styles.on_persona_changed("jocasta")
        self.assertEqual(ui_styles.current_design(), "galaxy")
        ui_styles.on_persona_changed("lilbear")
        self.assertEqual(ui_styles.current_design(), "hologram")

    def test_manual_design_pin_survives_persona_switch(self):
        ui_styles.set_design("workbench")
        ui_styles.on_persona_changed("ultron")
        self.assertEqual(ui_styles.current_style(), "crimson")   # colour followed
        self.assertEqual(ui_styles.current_design(), "workbench")  # design pinned
        ui_styles.follow_persona()
        self.assertEqual(ui_styles.current_design(), "angular")  # unpinned again

    def test_colour_pin_freezes_design_too(self):
        # Manual colour mode: a persona switch changes neither axis.
        ui_styles.set_style("emerald")
        ui_styles.on_persona_changed("ultron")
        self.assertEqual(ui_styles.current_style(), "emerald")
        self.assertEqual(ui_styles.current_design(), "hologram")

    def test_persona_design_override_is_remembered(self):
        self.assertEqual(ui_styles.set_persona_design("friday", "galaxy"), "galaxy")
        self.assertEqual(ui_styles.design_for_persona("friday"), "galaxy")
        ui_styles.on_persona_changed("friday")
        self.assertEqual(ui_styles.current_design(), "galaxy")
        self.assertIsNone(ui_styles.set_persona_design("friday", "plaid"))
        self.assertIsNone(ui_styles.set_persona_design("nobody", "soft"))

    def test_design_state_survives_reload(self):
        ui_styles.set_design("angular")
        raw = json.loads(Path(self.state).read_text(encoding="utf-8"))
        self.assertEqual(raw["design"], "angular")
        self.assertTrue(raw["design_manual"])
        self.assertEqual(ui_styles.current_design(), "angular")
        self.assertIsNone(ui_styles.set_design("plaid"))


class DesignCommandAndToolTests(_StateCase):
    def test_voice_design_phrases(self):
        reply = ui_styles.handle_command("Jarvis, use angular tech design")
        self.assertIn("Angular Tech", reply)
        self.assertEqual(ui_styles.current_design(), "angular")
        reply = ui_styles.handle_command("what design is this")
        self.assertIn("Angular Tech", reply)
        reply = ui_styles.handle_command("list designs")
        self.assertIn("Workbench", reply)
        reply = ui_styles.handle_command("use galaxy style")
        self.assertIn("Galaxy", reply)
        self.assertEqual(ui_styles.current_design(), "galaxy")

    def test_design_phrases_do_not_steal_other_commands(self):
        # Level design is quick_commands' level_handle, which runs first,
        # but the registry itself must not claim these either.
        self.assertIsNone(ui_styles.handle_command("design a food level"))
        self.assertIsNone(ui_styles.handle_command("design a level for candy rush"))
        # "hologram blue" is a colour, not the Classic Hologram design.
        reply = ui_styles.handle_command("use hologram blue style")
        self.assertIn("Classic Cyan", reply)
        self.assertEqual(ui_styles.current_style(), "classic")
        self.assertEqual(ui_styles.current_design(), "hologram")

    def test_design_tools(self):
        out = ui_styles.TOOLS["ui_design_set"](design="soft")
        self.assertIn("Soft Orb", out)
        self.assertEqual(ui_styles.current_design(), "soft")
        out = ui_styles.TOOLS["ui_design_set"]()
        self.assertIn("cycled", out)
        out = ui_styles.TOOLS["ui_design_for_persona"](persona="ultron")
        self.assertIn("Angular Tech", out)
        out = ui_styles.TOOLS["ui_design_for_persona"](persona="friday",
                                                         design="workbench")
        self.assertIn("Workbench", out)
        out = ui_styles.TOOLS["ui_design_set"](design="plaid")
        self.assertIn("don't know", out)
        listing = ui_styles.TOOLS["ui_style_list"]()
        for label in ("Angular Tech", "Soft Orb", "Galaxy"):
            self.assertIn(label, listing)
        # The pinned design is the one current_style's description names.
        self.assertIn("Workbench", ui_styles.TOOLS["ui_style_current"]())

    def test_design_tools_registered_in_tools_py(self):
        import subprocess

        repo = Path(__file__).resolve().parent.parent
        code = (
            "import tools\n"
            "names = ('ui_design_set', 'ui_design_for_persona')\n"
            "missing = [n for n in names if n not in tools.TOOLS]\n"
            "raise SystemExit(1 if missing else 0)\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", code], cwd=str(repo),
            capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr[-500:])


class DesignWebExportTests(_StateCase):
    def test_payload_carries_designs(self):
        payload = ui_styles.web_payload()
        self.assertEqual(set(payload["designs"]), set(ui_styles.DESIGN_ORDER))
        self.assertEqual(payload["designOrder"], ui_styles.DESIGN_ORDER)
        self.assertEqual(payload["personaDesigns"]["ultron"], "angular")
        self.assertEqual(payload["personaDesigns"]["jocasta"], "galaxy")
        self.assertEqual(payload["state"]["design"], "hologram")
        angular = payload["designs"]["angular"]
        self.assertEqual(angular["ring"], "segmented")
        self.assertIn("--btn-clip", angular["css"])
        self.assertIn("polygon", angular["css"]["--btn-clip"])
        self.assertEqual(payload["designs"]["soft"]["ring"], "single")


class HologramRegistryTests(_StateCase):
    def test_seven_holograms_in_order(self):
        # The original seven head faces keep their places; the orb
        # family (2027-01-01) interleaves beside them, Original Jarvis
        # Orb first, Orb Head after them; the hololucent family
        # (Hololucent Head, Hololucent Rings, Hololucent Waves,
        # Hollow Voice) follows, and the Reactor Rings face — Tony's
        # Jarvis as an orb — closes the list.
        self.assertEqual(ui_styles.HOLOGRAM_ORDER,
                         ["orb", "bearface", "classic", "orbgyro",
                          "gyroscope",
                          "orbparticle", "particle", "orbgalaxy", "galaxy",
                          "orbwave", "waveform", "orbglyph", "glyph",
                          "orbglobe", "globe", "orbsaturn", "orbface",
                          "orbhead", "holohead", "holorings", "holowaves",
                          "holovoice", "reactor", "eye"])
        self.assertEqual(set(ui_styles.HOLOGRAMS),
                         set(ui_styles.HOLOGRAM_ORDER))
        # Solo (2027-01-02): the little bear is the face of the Bear
        # Red/Black default look; the Original Jarvis Orb stays a
        # first-class switchable face.
        self.assertEqual(ui_styles.DEFAULT_HOLOGRAM, "bearface")

    def test_every_hologram_is_complete(self):
        cores = {"solid", "nucleus", "galaxy", "particles", "wireframe",
                 "rings", "waves"}
        rings = {"design", "gyroscope", "glyph", "single", "none",
                 "saturn", "reactor"}
        particles = {"none", "halo", "sphere", "field"}
        waveforms = {"bars", "ring", "none"}
        faces = {"orb", "head", "hybrid", "orbhead", "holohead",
                 "holoform", "voice", "bear", "eye"}
        for hid, holo in ui_styles.HOLOGRAMS.items():
            self.assertIn(holo["core"], cores, hid)
            self.assertIn(holo["rings"], rings, hid)
            self.assertIn(holo["particles"], particles, hid)
            self.assertIn(holo["waveform"], waveforms, hid)
            self.assertTrue(0 < holo["spin"] <= 2, hid)
            self.assertTrue(0 <= holo["pulse"] <= 1, hid)
            self.assertTrue(holo["label"] and holo["blurb"], hid)
            self.assertTrue(holo["source"], hid)
            if "face" in holo:
                self.assertIn(holo["face"], faces, hid)

    def test_orb_family_faces(self):
        # The orb family are real faces of their own in the payload:
        # orbs draw as orbs, the hybrid as a face in an orb, the Orb
        # Head as the orb head; the original seven stay head faces.
        payload = ui_styles.web_payload()
        self.assertEqual(payload["holograms"]["orb"]["face"], "orb")
        self.assertEqual(payload["holograms"]["orb"]["label"],
                         "Original Jarvis Orb")
        self.assertEqual(payload["holograms"]["orbface"]["face"],
                         "hybrid")
        self.assertEqual(payload["holograms"]["orbhead"]["face"],
                         "orbhead")
        self.assertEqual(payload["holograms"]["classic"]["face"],
                         "head")
        self.assertEqual(payload["state"]["hologram"], "bearface")

    def test_orb_family_aliases(self):
        self.assertEqual(ui_styles.resolve_hologram("original jarvis orb"),
                         "orb")
        self.assertEqual(ui_styles.resolve_hologram("Original Orb"), "orb")
        self.assertEqual(ui_styles.resolve_hologram("gyro orb"), "orbgyro")
        self.assertEqual(ui_styles.resolve_hologram("particle orb"),
                         "orbparticle")
        self.assertEqual(ui_styles.resolve_hologram("saturn"), "orbsaturn")
        self.assertEqual(ui_styles.resolve_hologram("orb face"), "orbface")
        self.assertEqual(ui_styles.resolve_hologram("orb head"), "orbhead")
        # The original names still resolve to the original entries.
        self.assertEqual(ui_styles.resolve_hologram("classic orb"),
                         "classic")
        self.assertEqual(ui_styles.resolve_hologram("particle sphere"),
                         "particle")

    def test_hololucent_family_faces(self):
        # The hololucent family are real faces of their own in the
        # payload: the head rendered translucent, two abstract forms,
        # and the Hollow Voice with no face at all.
        payload = ui_styles.web_payload()
        self.assertEqual(payload["holograms"]["holohead"]["face"],
                         "holohead")
        self.assertEqual(payload["holograms"]["holohead"]["label"],
                         "Hololucent Head")
        self.assertEqual(payload["holograms"]["holorings"]["face"],
                         "holoform")
        self.assertEqual(payload["holograms"]["holowaves"]["face"],
                         "holoform")
        self.assertEqual(payload["holograms"]["holovoice"]["face"],
                         "voice")
        self.assertEqual(payload["holograms"]["holovoice"]["label"],
                         "Hollow Voice")

    def test_hololucent_aliases(self):
        self.assertEqual(ui_styles.resolve_hologram("hololucent head"),
                         "holohead")
        self.assertEqual(ui_styles.resolve_hologram("translucent head"),
                         "holohead")
        self.assertEqual(ui_styles.resolve_hologram("hololucent rings"),
                         "holorings")
        self.assertEqual(ui_styles.resolve_hologram("hololucent waves"),
                         "holowaves")
        self.assertEqual(ui_styles.resolve_hologram("hollow voice"),
                         "holovoice")
        self.assertEqual(ui_styles.resolve_hologram("voice only"),
                         "holovoice")

    def test_colour_combination_aliases(self):
        # Solo's colour combinations (2027-01-01) resolve by name,
        # and the longer pairing phrases win over the plain hues.
        self.assertEqual(ui_styles.resolve_style("orange and black"),
                         "ember")
        self.assertEqual(ui_styles.resolve_style("purple and black"),
                         "royal")
        self.assertEqual(ui_styles.resolve_style("gold and black"),
                         "gilded")
        self.assertEqual(ui_styles.resolve_style("silver and black"),
                         "silver")
        self.assertEqual(ui_styles.resolve_style("blue and gold"),
                         "bluegold")
        self.assertEqual(ui_styles.resolve_style("teal and gold"),
                         "tealgold")
        self.assertEqual(ui_styles.resolve_style("aurora"), "aurora")
        self.assertEqual(ui_styles.resolve_style("peacock"), "peacock")
        # The plain hues keep their original owners.
        self.assertEqual(ui_styles.resolve_style("orange"), "solar")
        self.assertEqual(ui_styles.resolve_style("purple"), "violet")
        self.assertEqual(ui_styles.resolve_style("gold"), "gold")

    def test_stark_reactor_style_and_aliases(self):
        # Tony's Jarvis colour (2027-01-01): a real style of its own,
        # answering to Tony's name — and the bare "blue" still
        # belongs to Classic Cyan.
        self.assertIn("stark", ui_styles.STYLES)
        self.assertEqual(ui_styles.STYLES["stark"]["label"],
                         "Stark Reactor")
        self.assertEqual(ui_styles.resolve_style("stark"), "stark")
        self.assertEqual(ui_styles.resolve_style("stark reactor"),
                         "stark")
        self.assertEqual(ui_styles.resolve_style("tony jarvis"),
                         "stark")
        self.assertEqual(ui_styles.resolve_style("Tony's Jarvis"),
                         "stark")
        self.assertEqual(ui_styles.resolve_style("tony stark"),
                         "stark")
        self.assertEqual(ui_styles.resolve_style("reactor blue"),
                         "stark")
        self.assertEqual(ui_styles.resolve_style("blue"), "classic")
        payload = ui_styles.web_payload()
        self.assertEqual(payload["styles"]["stark"]["label"],
                         "Stark Reactor")

    def test_reactor_face(self):
        # The Reactor Rings face: an orb face wearing the reactor
        # ring system, in the payload beside every other face.
        payload = ui_styles.web_payload()
        self.assertEqual(payload["holograms"]["reactor"]["face"],
                         "orb")
        self.assertEqual(payload["holograms"]["reactor"]["label"],
                         "Reactor Rings")
        self.assertEqual(payload["holograms"]["reactor"]["rings"],
                         "reactor")
        self.assertEqual(ui_styles.resolve_hologram("reactor"),
                         "reactor")
        self.assertEqual(ui_styles.resolve_hologram("reactor rings"),
                         "reactor")
        self.assertEqual(
            ui_styles.resolve_hologram("stark reactor rings"),
            "reactor")

    def test_persona_voice_genders(self):
        # The Orb Head's gender follows the persona's voice.
        genders = ui_styles.PERSONA_VOICE_GENDERS
        self.assertEqual(genders["jarvis"], "man")
        self.assertEqual(genders["ultron"], "man")
        self.assertEqual(genders["friday"], "woman")
        self.assertEqual(genders["lilbear"], "woman")
        self.assertEqual(genders["jocasta"], "woman")
        self.assertEqual(genders["vision"], "man")
        self.assertTrue(set(genders.values()) <= {"woman", "man"})
        payload = ui_styles.web_payload()
        self.assertEqual(payload["personaVoiceGenders"]["friday"],
                         "woman")
        self.assertEqual(payload["personaVoiceGenders"]["jarvis"],
                         "man")

    def test_holograms_combine_with_every_colour_and_design(self):
        for hid in ui_styles.HOLOGRAM_ORDER:
            for sid in ui_styles.STYLE_ORDER:
                for did in ui_styles.DESIGN_ORDER:
                    self.assertIn(hid, ui_styles.HOLOGRAMS)
                    self.assertIn(sid, ui_styles.STYLES)
                    self.assertIn(did, ui_styles.DESIGNS)

    def test_persona_hologram_map(self):
        self.assertEqual(ui_styles.PERSONA_HOLOGRAMS, {
            "jarvis": "classic", "ultron": "gyroscope",
            "friday": "particle", "jocasta": "galaxy",
            "lilbear": "bearface",
            "edith": "glyph", "vision": "globe", "karen": "waveform",
            "oracle": "gyroscope", "gecko": "classic", "veronica": "waveform",
            "forge": "gyroscope", "heimdall": "globe", "agata": "particle",
            "wren": "waveform", "sage": "classic", "nona": "particle",
            "blip": "particle", "ada": "waveform", "maya": "waveform",
            "stark": "reactor", "hitachi": "eye",
            "sasuke": "orbgalaxy"})

    def test_hologram_aliases(self):
        self.assertEqual(ui_styles.resolve_hologram("gyroscope rings"),
                         "gyroscope")
        self.assertEqual(ui_styles.resolve_hologram("Gyro"), "gyroscope")
        self.assertEqual(ui_styles.resolve_hologram("particle sphere"),
                         "particle")
        self.assertEqual(ui_styles.resolve_hologram("galaxy core"), "galaxy")
        self.assertEqual(ui_styles.resolve_hologram("glyph halo"), "glyph")
        self.assertEqual(ui_styles.resolve_hologram("wireframe globe"),
                         "globe")
        self.assertEqual(ui_styles.resolve_hologram("classic orb"), "classic")
        self.assertIsNone(ui_styles.resolve_hologram("disco ball"))
        self.assertIsNone(ui_styles.resolve_hologram(""))


class HologramSwitchingTests(_StateCase):
    def test_fresh_install_hologram_is_classic(self):
        # Renamed in substance again 2027-01-02: a fresh install
        # opens on the little bear herself — Solo's verdict that her
        # holographic bear "must be IN Jarvis, in the Bear UI" as
        # the face of the Bear Red/Black default look. (2027-01-01
        # it was the Original Jarvis Orb; the orb remains a
        # first-class switchable face, see the registry tests.)
        self.assertEqual(ui_styles.current_hologram(), "bearface")
        self.assertEqual(ui_styles.current()["hologram_label"],
                         "Lilbear Hologram")

    def test_persona_switch_applies_all_three_axes(self):
        ui_styles.on_persona_changed("ultron")
        self.assertEqual(ui_styles.current_hologram(), "gyroscope")
        ui_styles.on_persona_changed("friday")
        self.assertEqual(ui_styles.current_hologram(), "particle")
        ui_styles.on_persona_changed("jocasta")
        self.assertEqual(ui_styles.current_hologram(), "galaxy")
        ui_styles.on_persona_changed("lilbear")
        self.assertEqual(ui_styles.current_hologram(), "bearface")
        ui_styles.on_persona_changed("hitachi")
        self.assertEqual(ui_styles.current_hologram(), "eye")
        ui_styles.on_persona_changed("sasuke")
        self.assertEqual(ui_styles.current_hologram(), "orbgalaxy")

    def test_manual_hologram_pin_survives_persona_switch(self):
        ui_styles.set_hologram("globe")
        ui_styles.on_persona_changed("ultron")
        self.assertEqual(ui_styles.current_style(), "crimson")
        self.assertEqual(ui_styles.current_design(), "angular")
        self.assertEqual(ui_styles.current_hologram(), "globe")  # pinned
        ui_styles.follow_persona()
        self.assertEqual(ui_styles.current_hologram(), "gyroscope")

    def test_colour_pin_freezes_hologram_too(self):
        ui_styles.set_style("emerald")
        ui_styles.on_persona_changed("ultron")
        # Frozen at the fresh-install default: the little bear.
        self.assertEqual(ui_styles.current_hologram(), "bearface")

    def test_persona_hologram_override_is_remembered(self):
        self.assertEqual(
            ui_styles.set_persona_hologram("jarvis", "waveform"), "waveform")
        self.assertEqual(ui_styles.hologram_for_persona("jarvis"), "waveform")
        ui_styles.on_persona_changed("jarvis")
        self.assertEqual(ui_styles.current_hologram(), "waveform")
        self.assertIsNone(ui_styles.set_persona_hologram("jarvis", "disco"))
        self.assertIsNone(ui_styles.set_persona_hologram("nobody", "globe"))

    def test_hologram_state_survives_reload(self):
        ui_styles.set_hologram("glyph")
        raw = json.loads(Path(self.state).read_text(encoding="utf-8"))
        self.assertEqual(raw["hologram"], "glyph")
        self.assertTrue(raw["hologram_manual"])
        self.assertEqual(ui_styles.current_hologram(), "glyph")
        self.assertIsNone(ui_styles.set_hologram("disco ball"))


class HologramCommandAndToolTests(_StateCase):
    def test_voice_hologram_phrases(self):
        reply = ui_styles.handle_command("Jarvis, use galaxy hologram")
        self.assertIn("Galaxy Core", reply)
        self.assertEqual(ui_styles.current_hologram(), "galaxy")
        reply = ui_styles.handle_command("use particle sphere")
        self.assertIn("Particle Sphere", reply)
        self.assertEqual(ui_styles.current_hologram(), "particle")
        reply = ui_styles.handle_command("what hologram is this")
        self.assertIn("Particle Sphere", reply)
        reply = ui_styles.handle_command("list holograms")
        self.assertIn("Wireframe Globe", reply)

    def test_hologram_phrases_do_not_steal_older_ones(self):
        # "classic hologram" is the DESIGN of that name, not the orb.
        reply = ui_styles.handle_command("use classic hologram design")
        self.assertIn("Classic Hologram", reply)
        self.assertEqual(ui_styles.current_design(), "hologram")
        self.assertEqual(ui_styles.current_hologram(), "bearface")
        # "hologram blue" is a colour.
        reply = ui_styles.handle_command("use hologram blue style")
        self.assertIn("Classic Cyan", reply)
        self.assertEqual(ui_styles.current_style(), "classic")
        # "galaxy" alone with "style" is still the Galaxy design.
        reply = ui_styles.handle_command("use galaxy style")
        self.assertIn("Galaxy", reply)
        self.assertEqual(ui_styles.current_design(), "galaxy")
        self.assertEqual(ui_styles.current_hologram(), "bearface")
        # A level-design sentence never touches the hologram. (Whether
        # the design axis claims it is Phase 1 behaviour — in the real
        # pipeline quick_commands' level_handle runs before this module
        # anyway.)
        ui_styles.handle_command("design a galaxy level")
        self.assertEqual(ui_styles.current_hologram(), "bearface")

    def test_stark_reactor_phrases(self):
        # "Tony's Jarvis" said aloud (apostrophe stripped by the
        # phrase normaliser) sets the Stark Reactor colour...
        reply = ui_styles.handle_command("use tony jarvis style")
        self.assertIn("Stark Reactor", reply)
        self.assertEqual(ui_styles.current_style(), "stark")
        # ...the full name with "style" is the colour too, not the
        # face...
        reply = ui_styles.handle_command("use stark reactor style")
        self.assertIn("Stark Reactor", reply)
        self.assertEqual(ui_styles.current_style(), "stark")
        self.assertEqual(ui_styles.current_hologram(), "bearface")
        # ...and the rings said by name set the Reactor Rings face.
        reply = ui_styles.handle_command("use reactor rings")
        self.assertIn("Reactor Rings", reply)
        self.assertEqual(ui_styles.current_hologram(), "reactor")
        reply = ui_styles.handle_command("use reactor rings hologram")
        self.assertIn("Reactor Rings", reply)
        self.assertEqual(ui_styles.current_hologram(), "reactor")

    def test_hologram_tools(self):
        out = ui_styles.TOOLS["ui_hologram_set"](hologram="waveform ring")
        self.assertIn("Waveform Ring", out)
        self.assertEqual(ui_styles.current_hologram(), "waveform")
        out = ui_styles.TOOLS["ui_hologram_set"]()
        self.assertIn("cycled", out)
        out = ui_styles.TOOLS["ui_hologram_for_persona"](persona="friday")
        self.assertIn("Particle Sphere", out)
        out = ui_styles.TOOLS["ui_hologram_for_persona"](
            persona="jarvis", hologram="globe")
        self.assertIn("Wireframe Globe", out)
        out = ui_styles.TOOLS["ui_hologram_set"](hologram="disco ball")
        self.assertIn("don't know", out)
        listing = ui_styles.TOOLS["ui_style_list"]()
        for label in ("Gyroscope Rings", "Glyph Halo", "Galaxy Core"):
            self.assertIn(label, listing)
        # The cycled-to hologram is the one current describes: cycling
        # from Waveform Ring now lands on its orb twin, Glyph Orb
        # (the orb family interleaves the order, 2027-01-01).
        self.assertIn("Glyph Orb", ui_styles.TOOLS["ui_style_current"]())

    def test_hologram_tools_registered_in_tools_py(self):
        import subprocess

        repo = Path(__file__).resolve().parent.parent
        code = (
            "import tools\n"
            "names = ('ui_hologram_set', 'ui_hologram_for_persona')\n"
            "missing = [n for n in names if n not in tools.TOOLS]\n"
            "raise SystemExit(1 if missing else 0)\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", code], cwd=str(repo),
            capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr[-500:])


class HologramWebExportTests(_StateCase):
    def test_payload_carries_holograms(self):
        payload = ui_styles.web_payload()
        self.assertEqual(set(payload["holograms"]),
                         set(ui_styles.HOLOGRAM_ORDER))
        self.assertEqual(payload["hologramOrder"], ui_styles.HOLOGRAM_ORDER)
        self.assertEqual(payload["personaHolograms"]["ultron"], "gyroscope")
        self.assertEqual(payload["personaHolograms"]["jocasta"], "galaxy")
        self.assertEqual(payload["state"]["hologram"], "bearface")
        gyro = payload["holograms"]["gyroscope"]
        self.assertEqual(gyro["rings"], "gyroscope")
        self.assertEqual(gyro["waveform"], "ring")
        self.assertEqual(payload["holograms"]["particle"]["core"],
                         "particles")
        self.assertEqual(payload["holograms"]["globe"]["core"], "wireframe")


class JocastaPersonaTests(unittest.TestCase):
    def test_jocasta_definition_matches_persona_format(self):
        path = (Path(__file__).resolve().parent.parent
                / "personas" / "jocasta.json")
        raw = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(raw["id"], "jocasta")
        self.assertTrue(raw["prompt"].strip())
        self.assertEqual(raw["accent"], "violet")
        self.assertEqual(raw["memory_partition"], "jocasta")
        self.assertTrue(raw["share_memory"])
        self.assertEqual(ui_styles.style_for_persona("jocasta"), "violet")


class NewColourAndDesignTests(_StateCase):
    """The 2027-01-01 additions: four new colourways, the Neo Holo Head
    design, and the flagship fresh-start look. The flagship's colours
    and design stay exactly as Solo approved them (Bear Red/Black x
    Classic Hologram); its face changed at her later verdict the same
    day — the original Jarvis is an ORB — to the Original Jarvis Orb."""

    def test_new_colours_are_real_styles(self):
        for sid in ("magenta", "cobalt", "solar", "glacier"):
            self.assertIn(sid, ui_styles.STYLES)
            self.assertEqual(ui_styles.resolve_style(sid), sid)

    def test_new_colour_aliases(self):
        self.assertEqual(ui_styles.resolve_style("hot pink"), "magenta")
        self.assertEqual(ui_styles.resolve_style("deep blue"), "cobalt")
        self.assertEqual(ui_styles.resolve_style("orange"), "solar")
        self.assertEqual(ui_styles.resolve_style("frost"), "glacier")
        # The old alias still wins for the bare word.
        self.assertEqual(ui_styles.resolve_style("blue"), "classic")

    def test_neohead_design_registered(self):
        self.assertIn("neohead", ui_styles.DESIGNS)
        self.assertEqual(ui_styles.DESIGNS["neohead"]["label"],
                         "Neo Holo Head")
        self.assertEqual(ui_styles.resolve_design("neo holo head"),
                         "neohead")
        self.assertEqual(ui_styles.resolve_design("neo head"), "neohead")

    def test_flagship_defaults_unchanged(self):
        self.assertEqual(ui_styles.DEFAULT_STYLE, "bear")
        self.assertEqual(ui_styles.DEFAULT_DESIGN, "hologram")
        self.assertEqual(ui_styles.DEFAULT_HOLOGRAM, "bearface")
        payload = ui_styles.web_payload()
        self.assertEqual(payload["state"]["style"], "bear")
        self.assertEqual(payload["state"]["design"], "hologram")
        self.assertEqual(payload["state"]["hologram"], "bearface")
        # 21 colours x 6 designs x 24 holograms (7 original head faces
        # + 9 orb faces + the Orb Head + the 4 hololucent entries +
        # the Reactor Rings face + the little bear's own face and
        # Kestrel's eye, 2027-01-02 — all additions, none removed).
        self.assertEqual(len(payload["styles"]), 21)
        self.assertEqual(len(payload["designs"]), 6)
        self.assertEqual(len(payload["holograms"]), 24)

    def test_app_page_loads_and_applies_the_registry(self):
        # The fix for "the app opens in the old look": web/index.html —
        # the page the PC window and phones open — must load the
        # registry file and really define the apply path the switcher
        # calls (loadUiStyles used to be a dead, undefined call).
        html = (Path(__file__).resolve().parent.parent
                / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<script src="ui_styles.js"></script>', html)
        self.assertIn("function loadUiStyles()", html)
        self.assertIn("function applyUiLook()", html)
        self.assertIn("UI_FLAGSHIP", html)
        # The look selects must be filled from the API's "id" fields
        # mapped to option "value" — unmapped, every option's value was
        # "undefined", the selects read back "" and Switch look posted
        # an empty name, so no face could ever be applied in-app.
        self.assertIn("look.styles.map(s => ({ value: s.id", html)
        self.assertIn("look.holograms.map(s => ({ value: s.id", html)


if __name__ == "__main__":
    unittest.main()
