"""Deep Thought mode: orchestration tests with a fake brain transport.

The fake plays a model that drafts a wrong answer (40 + 2 = 41), catches
its own mistake in the check pass, and fixes it in the final pass — the
whole point of the mode. No real model, no network, no cost.
"""
import json
import os
import tempfile
import unittest
from pathlib import Path

import deep_thought


class FakeBrain:
    """A chat_fn that answers each Deep Thought stage with canned text."""

    def __init__(self, check="The total is wrong: 40 + 2 = 42, not 41."):
        self.prompts = []
        self.check = check

    def __call__(self, messages):
        user = messages[-1]["content"]
        self.prompts.append(user)
        if user.startswith("Before answering, make a short plan"):
            return json.dumps({"say": "1. Add the two numbers. 2. Sanity-check the total."})
        if user.startswith("Here is a question and a plan"):
            return json.dumps({"say": "The total is 41."})
        if user.startswith("Here is a draft answer to a question"):
            return json.dumps({"say": self.check})
        if user.startswith("Here is a draft answer and a list of fixes"):
            return json.dumps({"say": "The total is 42."})
        return json.dumps({"say": "Unstaged reply."})


class DeepThinkPassTests(unittest.TestCase):
    def test_full_pass_fixes_the_drafts_mistake(self):
        fake = FakeBrain()
        result = deep_thought.deep_think("What is 40 + 2?", fake, "SYS")
        self.assertEqual(result["calls"], 4)
        self.assertIn("Add the two numbers", result["plan"])
        self.assertEqual(result["draft"], "The total is 41.")
        self.assertIn("42", result["check"])
        self.assertEqual(result["answer"], "The total is 42.")
        # Stages ran in order: plan, draft, check, final.
        self.assertTrue(fake.prompts[0].startswith("Before answering"))
        self.assertTrue(fake.prompts[1].startswith("Here is a question and a plan"))
        self.assertTrue(fake.prompts[2].startswith("Here is a draft answer to a question"))
        self.assertTrue(fake.prompts[3].startswith("Here is a draft answer and a list of fixes"))

    def test_ok_check_keeps_the_draft_and_saves_a_call(self):
        fake = FakeBrain(check="OK")
        result = deep_thought.deep_think("What is 40 + 2?", fake, "SYS")
        self.assertEqual(result["calls"], 3)
        self.assertEqual(result["answer"], "The total is 41.")

    def test_empty_question_never_calls_the_model(self):
        fake = FakeBrain()
        result = deep_thought.deep_think("   ", fake, "SYS")
        self.assertEqual(result["calls"], 0)
        self.assertEqual(fake.prompts, [])
        self.assertIn("Ask me a question", result["answer"])

    def test_plain_text_replies_work_too(self):
        def plain(messages):
            user = messages[-1]["content"]
            if user.startswith("Before answering"):
                return "1. Step one."
            if user.startswith("Here is a question and a plan"):
                return "A draft."
            return "OK"
        result = deep_thought.deep_think("Anything?", plain, "SYS")
        self.assertEqual(result["answer"], "A draft.")


class TriggerTests(unittest.TestCase):
    def test_triggers_detected(self):
        for text in ("Jarvis, think deep: how do I plan my week?",
                     "think hard about this one",
                     "Please think it through for me",
                     "use deep thought on this",
                     "think step by step, what is 40 + 2?"):
            self.assertTrue(deep_thought.wants_deep_thought(text), text)

    def test_everyday_questions_do_not_trigger(self):
        for text in ("What is 40 + 2?", "Play some music", "How are you?"):
            self.assertFalse(deep_thought.wants_deep_thought(text), text)

    def test_strip_trigger_leaves_the_question(self):
        self.assertEqual(deep_thought.strip_trigger("think deep: how do I save money?"),
                         "how do I save money?")
        self.assertEqual(deep_thought.strip_trigger("Jarvis, think deep — what is 40 + 2?"),
                         "what is 40 + 2?")
        self.assertEqual(deep_thought.strip_trigger("What is 40 + 2?"), "What is 40 + 2?")


class ModeSettingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("JARVIS_DEEP_THOUGHT")
        os.environ["JARVIS_DEEP_THOUGHT"] = str(Path(self.tmp.name) / "deep.json")

    def tearDown(self):
        if self.old is None:
            os.environ.pop("JARVIS_DEEP_THOUGHT", None)
        else:
            os.environ["JARVIS_DEEP_THOUGHT"] = self.old
        self.tmp.cleanup()

    def test_default_is_off(self):
        self.assertFalse(deep_thought.deep_enabled_for("jarvis"))
        self.assertFalse(deep_thought.deep_enabled_for("lilbear"))

    def test_global_toggle(self):
        deep_thought.set_mode(True)
        self.assertTrue(deep_thought.deep_enabled_for("jarvis"))
        self.assertTrue(deep_thought.deep_enabled_for("lilbear"))
        deep_thought.set_mode(False)
        self.assertFalse(deep_thought.deep_enabled_for("jarvis"))

    def test_per_brain_override_wins(self):
        deep_thought.set_mode(True)
        deep_thought.set_mode(False, "lilbear")
        self.assertFalse(deep_thought.deep_enabled_for("lilbear"))
        self.assertTrue(deep_thought.deep_enabled_for("jarvis"))

    def test_mode_tool_reports_and_sets(self):
        self.assertIn("OFF", deep_thought.deep_thought_mode())
        self.assertIn("ON", deep_thought.deep_thought_mode("on"))
        self.assertIn("OFF", deep_thought.deep_thought_mode("off", brain="lilbear"))
        self.assertIn("ON", deep_thought.deep_thought_mode(brain="jarvis"))


class AskDeepToolTests(unittest.TestCase):
    def test_ask_deep_runs_the_pass_on_the_named_brain(self):
        fake = FakeBrain()
        original = deep_thought._resolve_brain
        deep_thought._resolve_brain = lambda name="": ("jarvis", fake, "SYS")
        try:
            answer = deep_thought.ask_deep("What is 40 + 2?", brain="jarvis")
        finally:
            deep_thought._resolve_brain = original
        self.assertTrue(answer.startswith("Jarvis (deep thought):"))
        self.assertIn("The total is 42.", answer)
        self.assertEqual(len(fake.prompts), 4)

    def test_ask_deep_without_a_question_explains_itself(self):
        self.assertIn("Deep Thought is ready", deep_thought.ask_deep(""))

    def test_tools_registered_and_wired(self):
        for name in ("ask_deep", "deep_thought_mode"):
            self.assertIn(name, deep_thought.TOOLS)
        source = (Path(__file__).resolve().parent.parent / "tools.py").read_text(
            encoding="utf-8")
        self.assertIn("import deep_thought", source)
        self.assertIn("deep_thought,", source)


if __name__ == "__main__":
    unittest.main()
