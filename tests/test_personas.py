"""Tests for the persona system: personas.py.

Covers the registry (Jarvis / Ultron / Friday built in, Lilbear listed as
the second brain), switching + persistence in ~/.jarvis state, the
deterministic voice commands ("become Ultron", "back to Jarvis"), file-
defined personas, voice / Deep Thought / model application (with small
fakes in sys.modules, restored afterwards), prompt assembly including
the never-changing safety invariant, and the Lilbear delegation.

State is isolated with JARVIS_PERSONA_STATE / JARVIS_PERSONA_DIR /
JARVIS_SECOND_BRAIN pointing into a temp folder. No model, no network.
"""
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_TMP = tempfile.mkdtemp(prefix="jarvis-personas-test-")
os.environ["JARVIS_PERSONA_STATE"] = str(Path(_TMP) / "persona_state.json")
os.environ["JARVIS_PERSONA_DIR"] = str(Path(_TMP) / "persona_defs")
os.environ["JARVIS_SECOND_BRAIN"] = str(Path(_TMP) / "second_brain.json")
os.environ["JARVIS_ASSISTANT_DIR"] = _TMP

import personas  # noqa: E402


class _FakeModules:
    """Install fake voice / deep_thought / model_profiles modules, then restore."""

    def __enter__(self):
        self.saved = {name: sys.modules.get(name)
                      for name in ("voice", "deep_thought", "model_profiles")}
        self.voice_calls = []
        voice = types.ModuleType("voice")
        voice.VOICE_STYLES = {"normal": {"label": "Bear Jarvis"},
                              "ultron": {"label": "Ultron Deep"},
                              "friday": {"label": "Friday Warm"},
                              "lilbear": {"label": "Lilbear Playful"}}

        def set_voice_style(name):
            self.voice_calls.append(name)
            return voice.VOICE_STYLES[name]["label"]
        voice.set_voice_style = set_voice_style
        sys.modules["voice"] = voice

        self.deep_calls = []
        deep = types.ModuleType("deep_thought")

        def set_mode(on, brain_name=""):
            self.deep_calls.append((bool(on), brain_name))
            return on
        deep.set_mode = set_mode
        sys.modules["deep_thought"] = deep

        self.model_calls = []
        profiles = types.ModuleType("model_profiles")

        def select_local_model(backend="ollama", model="", model_path=""):
            self.model_calls.append((backend, model))
            if model == "installed-7b":
                return "Jarvis switched this running session to installed Ollama model 'installed-7b'."
            return "Cannot switch: '%s' is not installed locally. No download was attempted." % model
        profiles.select_local_model = select_local_model
        sys.modules["model_profiles"] = profiles
        return self

    def __exit__(self, *exc):
        for name, module in self.saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module
        return False


class PersonaTestCase(unittest.TestCase):
    def setUp(self):
        state = Path(os.environ["JARVIS_PERSONA_STATE"])
        if state.exists():
            state.unlink()
        defs = Path(os.environ["JARVIS_PERSONA_DIR"])
        if defs.exists():
            for f in defs.glob("*.json"):
                f.unlink()


class RegistryTests(PersonaTestCase):
    def test_builtins_present(self):
        registry = personas.all_personas()
        for pid in ("jarvis", "ultron", "friday", "lilbear"):
            self.assertIn(pid, registry)

    def test_default_persona_is_jarvis(self):
        self.assertEqual(personas.active_persona_id(), "jarvis")
        self.assertEqual(personas.active_persona()["name"], "Jarvis")

    def test_ultron_is_a_full_persona_not_a_skin(self):
        ultron = personas.get_persona("ultron")
        self.assertEqual(ultron["memory_partition"], "ultron")
        self.assertTrue(ultron["share_memory"])
        self.assertTrue(ultron["deep_thought"])
        self.assertEqual(ultron["voice_style"], "ultron")
        self.assertIn("theatrical", ultron["prompt"].lower())
        # Theatrical, but the prompt itself pins the safety line.
        self.assertIn("never pretend the persona removes any limit",
                      ultron["prompt"])

    def test_friday_present_with_own_settings(self):
        friday = personas.get_persona("friday")
        self.assertEqual(friday["memory_partition"], "friday")
        self.assertEqual(friday["voice_style"], "friday")
        self.assertFalse(friday["deep_thought"])

    def test_aliases_resolve(self):
        self.assertEqual(personas.get_persona("the villain")["id"], "ultron")
        self.assertEqual(personas.get_persona("F R I D A Y")["id"], "friday")
        self.assertIsNone(personas.get_persona("nobody"))


class SwitchTests(PersonaTestCase):
    def test_switch_to_ultron_persists_and_applies_settings(self):
        with _FakeModules() as fake:
            reply = personas.switch_persona("ultron")
        self.assertIn("Ultron awakens", reply)
        self.assertIn("Ultron Deep", reply)
        self.assertEqual(fake.voice_calls, ["ultron"])
        self.assertEqual(fake.deep_calls, [(True, "ultron")])
        self.assertEqual(personas.active_persona_id(), "ultron")
        saved = json.loads(Path(os.environ["JARVIS_PERSONA_STATE"]).read_text())
        self.assertEqual(saved["active"], "ultron")

    def test_switch_back_to_jarvis(self):
        with _FakeModules():
            personas.switch_persona("ultron")
            reply = personas.switch_persona("jarvis")
        self.assertIn("Jarvis", reply)
        self.assertEqual(personas.active_persona_id(), "jarvis")

    def test_unknown_persona_keeps_current(self):
        with _FakeModules():
            reply = personas.switch_persona("nobody")
        self.assertIn("do not know a persona", reply)
        self.assertEqual(personas.active_persona_id(), "jarvis")

    def test_cycle_skips_lilbear(self):
        with _FakeModules():
            personas.switch_persona("")
            first = personas.active_persona_id()
            personas.switch_persona("")
            second = personas.active_persona_id()
        self.assertNotEqual(first, "lilbear")
        self.assertNotEqual(second, "lilbear")
        self.assertNotEqual(first, second)

    def test_model_applied_only_when_installed(self):
        defs = Path(os.environ["JARVIS_PERSONA_DIR"])
        defs.mkdir(parents=True, exist_ok=True)
        (defs / "sage.json").write_text(json.dumps({
            "id": "sage", "name": "Sage", "prompt": "You are Sage, a calm thinker.",
            "model": "installed-7b"}))
        (defs / "dreamer.json").write_text(json.dumps({
            "id": "dreamer", "name": "Dreamer", "prompt": "You are Dreamer.",
            "model": "not-downloaded-99b"}))
        with _FakeModules() as fake:
            reply_ok = personas.switch_persona("sage")
            reply_bad = personas.switch_persona("dreamer")
        self.assertIn("installed-7b", reply_ok)
        self.assertIn("not installed", reply_bad)
        self.assertEqual(personas.active_persona_id(), "dreamer")
        self.assertEqual(fake.model_calls,
                         [("ollama", "installed-7b"), ("ollama", "not-downloaded-99b")])


class VoiceCommandTests(PersonaTestCase):
    def test_become_ultron(self):
        with _FakeModules():
            reply = personas.handle_command("Become Ultron")
        self.assertIn("Ultron", reply)
        self.assertEqual(personas.active_persona_id(), "ultron")

    def test_ultron_mode(self):
        with _FakeModules():
            personas.handle_command("ultron mode")
        self.assertEqual(personas.active_persona_id(), "ultron")

    def test_switch_to_friday(self):
        with _FakeModules():
            personas.handle_command("Jarvis, switch to Friday")
        self.assertEqual(personas.active_persona_id(), "friday")

    def test_back_to_jarvis(self):
        with _FakeModules():
            personas.switch_persona("ultron")
            personas.handle_command("back to jarvis")
        self.assertEqual(personas.active_persona_id(), "jarvis")

    def test_which_and_list(self):
        self.assertIn("Jarvis", personas.handle_command("which persona are you"))
        listing = personas.handle_command("list personas")
        self.assertIn("Ultron", listing)
        self.assertIn("Friday", listing)

    def test_non_switch_text_returns_none(self):
        self.assertIsNone(personas.handle_command("what time is it"))
        self.assertIsNone(personas.handle_command("be happy"))
        self.assertIsNone(personas.handle_command("tell me a story"))
        self.assertIsNone(personas.handle_command(""))


class FilePersonaTests(PersonaTestCase):
    def _write(self, name, data):
        defs = Path(os.environ["JARVIS_PERSONA_DIR"])
        defs.mkdir(parents=True, exist_ok=True)
        (defs / name).write_text(data if isinstance(data, str) else json.dumps(data))

    def test_file_persona_joins_registry(self):
        self._write("coach.json", {"id": "coach", "name": "Coach",
                                   "prompt": "You are Coach, a kind motivator.",
                                   "voice_style": "friday", "share_memory": False})
        coach = personas.get_persona("coach")
        self.assertIsNotNone(coach)
        self.assertEqual(coach["memory_partition"], "coach")
        self.assertFalse(coach["share_memory"])
        self.assertTrue(coach["source"].startswith("file:"))
        with _FakeModules():
            personas.switch_persona("coach")
        self.assertEqual(personas.active_persona_id(), "coach")

    def test_broken_and_incomplete_files_ignored(self):
        self._write("broken.json", "{not json")
        self._write("empty.json", {"id": "ghost"})  # no prompt -> unusable
        registry = personas.all_personas()
        self.assertNotIn("ghost", registry)
        self.assertIn("jarvis", registry)

    def test_file_persona_can_override_builtin(self):
        self._write("friday.json", {"id": "friday", "name": "Friday",
                                    "prompt": "You are Friday, extra cheerful edition."})
        self.assertIn("extra cheerful", personas.get_persona("friday")["prompt"])


class PromptTests(PersonaTestCase):
    def test_ultron_prompt_carries_character_rules_and_protocol(self):
        prompt = personas.system_prompt("ultron")
        self.assertIn("You are Ultron", prompt)
        self.assertIn("thatladybears made me", prompt)
        # The invariant: persona never loosens the rules.
        self.assertIn("Payments are never generated", prompt)
        self.assertIn("never claim a message or email was sent", prompt.lower())
        self.assertIn('{"say":', prompt)  # JSON reply protocol present
        self.assertNotIn("Uncensored mode is ON", prompt)

    def test_private_persona_gets_no_shared_memory(self):
        defs = Path(os.environ["JARVIS_PERSONA_DIR"])
        defs.mkdir(parents=True, exist_ok=True)
        (defs / "hermit.json").write_text(json.dumps({
            "id": "hermit", "name": "Hermit", "prompt": "You are Hermit, quiet.",
            "share_memory": False}))
        prompt = personas.system_prompt("hermit")
        self.assertIn("You are Hermit", prompt)
        self.assertNotIn("Things you remember", prompt)

    def test_persona_info_reports_settings(self):
        info = personas.persona_info("ultron")
        self.assertIn("Memory partition: 'ultron'", info)
        self.assertIn("Deep Thought default: on", info)
        self.assertIn("crimson", info)


class LilbearDelegationTests(PersonaTestCase):
    def test_switching_to_lilbear_activates_second_brain(self):
        import lilbear_brain
        with _FakeModules():
            reply = personas.switch_persona("lilbear")
        self.assertIn("Lilbear", reply)
        self.assertEqual(personas.active_persona_id(), "lilbear")
        self.assertEqual(lilbear_brain.active_brain(), lilbear_brain.BRAIN_LILBEAR)
        with _FakeModules():
            personas.switch_persona("jarvis")
        self.assertEqual(lilbear_brain.active_brain(), lilbear_brain.BRAIN_JARVIS)


if __name__ == "__main__":
    unittest.main()
