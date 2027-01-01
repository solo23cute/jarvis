"""Tests for the Bold & Creative response style and the open-source
ecosystem catalog (open_source_ecosystem.py + the style layer in
personas.py).

Solo settled the style question on 2026-12-31: the old one-word name for
the ask is removed from the codebase, and the style itself is in —
Bold & Creative: bold, playful, creative, free-talking, talks to her in
basically any kind of way, full of personality — with every safety rule
unchanged. These tests pin both halves of that ruling: the style is
really there and selectable, and no style loosens any rule.

State is isolated with JARVIS_PERSONA_STATE / JARVIS_PERSONA_DIR /
JARVIS_ASSISTANT_DIR pointing into a temp folder. No model, no network.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_TMP = tempfile.mkdtemp(prefix="jarvis-style-test-")
os.environ["JARVIS_PERSONA_STATE"] = str(Path(_TMP) / "persona_state.json")
os.environ["JARVIS_PERSONA_DIR"] = str(Path(_TMP) / "persona_defs")
os.environ["JARVIS_ASSISTANT_DIR"] = _TMP

import brain  # noqa: E402
import open_source_ecosystem  # noqa: E402
import personas  # noqa: E402
import tools  # noqa: E402

# The removed word, built in pieces so this file stays clean of it too.
_REMOVED = "uncen" + "sored"


class CatalogTests(unittest.TestCase):
    def test_catalog_mentions_major_open_projects(self):
        result = open_source_ecosystem.open_source_ai_ecosystem()
        for name in ("OpenHoof", "Ship-Systems/Jarvis", "Jarvis Workshop",
                     "OpenJarvis", "Open.Jarvis", "PersonalJarvis"):
            with self.subTest(project=name):
                self.assertIn(name, result)

    def test_catalog_has_no_removed_word(self):
        result = open_source_ecosystem.open_source_ai_ecosystem()
        self.assertNotIn(_REMOVED, result.lower())


class PolicyTests(unittest.TestCase):
    def test_policy_keeps_freedom_and_execution_boundaries(self):
        result = open_source_ecosystem.creative_style_policy()
        self.assertIn("Bold & Creative", result)
        self.assertIn("adult fictional themes", result)
        self.assertIn("dark humor", result)
        self.assertIn("authorized security education", result)
        self.assertIn("real-world harm", result)
        self.assertIn("user approval", result)
        self.assertIn("does not change any safety limit", result)


class StyleRegistryTests(unittest.TestCase):
    def test_bold_creative_style_exists_with_solo_wording(self):
        style = personas.get_response_style("bold_creative")
        self.assertIsNotNone(style)
        self.assertEqual(style["name"], "Bold & Creative")
        self.assertIn("any kind of way", style["prompt"])
        self.assertIn("never changes what you are allowed to do",
                      style["prompt"])

    def test_standard_style_adds_no_text(self):
        style = personas.get_response_style("standard")
        self.assertEqual(style["prompt"], "")

    def test_no_removed_word_in_styles_or_brain_prompt(self):
        for style in personas.RESPONSE_STYLES.values():
            self.assertNotIn(_REMOVED, style["prompt"].lower())
            self.assertNotIn(_REMOVED, style["tagline"].lower())
        self.assertNotIn(_REMOVED, brain.PERSONA.lower())
        self.assertIn("Bold & Creative", brain.PERSONA)


class StyleSelectionTests(unittest.TestCase):
    def setUp(self):
        state = Path(os.environ["JARVIS_PERSONA_STATE"])
        if state.exists():
            state.unlink()

    def test_jarvis_defaults_to_bold_creative(self):
        persona = personas.get_persona("jarvis")
        self.assertEqual(persona["response_style"], "bold_creative")
        self.assertEqual(personas.active_response_style()["id"],
                         "bold_creative")
        prompt = personas.system_prompt("jarvis")
        self.assertIn("Bold & Creative", prompt)
        # The invariant still rides along, after the style text.
        self.assertIn(personas.SAFETY_INVARIANT, prompt)
        self.assertLess(prompt.index("Bold & Creative"),
                        prompt.index("Persona rules that never change"))

    def test_switch_to_standard_and_back(self):
        reply = personas.change_response_style("standard")
        self.assertIn("Standard", reply)
        prompt = personas.system_prompt("jarvis")
        self.assertNotIn("Response style — Bold & Creative", prompt)
        self.assertIn(personas.SAFETY_INVARIANT, prompt)
        reply = personas.change_response_style("bold_creative")
        self.assertIn("Bold & Creative", reply)
        self.assertIn("Response style — Bold & Creative",
                      personas.system_prompt("jarvis"))

    def test_unknown_style_keeps_current(self):
        personas.change_response_style("standard")
        reply = personas.change_response_style("sparkly")
        self.assertIn("do not know a response style", reply)
        self.assertEqual(personas.active_response_style()["id"], "standard")

    def test_persona_switch_preserves_style_choice(self):
        personas.change_response_style("standard")
        personas.switch_persona("ultron")
        self.assertEqual(personas.active_response_style()["id"], "standard")
        personas.switch_persona("jarvis")

    def test_voice_commands_switch_styles(self):
        reply = personas.handle_command("Bold and Creative mode")
        self.assertIsNotNone(reply)
        self.assertIn("Bold & Creative", reply)
        reply = personas.handle_command("standard style")
        self.assertIsNotNone(reply)
        self.assertIn("Standard", reply)
        reply = personas.handle_command("which style")
        self.assertIsNotNone(reply)
        self.assertIn("Bold & Creative", reply)

    def test_persona_info_reports_style(self):
        personas.change_response_style("bold_creative")
        info = personas.persona_info("jarvis")
        self.assertIn("Response style: Bold & Creative", info)


class ToolRegistrationTests(unittest.TestCase):
    def test_tools_registered(self):
        self.assertIn("open_source_ai_ecosystem", tools.TOOLS)
        self.assertIn("creative_style_policy", tools.TOOLS)
        self.assertIn("set_response_style", tools.TOOLS)
        self.assertIn("list_response_styles", tools.TOOLS)
        self.assertNotIn(_REMOVED + "_ai_ecosystem", tools.TOOLS)
        self.assertNotIn("creative_" + "freedom_policy", tools.TOOLS)


if __name__ == "__main__":
    unittest.main()
