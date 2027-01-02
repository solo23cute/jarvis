"""Items E + F: the desktop brain shelf and the complete persona roster.

E: the desktop shelf lists real GGUF brains sized for a 6 GB VRAM PC,
    the phone catalog stays exactly the 5 phone brains, and every
    persona can pair with any brain while keeping its own memory.
F: the registry loads EVERY file persona (incl. Blip, Ada, Maya), each
    with its own memory partition, voice preset and delivery entry, and
    the switcher panel can switch to a sample of the new personas.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_TMP = tempfile.mkdtemp(prefix="jarvis-roster-test-")
os.environ["JARVIS_BRAIN_CHOICE"] = str(Path(_TMP) / "brain_choice.json")
os.environ["JARVIS_MODEL_PICKER"] = str(Path(_TMP) / "model_picker.json")
os.environ["JARVIS_PERSONA_STATE"] = str(Path(_TMP) / "persona_state.json")
os.environ["JARVIS_ASSISTANT_DIR"] = _TMP
# NOTE: JARVIS_PERSONA_DIR is deliberately NOT set — the roster test must
# see the repo's bundled personas/ folder, the way the shipped app does.

_SAVED_ENV = {}


def setUpModule():
    # Set at module-run time, NOT import time: unittest discover imports
    # every test module before running any of them, and test_personas.py
    # / test_creative_style.py point JARVIS_PERSONA_DIR at their own
    # scratch folders at import time. This suite's whole point is the
    # shipped roster, so it clears that variable for its own run and
    # restores it afterwards (the test_research_personas.py pattern).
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

import brain_shelf  # noqa: E402
import personas  # noqa: E402
import voice  # noqa: E402
import voice_delivery  # noqa: E402

EXPECTED = {"jarvis", "ultron", "friday", "lilbear",          # built in
            "jocasta", "edith", "vision", "karen", "oracle", "gecko",
            "veronica", "forge", "heimdall", "agata", "wren", "sage",
            "nona",                                            # found roster
            "blip",                                            # 2027-01-01 ask
            "ada", "maya",                                     # the sweep
            "stark",                                           # 2027-01-01 ask
            "hitachi", "sasuke"}                               # 2027-01-02 ask


class RosterTest(unittest.TestCase):
    def test_complete_roster_loads(self):
        allp = personas.all_personas()
        self.assertEqual(set(allp), EXPECTED)
        self.assertEqual(len(allp), 23)

    def test_every_persona_has_own_memory_and_voice(self):
        for pid, persona in personas.all_personas().items():
            self.assertTrue(persona.get("memory_partition"), pid)
            style = persona.get("voice_style") or pid
            self.assertIn(style, voice.VOICE_STYLES, pid)
            # Delivery defaults are keyed by PERSONA ID — that is the
            # contract voice_delivery.get_delivery() looks up at speech
            # time — so every persona must own an entry under its id.
            self.assertIn(pid, voice_delivery.DEFAULT_DELIVERY, pid)

    def test_safety_invariant_on_every_persona(self):
        for pid in EXPECTED:
            prompt = personas.system_prompt(pid)
            self.assertIn("Persona rules that never change", prompt, pid)

    def test_switching_to_new_personas(self):
        import switcher
        for pid in ("blip", "ada", "maya", "stark"):
            message = switcher.set_persona(pid)
            self.assertIn(personas.get_persona(pid)["name"], message)
            self.assertEqual(personas.active_persona_id(), pid)
        switcher.set_persona("jarvis")


class StarkTest(unittest.TestCase):
    """Stark (2027-01-01, Solo's ask): Tony as a switchable brain who
    talks like Stark — his own persona file, voice, delivery entry,
    aliases, and the reactor look pairing in ui_styles."""

    def test_stark_loads_with_inventor_character(self):
        stark = personas.get_persona("stark")
        self.assertIsNotNone(stark)
        self.assertEqual(stark["name"], "Stark")
        self.assertEqual(stark["memory_partition"], "stark")
        self.assertEqual(stark["voice_style"], "stark")
        self.assertIn("boss", stark["prompt"])
        self.assertIn("inventor", stark["prompt"].lower())

    def test_stark_aliases(self):
        for alias in ("stark", "tony", "tony stark", "inventor",
                      "the inventor"):
            self.assertEqual(personas.get_persona(alias)["id"], "stark",
                             alias)

    def test_stark_voice_and_delivery(self):
        self.assertIn("stark", voice.VOICE_STYLES)
        self.assertEqual(voice.VOICE_STYLES["stark"]["label"],
                         "Stark Quick")
        self.assertIn("stark", voice_delivery.DEFAULT_DELIVERY)
        self.assertEqual(
            voice_delivery.DEFAULT_DELIVERY["stark"]["emotion"], "dry")

    def test_stark_reactor_look_pairing(self):
        # The pairing contract every file persona is held to (the
        # test_research_personas pattern): the persona's declared
        # accent/design/hologram in its JSON ARE its entries in the
        # ui_styles persona maps — and Stark's declared look is the
        # reactor pairing Solo asked for.
        import ui_styles
        stark = personas.get_persona("stark")
        self.assertEqual(stark["accent"], "stark")
        self.assertEqual(stark["design"], "hologram")
        self.assertEqual(stark["hologram"], "reactor")
        self.assertEqual(ui_styles.PERSONA_STYLES["stark"],
                         stark["accent"])
        self.assertEqual(ui_styles.PERSONA_DESIGNS["stark"],
                         stark["design"])
        self.assertEqual(ui_styles.PERSONA_HOLOGRAMS["stark"],
                         stark["hologram"])
        self.assertEqual(ui_styles.PERSONA_VOICE_GENDERS["stark"], "man")


class DesktopShelfTest(unittest.TestCase):
    def test_phone_catalog_unchanged_desktop_added(self):
        self.assertEqual(len(brain_shelf.catalog()), 5)
        desktop = brain_shelf.desktop_catalog()
        self.assertGreaterEqual(len(desktop), 6)
        ids = [e["id"] for e in desktop]
        self.assertIn("coder-bear-7b", ids)
        for entry in desktop:
            self.assertIn("/", entry["repo"], entry["id"])
            self.assertTrue(entry["filename"].endswith(".gguf"), entry["id"])
            url = brain_shelf.download_url(entry)
            self.assertTrue(url.startswith("https://huggingface.co/"), entry["id"])

    def test_fits_desktop_uses_vram_budget(self):
        # fits_desktop speaks the fits_phone contract: the strings
        # "fits" / "tight", never a bare boolean.
        for entry in brain_shelf.desktop_catalog():
            fits = brain_shelf.fits_desktop(entry)
            if entry["size_gb"] <= 5.1:
                self.assertEqual(fits, "fits", entry["id"])
            if entry["size_gb"] > 6.0:
                self.assertEqual(fits, "tight", entry["id"])

    def test_desktop_download_lands_in_own_brain_folder(self):
        import model_profiles
        entry = brain_shelf.desktop_catalog()[0]
        target = brain_shelf.desktop_local_path(entry)
        self.assertEqual(target.parent, model_profiles.MODEL_DIR)


if __name__ == "__main__":
    unittest.main()
