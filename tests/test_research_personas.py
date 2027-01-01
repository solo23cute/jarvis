"""Tests for the research personas: Wren, Sage and Nona.

Covers the three original personas added 2026-12-31 from the
Jarvis-others sweep (top-5 #4): their JSON definitions in the repo's
personas/ folder load through the normal registry, their aliases
resolve ("become the Reader"), their voice styles exist in the real
voice module, their UI-style defaults are registered, each carries
its own memory partition, and their character rules hold in the
assembled prompt (Sage never answers for Solo; Nona is company, not
a clinician; the safety invariant rides along as always).

State is isolated: the repo's personas/ files are copied into a
private temp definitions dir (the shipped files are what is tested,
but the repo folder itself never sits in JARVIS_PERSONA_DIR — other
suites treat the definitions dir as scratch space and clear it) and
JARVIS_PERSONA_STATE points into a temp folder. No model, no network.
"""
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_REPO = Path(__file__).resolve().parents[1]
_TMP = tempfile.mkdtemp(prefix="jarvis-research-personas-")
_SAVED_ENV = {}


def setUpModule():
    # Set at module-run time, NOT import time: unittest discover imports
    # every test module before running any of them, and test_personas.py
    # keeps its own isolation in these same variables. Save/restore
    # keeps both suites honest. The definitions dir is a private COPY
    # of the repo personas — the repo folder itself must never sit in
    # JARVIS_PERSONA_DIR while another suite can clear that dir.
    for key in ("JARVIS_PERSONA_DIR", "JARVIS_PERSONA_STATE"):
        _SAVED_ENV[key] = os.environ.get(key)
    defs = Path(_TMP) / "persona_defs"
    defs.mkdir(parents=True, exist_ok=True)
    for path in sorted((_REPO / "personas").glob("*.json")):
        shutil.copyfile(path, defs / path.name)
    os.environ["JARVIS_PERSONA_DIR"] = str(defs)
    os.environ["JARVIS_PERSONA_STATE"] = str(Path(_TMP) / "persona_state.json")


def tearDownModule():
    for key, value in _SAVED_ENV.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value


import personas  # noqa: E402
import ui_styles  # noqa: E402
import voice  # noqa: E402


class _FakeModules:
    """Fake voice/deep_thought so switching applies settings in-memory."""

    def __enter__(self):
        self.saved = {name: sys.modules.get(name)
                      for name in ("voice", "deep_thought")}
        fake_voice = types.ModuleType("voice")
        fake_voice.VOICE_STYLES = {
            pid: {"label": pid} for pid in
            ("normal", "wren", "sage", "nona", "ultron", "friday")}
        fake_voice.set_voice_style = lambda name: name
        sys.modules["voice"] = fake_voice
        deep = types.ModuleType("deep_thought")
        deep.set_mode = lambda on, name="": on
        sys.modules["deep_thought"] = deep
        return self

    def __exit__(self, *_exc):
        for name, module in self.saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module


class DefinitionTests(unittest.TestCase):
    def test_files_exist_and_parse(self):
        for pid in ("wren", "sage", "nona"):
            raw = json.loads((_REPO / "personas" / ("%s.json" % pid))
                             .read_text(encoding="utf-8"))
            self.assertEqual(raw["id"], pid)
            self.assertTrue(raw["prompt"].strip())
            self.assertEqual(raw["memory_partition"], pid)
            self.assertTrue(raw["share_memory"])

    def test_registry_loads_all_three(self):
        registry = personas.all_personas()
        for pid in ("wren", "sage", "nona"):
            self.assertIn(pid, registry)
            self.assertEqual(registry[pid]["source"],
                             "file:%s.json" % pid)

    def test_aliases_resolve(self):
        self.assertEqual(personas.get_persona("narrator")["id"], "wren")
        self.assertEqual(personas.get_persona("the storyteller")["id"], "wren")
        self.assertEqual(personas.get_persona("reader")["id"], "sage")
        self.assertEqual(personas.get_persona("the reader")["id"], "sage")
        self.assertEqual(personas.get_persona("care-keeper")["id"], "nona")
        self.assertEqual(personas.get_persona("the care-keeper")["id"], "nona")

    def test_voice_styles_exist_in_real_voice_module(self):
        for pid in ("wren", "sage", "nona"):
            persona = personas.get_persona(pid)
            self.assertIn(persona["voice_style"], voice.VOICE_STYLES)
        # Sage is the slowest voice on the roster: she reads tests aloud.
        rates = {pid: voice.VOICE_STYLES[pid]["rate"]
                 for pid in ("wren", "sage", "nona")}
        self.assertLess(rates["sage"], rates["wren"])
        self.assertLess(rates["sage"], rates["nona"])

    def test_ui_style_defaults_registered(self):
        for pid in ("wren", "sage", "nona"):
            persona = personas.get_persona(pid)
            self.assertEqual(ui_styles.PERSONA_STYLES[pid], persona["accent"])
            self.assertEqual(ui_styles.PERSONA_DESIGNS[pid], persona["design"])
            self.assertEqual(ui_styles.PERSONA_HOLOGRAMS[pid],
                             persona["hologram"])


class CharacterTests(unittest.TestCase):
    def test_sage_never_answers_for_solo(self):
        prompt = personas.get_persona("sage")["prompt"]
        self.assertIn("NEVER answer for her", prompt)
        self.assertIn("one piece at a time", prompt)

    def test_nona_is_company_not_a_clinician(self):
        prompt = personas.get_persona("nona")["prompt"]
        self.assertIn("never diagnose", prompt)
        self.assertIn("reminders", prompt)

    def test_wren_reads_chapter_by_chapter(self):
        prompt = personas.get_persona("wren")["prompt"]
        self.assertIn("chapter by chapter", prompt)
        self.assertIn("StoryVerse", prompt)

    def test_system_prompt_carries_safety_invariant(self):
        for pid in ("wren", "sage", "nona"):
            prompt = personas.system_prompt(pid)
            self.assertIn(personas.SAFETY_INVARIANT, prompt)
            self.assertIn("thatladybears made me", prompt)

    def test_each_has_own_memory_partition(self):
        partitions = {personas.get_persona(pid)["memory_partition"]
                      for pid in ("wren", "sage", "nona")}
        self.assertEqual(partitions, {"wren", "sage", "nona"})


class SwitchTests(unittest.TestCase):
    def test_become_the_reader_by_voice_command(self):
        with _FakeModules():
            reply = personas.handle_command("become the reader")
            self.assertIn("Sage", reply)
            self.assertEqual(personas.active_persona_id(), "sage")
            reply = personas.handle_command("become the narrator")
            self.assertIn("Wren", reply)
            self.assertEqual(personas.active_persona_id(), "wren")
            reply = personas.handle_command("become the care-keeper")
            self.assertIn("Nona", reply)
            self.assertEqual(personas.active_persona_id(), "nona")
            personas.handle_command("back to jarvis")


if __name__ == "__main__":
    unittest.main()
