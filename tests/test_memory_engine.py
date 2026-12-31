"""Tests for the memory engine: memory_engine.py.

Covers the extraction rules (relations, likes/dislikes, living
place, projects, possessives, remember-that; questions and small
talk store nothing), dedupe, per-persona scope isolation with the
shared household scope, recall-by-meaning ranking (including the
synonym table), the corrections-win rule against the learning
memory (at store time and at prompt-recall time), the prompt wiring
in learning_memory.memory_summary, forget, and the tools. Storage is
an isolated temp memory dir; no model, no network.
"""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import learning_memory as lm  # noqa: E402
import memory_engine as me  # noqa: E402


class MemoryEngineTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="jarvis-memory-engine-test-")
        self._old_env = os.environ.get("JARVIS_MEMORY_DIR")
        os.environ["JARVIS_MEMORY_DIR"] = self._tmp

    def tearDown(self):
        if self._old_env is None:
            os.environ.pop("JARVIS_MEMORY_DIR", None)
        else:
            os.environ["JARVIS_MEMORY_DIR"] = self._old_env
        shutil.rmtree(self._tmp, ignore_errors=True)


class ExtractionTests(MemoryEngineTestCase):
    def test_relation(self):
        facts = me.extract_facts("My daughter is Fénix.")
        self.assertEqual(facts, [("fact", "Solo's daughter is Fénix.")])

    def test_like_dislike_live_project(self):
        self.assertEqual(me.extract_facts("I love spicy food."),
                         [("preference", "Solo loves spicy food.")])
        self.assertEqual(me.extract_facts("I don't like horror films."),
                         [("preference", "Solo does not like horror films.")])
        self.assertEqual(me.extract_facts("I live in Houston."),
                         [("fact", "Solo lives in Houston.")])
        self.assertEqual(me.extract_facts("I'm building a bear game."),
                         [("project", "Solo is building a bear game.")])

    def test_possessive_and_remember(self):
        self.assertEqual(me.extract_facts("My favourite colour is purple."),
                         [("fact", "Solo's favourite colour is purple.")])
        self.assertEqual(me.extract_facts("Remember that stream days are weekdays."),
                         [("fact", "Stream days are weekdays.")])

    def test_questions_and_smalltalk_store_nothing(self):
        self.assertEqual(me.extract_facts("Do you like pizza?"), [])
        self.assertEqual(me.extract_facts("What is my daughter called?"), [])
        self.assertEqual(me.extract_facts("Hello Jarvis, how are you today."), [])
        self.assertEqual(me.extract_facts("Set a timer for five minutes."), [])


class StorageScopeTests(MemoryEngineTestCase):
    def test_store_and_dedupe(self):
        first = me.store("Solo loves spicy food.", kind="preference")
        dup = me.store("solo loves spicy food.", kind="preference")
        self.assertTrue(dup.get("duplicate"))
        self.assertEqual(first["id"], dup["id"])
        self.assertEqual(me.counts(), {"shared": 1})

    def test_scope_isolation_and_shared(self):
        me.extract_and_store("My favourite colour is crimson.", persona="ultron")
        me.extract_and_store("My favourite colour is teal.", persona="friday")
        me.store("Solo streams on Twitch.", scope="shared")
        ultron = [e["text"] for e in me.recall("colour", persona="ultron")]
        friday = [e["text"] for e in me.recall("colour", persona="friday")]
        self.assertEqual(ultron, ["Solo's favourite colour is crimson."])
        self.assertEqual(friday, ["Solo's favourite colour is teal."])
        # Shared facts are visible to both personas.
        self.assertTrue(any("Twitch" in e["text"]
                            for e in me.recall("twitch", persona="ultron")))
        self.assertTrue(any("Twitch" in e["text"]
                            for e in me.recall("twitch", persona="friday")))

    def test_default_persona_uses_shared(self):
        self.assertEqual(me.scope_for(""), "shared")
        self.assertEqual(me.scope_for("jarvis"), "shared")
        self.assertEqual(me.scope_for("ultron"), "ultron")

    def test_note_conversation_stores(self):
        stored = me.note_conversation("My dog is called Biscuit.", persona="")
        self.assertEqual(len(stored), 1)
        self.assertEqual(me.counts().get("shared"), 1)


class RecallTests(MemoryEngineTestCase):
    def test_recall_ranks_best_match_first(self):
        me.store("Solo's daughter is Fénix.")
        me.store("Solo loves spicy food.")
        me.store("Solo's daughter loves drawing.")
        hits = me.recall("daughter")
        self.assertEqual(hits[0]["text"], "Solo's daughter is Fénix.")
        self.assertTrue(all("daughter" in h["text"].lower() for h in hits))

    def test_recall_by_synonym(self):
        me.store("Solo's daughter is Fénix.")
        hits = me.recall("kid")
        self.assertEqual(len(hits), 1)
        self.assertIn("Fénix", hits[0]["text"])

    def test_recall_no_match(self):
        me.store("Solo loves spicy food.")
        self.assertEqual(me.recall("aeroplane"), [])


class CorrectionsWinTests(MemoryEngineTestCase):
    def test_corrected_fact_filtered_from_prompt(self):
        me.store("Solo's favourite colour is green.")
        self.assertIn("green", me.recall_for_prompt())
        lm.learn_correction("green", "purple")
        self.assertNotIn("green", me.recall_for_prompt())
        self.assertTrue(me.corrected_away("Solo's favourite colour is green."))

    def test_corrected_fact_not_stored(self):
        lm.learn_correction("green", "purple")
        stored = me.extract_and_store("My favourite colour is green.")
        self.assertEqual(stored, [])
        self.assertEqual(me.counts(), {})

    def test_right_wording_still_stored(self):
        lm.learn_correction("green", "purple")
        stored = me.extract_and_store("My favourite colour is purple.")
        self.assertEqual(len(stored), 1)

    def test_summary_lessons_before_engine_and_engine_present(self):
        lm.learn_correction("green", "purple")
        me.store("Solo loves spicy food.", kind="preference")
        summary = lm.memory_summary()
        self.assertIn("Solo loves spicy food.", summary)
        self.assertIn("memory engine", summary)
        self.assertLess(summary.index("Lessons Solo taught you"),
                        summary.index("memory engine"))


class ForgetAndToolTests(MemoryEngineTestCase):
    def test_forget(self):
        me.store("Solo loves spicy food.", kind="preference")
        me.store("Solo loves drawing.", kind="preference")
        self.assertEqual(me.forget("spicy"), 1)
        self.assertEqual(me.counts(), {"shared": 1})

    def test_tools_registered(self):
        for name in ("memory_engine_status", "memory_engine_recall",
                     "memory_engine_extract", "memory_engine_forget"):
            self.assertIn(name, me.TOOLS)

    def test_extract_tool_reports(self):
        out = me.memory_engine_extract("I live in Houston.")
        self.assertIn("Houston", out)
        out = me.memory_engine_extract("Nice weather today.")
        self.assertIn("Nothing durable", out)

    def test_status_mentions_lessons_win(self):
        me.store("Solo loves spicy food.", kind="preference")
        out = me.memory_engine_status()
        self.assertIn("shared (household): 1", out)
        self.assertIn("always win", out)


if __name__ == "__main__":
    unittest.main()
