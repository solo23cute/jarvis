"""Item B: the switcher — one panel state for persona / brain / shelf /
look, and setters that actually apply. State isolated in a temp folder."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_TMP = tempfile.mkdtemp(prefix="jarvis-switcher-test-")
os.environ["JARVIS_BRAIN_CHOICE"] = str(Path(_TMP) / "brain_choice.json")
os.environ["JARVIS_MODEL_PICKER"] = str(Path(_TMP) / "model_picker.json")
os.environ["JARVIS_PERSONA_STATE"] = str(Path(_TMP) / "persona_state.json")
os.environ["JARVIS_ASSISTANT_DIR"] = _TMP

_SAVED_ENV = {}


def setUpModule():
    # Module-run time, not import time (the test_research_personas.py
    # pattern): discover imports every suite first, and other suites
    # point JARVIS_PERSONA_DIR at scratch folders. The panel must list
    # the shipped roster, so clear that variable for this suite's run,
    # re-assert this suite's own state files, and restore afterwards.
    for key in ("JARVIS_PERSONA_DIR", "JARVIS_PERSONA_STATE",
                "JARVIS_BRAIN_CHOICE", "JARVIS_MODEL_PICKER",
                "JARVIS_ASSISTANT_DIR"):
        _SAVED_ENV[key] = os.environ.get(key)
    os.environ.pop("JARVIS_PERSONA_DIR", None)
    os.environ["JARVIS_PERSONA_STATE"] = str(Path(_TMP) / "persona_state.json")
    os.environ["JARVIS_BRAIN_CHOICE"] = str(Path(_TMP) / "brain_choice.json")
    os.environ["JARVIS_MODEL_PICKER"] = str(Path(_TMP) / "model_picker.json")
    os.environ["JARVIS_ASSISTANT_DIR"] = _TMP


def tearDownModule():
    for key, value in _SAVED_ENV.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value

import switcher  # noqa: E402


class SwitcherPanelTest(unittest.TestCase):
    def test_panel_state_shape_and_roster(self):
        state = switcher.panel_state()
        for key in ("persona", "brain", "shelf", "look", "specialists", "named_agents"):
            self.assertIn(key, state)
        ids = [p["id"] for p in state["persona"]["list"]]
        # the complete roster is in the panel (built-ins + all file personas)
        for pid in ("jarvis", "ultron", "friday", "lilbear", "blip", "ada", "maya", "wren"):
            self.assertIn(pid, ids)
        self.assertGreaterEqual(len(ids), 20)
        # brains: the own brain is a first-class choice; the desktop shelf exists
        self.assertIn("own", [c["id"] for c in state["brain"]["choices"]])
        self.assertIn("coder-bear-7b", [e["id"] for e in state["shelf"]["desktop"]])
        self.assertEqual(len(state["shelf"]["phone"]), 5)

    def test_set_brain_own_picker_builtin(self):
        message = switcher.set_brain("", "own")
        self.assertIsInstance(message, str)
        self.assertEqual(switcher.brain_choice("")["choice"], "own")
        self.assertFalse(switcher.chat_directive("")["skip_own"])
        switcher.set_brain("", "builtin")
        self.assertEqual(switcher.brain_choice("")["choice"], "builtin")
        self.assertTrue(switcher.chat_directive("")["skip_own"])
        switcher.set_brain("", "picker")
        self.assertEqual(switcher.brain_choice("")["choice"], "picker")
        self.assertTrue(switcher.chat_directive("")["skip_own"])
        switcher.set_brain("", "own")

    def test_set_persona_and_look_apply(self):
        message = switcher.set_persona("blip")
        self.assertIn("Blip", message)
        self.assertEqual(switcher.panel_state()["persona"]["active"], "blip")
        message = switcher.set_look("hologram", "particle")
        self.assertIn("Hologram", message)
        switcher.set_persona("jarvis")
        self.assertEqual(switcher.panel_state()["persona"]["active"], "jarvis")

    def test_apply_action_round_trip(self):
        ok, message = switcher.apply_action({"action": "persona", "persona": "ada"})
        self.assertTrue(ok, message)
        self.assertEqual(switcher.panel_state()["persona"]["active"], "ada")
        ok, message = switcher.apply_action({"action": "brain", "choice": "own"})
        self.assertTrue(ok, message)
        ok, _ = switcher.apply_action({"action": "nonsense"})
        self.assertFalse(ok)
        switcher.apply_action({"action": "persona", "persona": "jarvis"})


if __name__ == "__main__":
    unittest.main()
