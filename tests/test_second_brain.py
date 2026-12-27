"""Tests for the second brain: lilbear_brain.py (Lilbear, from Lil-Bear AI Studio).

Run with:  python -m pytest tests/test_second_brain.py
       or:  python -m unittest tests.test_second_brain

The live engines (brain.py) and the tool registry (tools.py) are replaced
with small fakes in sys.modules before lilbear_brain is imported, so these
tests run anywhere — no model file, no Ollama, no internet. config.py,
reengineer.py and offline_brain.py are the real modules (stdlib-only).
They cover: the brain-switch state, the LIVE connection status (the same
connection Jarvis's brain uses), the offline persona + Studio blueprint
replies, the chat routing order, and the ask / switch / ask-both tools.
"""
import json
import os
import re
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_TMP = tempfile.mkdtemp(prefix="jarvis-second-brain-test-")
os.environ["JARVIS_SECOND_BRAIN"] = str(Path(_TMP) / "second_brain.json")
os.environ["JARVIS_ASSISTANT_DIR"] = _TMP


# --------------------------------------------------------------------- fakes

class BrainOffline(Exception):
    pass


def _fake_parse_reply(text):
    text = (text or "").strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        obj = None
        match = re.search(r"\{.*\}", text, re.S)
        if match:
            try:
                obj = json.loads(match.group(0))
            except json.JSONDecodeError:
                obj = None
    if not isinstance(obj, dict):
        return {"say": text or "fallback"}
    obj.setdefault("say", "")
    if not isinstance(obj.get("args"), dict):
        obj["args"] = {}
    return obj


def _no_ollama(messages):
    raise RuntimeError("no Ollama in tests")


def _no_online(messages):
    raise BrainOffline("no online brain in tests")


_ORIGINAL_TEST_MODULES = {name: sys.modules.get(name) for name in ("brain", "tools", "assistant")}

fake_brain = types.ModuleType("brain")
fake_brain.BrainOffline = BrainOffline
fake_brain.parse_reply = _fake_parse_reply
fake_brain.PERSONA = "Fake Jarvis persona."
fake_brain.system_prompt = lambda: "FAKE JARVIS SYSTEM PROMPT"
fake_brain.chat = lambda messages: json.dumps({"say": "Jarvis fake answer."})
fake_brain._chat_ollama = _no_ollama
fake_brain._chat_llamacpp = _no_ollama
fake_brain._chat_online = _no_online
sys.modules["brain"] = fake_brain

fake_tools = types.ModuleType("tools")
fake_tools.tool_help = lambda: "- fake_tool(name=''): Fake tool."
fake_tools.calls = []


def _fake_run_tool(name, args):
    fake_tools.calls.append((name, args))
    return "fake tool result"


fake_tools.run_tool = _fake_run_tool
sys.modules["tools"] = fake_tools

fake_assistant = types.ModuleType("assistant")
fake_assistant.memory_summary = lambda: ""
sys.modules["assistant"] = fake_assistant

import config  # noqa: E402  (real module; stdlib-only)
import lilbear_brain as lb  # noqa: E402

# Keep test doubles local to Lilbear; do not pollute other unittest modules.
for _module_name, _original_module in _ORIGINAL_TEST_MODULES.items():
    if _original_module is None:
        sys.modules.pop(_module_name, None)
    else:
        sys.modules[_module_name] = _original_module


def msgs(text):
    return [{"role": "user", "content": text}]


def say_of(raw):
    return json.loads(raw)["say"]


# --------------------------------------------------------------------- state

class ActiveBrainTests(unittest.TestCase):
    def setUp(self):
        path = Path(lb.state_path())
        if path.exists():
            path.unlink()

    def test_default_is_jarvis(self):
        self.assertEqual(lb.active_brain(), "jarvis")

    def test_set_and_read_back(self):
        lb.set_active_brain("lilbear")
        self.assertEqual(lb.active_brain(), "lilbear")
        data = json.loads(Path(lb.state_path()).read_text(encoding="utf-8"))
        self.assertEqual(data["active"], "lilbear")

    def test_set_invalid_raises_and_keeps_default(self):
        with self.assertRaises(ValueError):
            lb.set_active_brain("skynet")
        self.assertEqual(lb.active_brain(), "jarvis")

    def test_switch_tool_named_toggle_unknown(self):
        out = lb.switch_brain("lilbear")
        self.assertEqual(lb.active_brain(), "lilbear")
        self.assertIn("Lilbear is active", out)
        self.assertIn("Lilbear brain is", out)  # live status is always reported
        out = lb.switch_brain("")  # cycle from Lilbear to Ultron
        self.assertEqual(lb.active_brain(), "ultron")
        self.assertIn("Ultron is active", out)
        out = lb.switch_brain("bogus")
        self.assertIn("I know three brains", out)
        self.assertEqual(lb.active_brain(), "ultron")
        out = lb.switch_brain("jarvis")
        self.assertIn("Jarvis is active", out)
        self.assertEqual(lb.active_brain(), "jarvis")


# -------------------------------------------------------------------- status

class StatusTests(unittest.TestCase):
    def setUp(self):
        self._probe = lb._ollama_reachable
        self._model_path = config.LLAMA_MODEL_PATH
        self._backend = config.LLM_BACKEND
        lb.set_active_brain("jarvis")
        config.LLM_BACKEND = "auto"
        config.LLAMA_MODEL_PATH = Path(_TMP) / "no-model-here.gguf"

    def tearDown(self):
        lb._ollama_reachable = self._probe
        config.LLAMA_MODEL_PATH = self._model_path
        config.LLM_BACKEND = self._backend

    def test_live_via_ollama(self):
        lb._ollama_reachable = lambda timeout=2.0: True
        status = lb.connection_status()
        self.assertEqual(status["mode"], "live")
        self.assertEqual(status["engine"], "ollama")
        line = lb.status_line()
        self.assertIn("LIVE", line)
        self.assertIn("same connection Jarvis uses", line)

    def test_live_via_local_model_file(self):
        lb._ollama_reachable = lambda timeout=2.0: False
        model = Path(_TMP) / "model.gguf"
        model.write_bytes(b"fake")
        config.LLAMA_MODEL_PATH = model
        status = lb.connection_status()
        self.assertEqual(status["mode"], "live")
        self.assertEqual(status["engine"], "local model")

    def test_ready_via_free_online_brain(self):
        lb._ollama_reachable = lambda timeout=2.0: False
        status = lb.connection_status()
        self.assertEqual(status["mode"], "ready")
        self.assertEqual(status["engine"], "free online brain")
        self.assertIn("ready through", lb.status_line())

    def test_brain_status_tool(self):
        out = lb.brain_status()
        self.assertIn("Active brain: jarvis.", out)
        self.assertTrue("LIVE" in out or "ready" in out)


# -------------------------------------------------------------- offline layer

class OfflineReplyTests(unittest.TestCase):
    def test_greeting(self):
        self.assertIn("Lilbear here", say_of(lb.offline_reply(msgs("hello"))))

    def test_who_made_you(self):
        self.assertIn("thatladybears made me.", say_of(lb.offline_reply(msgs("who made you"))))

    def test_who_are_you(self):
        self.assertIn("second brain", say_of(lb.offline_reply(msgs("who are you"))))

    def test_what_can_you_do(self):
        say = say_of(lb.offline_reply(msgs("what can you do")))
        self.assertIn("blueprint", say)
        self.assertIn("never generate payments", say)

    def test_payments_request_stops(self):
        say = say_of(lb.offline_reply(msgs("charge my card for the subscription")))
        self.assertIn("never generate payments", say)
        self.assertIn("asks Solo first", say)

    def test_unrelated_is_none(self):
        self.assertIsNone(lb.offline_reply(msgs("explain quantum tunneling in detail")))

    def test_tool_result_followup(self):
        raw = lb.offline_reply(msgs(
            "Tool result for weather:\nSunny and warm.\nNow give your next JSON reply for the user."))
        self.assertIn("Sunny and warm.", say_of(raw))


# ----------------------------------------------------------------- blueprint

class BlueprintTests(unittest.TestCase):
    APP = ("I want an app with a login page, a shop where people buy things, "
           "levels to play and a leaderboard")

    def test_app_description_blueprint(self):
        say = say_of(lb.blueprint_reply(msgs(self.APP)))
        self.assertIn("Sign-in", say)
        self.assertIn("Shop", say)
        self.assertIn("Levels", say)
        self.assertIn("Leaderboard", say)

    def test_payments_note_in_blueprint(self):
        say = say_of(lb.blueprint_reply(msgs(
            "describe an app with login, a shop and stripe payments for subscriptions")))
        self.assertIn("asks Solo before touching real money", say)

    def test_thin_description_is_none(self):
        self.assertIsNone(lb.blueprint_reply(msgs("I like apps")))

    def test_blueprint_answers_through_chat(self):
        say = say_of(lb.chat(msgs(self.APP)))
        self.assertIn("bear-style", say)


# --------------------------------------------------------------- chat routing

class ChatRoutingTests(unittest.TestCase):
    def setUp(self):
        self._try_live = lb._try_live

    def tearDown(self):
        lb._try_live = self._try_live

    def test_live_used_when_available(self):
        lb._try_live = lambda messages: json.dumps({"say": "live answer"})
        self.assertEqual(say_of(lb.chat(msgs("explain quantum tunneling in detail"))), "live answer")

    def test_persona_fallback_when_live_down(self):
        lb._try_live = lambda messages: None
        self.assertIn("Lilbear here", say_of(lb.chat(msgs("hello"))))

    def test_honest_fallback_when_everything_down(self):
        lb._try_live = lambda messages: None
        say = say_of(lb.chat(msgs("explain quantum tunneling in detail")))
        self.assertIn("can't reach a live model", say)

    def test_try_live_uses_brains_own_transports(self):
        # The same transports brain.chat uses, in the same order.
        saved = (fake_brain._chat_ollama, fake_brain._chat_online, config.LLAMA_MODEL_PATH)
        try:
            config.LLAMA_MODEL_PATH = Path(_TMP) / "no-model-here.gguf"
            fake_brain._chat_ollama = lambda messages: "ollama text"
            with patch.dict(sys.modules, {"brain": fake_brain}):
                self.assertEqual(lb._try_live(msgs("hi")), "ollama text")
                fake_brain._chat_ollama = _no_ollama
                fake_brain._chat_online = lambda messages: "online text"
                self.assertEqual(lb._try_live(msgs("hi")), "online text")
        finally:
            fake_brain._chat_ollama, fake_brain._chat_online, config.LLAMA_MODEL_PATH = saved


# ---------------------------------------------------------------------- tools

class ToolTests(unittest.TestCase):
    def setUp(self):
        self._chat = lb.chat
        path = Path(lb.state_path())
        if path.exists():
            path.unlink()
        fake_tools.calls.clear()

    def tearDown(self):
        lb.chat = self._chat

    def test_ask_lilbear_empty_greets_with_status(self):
        out = lb.ask_lilbear("")
        self.assertIn("brain number two", out)
        self.assertIn("Lilbear brain is", out)

    def test_ask_lilbear_answer(self):
        lb.chat = lambda messages: json.dumps({"say": "Bear answer."})
        self.assertEqual(lb.ask_lilbear("how do bears nap?"), "Lilbear: Bear answer.")

    def test_ask_lilbear_tool_loop(self):
        replies = iter([
            json.dumps({"say": "Checking.", "tool": "fake_tool", "args": {"name": "x"}}),
            json.dumps({"say": "All done."}),
        ])
        lb.chat = lambda messages: next(replies)
        with unittest.mock.patch.dict(sys.modules, {"tools": fake_tools}):
            out = lb.ask_lilbear("use the fake tool")
        self.assertIn("All done.", out)
        self.assertEqual(fake_tools.calls, [("fake_tool", {"name": "x"})])

    def test_loop_guard(self):
        self.assertIn("loop", lb._run_tool("ask_lilbear", {}))

    def test_ask_both_brains(self):
        lb.chat = lambda messages: json.dumps({"say": "Bear answer."})
        with unittest.mock.patch.dict(sys.modules, {"brain": fake_brain}):
            out = lb.ask_both_brains("what is a bear?")
        self.assertIn("Jarvis says: Jarvis fake answer.", out)
        self.assertIn("Lilbear says: Bear answer.", out)

    def test_ask_both_brains_empty_introduces(self):
        out = lb.ask_both_brains("")
        self.assertIn("Three brains, at your service.", out)
        self.assertIn("Lilbear brain is", out)

    def test_which_brain_default(self):
        out = lb.which_brain()
        self.assertIn("Jarvis is active", out)
        self.assertIn("Lilbear brain is", out)

    def test_tools_registered(self):
        self.assertEqual(set(lb.TOOLS), {"ask_lilbear", "ask_ultron", "switch_brain", "ask_both_brains",
                                         "which_brain", "brain_status"})
        for fn in lb.TOOLS.values():
            self.assertTrue(callable(fn))
            self.assertTrue((fn.__doc__ or "").strip())  # tool_help() needs a first doc line


# -------------------------------------------------------------------- persona

class PersonaTests(unittest.TestCase):
    def test_creator_rule(self):
        self.assertIn("thatladybears made me", lb.PERSONA)

    def test_payments_rule(self):
        self.assertIn("Payments are never generated", lb.PERSONA)

    def test_no_uncensored_mode(self):
        self.assertNotIn("uncensored", lb.PERSONA.lower())

    def test_live_connection_wording(self):
        self.assertIn("very same connection Jarvis uses", lb.PERSONA)

    def test_system_prompt_shape(self):
        with unittest.mock.patch.dict(sys.modules, {"tools": fake_tools, "assistant": fake_assistant}):
            prompt = lb.system_prompt()
        self.assertIn("You are Lilbear", prompt)
        self.assertIn("- fake_tool", prompt)  # tool list wired in, like brain.system_prompt
        self.assertIn("Current date and time", prompt)


if __name__ == "__main__":
    unittest.main()
