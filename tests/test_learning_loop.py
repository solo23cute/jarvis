"""Tests for the learning loop: learning_loop.py.

Covers trace recording/collection/clearing, mining (untaught
corrections become lesson suggestions; repeated asks become fact
suggestions; already-taught lessons and already-known suggestions
are not repeated; dismissed ones stay dismissed), applying a
suggestion through the learning memory (and only then), per-persona
scopes, and the tools. Storage is isolated temp files; no model, no
network.
"""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import learning_loop as ll  # noqa: E402
import learning_memory as lm  # noqa: E402


class LoopTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="jarvis-learning-loop-test-")
        self._old = {k: os.environ.get(k) for k in
                     ("JARVIS_LEARNING_LOOP", "JARVIS_TRACES", "JARVIS_MEMORY_DIR")}
        os.environ["JARVIS_LEARNING_LOOP"] = str(Path(self._tmp) / "loop.json")
        os.environ["JARVIS_TRACES"] = str(Path(self._tmp) / "traces.jsonl")
        os.environ["JARVIS_MEMORY_DIR"] = str(Path(self._tmp) / "memory")

    def tearDown(self):
        for key, value in self._old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        shutil.rmtree(self._tmp, ignore_errors=True)


class TraceTests(LoopTestCase):
    def test_record_collect_clear(self):
        ll.record_turn("What time is it", persona="")
        ll.record_turn("Open my calendar please", persona="ultron")
        traces = ll.collect_traces()
        self.assertEqual([t["user"] for t in traces],
                         ["What time is it", "Open my calendar please"])
        self.assertEqual(traces[1]["persona"], "ultron")
        self.assertEqual(ll.clear_traces(), 2)
        self.assertEqual(ll.collect_traces(), [])

    def test_record_never_raises_on_empty(self):
        ll.record_turn("")
        ll.record_turn(None)
        self.assertEqual(ll.collect_traces(), [])


class MiningTests(LoopTestCase):
    def test_correction_becomes_lesson_suggestion(self):
        created = ll.mine_traces(
            [{"user": "Don't call it Shiro, call it Ciro", "persona": ""}])
        self.assertEqual(len(created), 1)
        self.assertEqual(created[0]["kind"], "lesson")
        self.assertEqual(created[0]["wrong"], "Shiro")
        self.assertEqual(created[0]["right"], "Ciro")
        self.assertEqual(created[0]["status"], "pending")
        # Suggested only — the learning memory does NOT have it yet.
        self.assertEqual(lm.recall("Ciro"), [])

    def test_taught_lesson_not_suggested(self):
        lm.learn_correction("Shiro", "Ciro")
        created = ll.mine_traces(
            [{"user": "Don't call it Shiro, call it Ciro", "persona": ""}])
        self.assertEqual(created, [])

    def test_repeated_ask_becomes_fact_suggestion(self):
        traces = [{"user": "What are my stream days this week", "persona": ""}] * 3
        created = ll.mine_traces(traces)
        self.assertEqual(len(created), 1)
        self.assertEqual(created[0]["kind"], "fact")
        self.assertIn("stream days", created[0]["text"])
        self.assertIn("3 times", created[0]["reason"])

    def test_twice_is_not_a_pattern(self):
        traces = [{"user": "What are my stream days this week", "persona": ""}] * 2
        self.assertEqual(ll.mine_traces(traces), [])

    def test_no_duplicate_suggestions(self):
        traces = [{"user": "Don't call it Shiro, call it Ciro", "persona": ""}]
        self.assertEqual(len(ll.mine_traces(traces)), 1)
        self.assertEqual(ll.mine_traces(traces), [])

    def test_persona_scope_kept(self):
        created = ll.mine_traces(
            [{"user": "Don't call it kid, call it cub", "persona": "ultron"}])
        self.assertEqual(created[0]["scope"], "ultron")


class ApplyDismissTests(LoopTestCase):
    def _suggest_lesson(self):
        created = ll.mine_traces(
            [{"user": "Don't call it Shiro, call it Ciro", "persona": ""}])
        return created[0]["id"]

    def test_apply_lands_in_learning_memory(self):
        sid = self._suggest_lesson()
        out = ll.apply_suggestion(sid)
        self.assertIn("Lesson learned", out)
        lessons = [e for e in lm.recall("Ciro") if e.get("kind") == "lesson"]
        self.assertEqual(len(lessons), 1)
        self.assertEqual(ll.pending_suggestions(), [])
        # Applying twice reports it is already applied.
        self.assertIn("already applied", ll.apply_suggestion(sid))

    def test_apply_fact_suggestion(self):
        created = ll.mine_traces(
            [{"user": "What are my stream days this week", "persona": ""}] * 3)
        out = ll.apply_suggestion(created[0]["id"])
        self.assertIn("Remembered", out)
        self.assertTrue(lm.recall("stream days"))

    def test_dismiss_stays_dismissed(self):
        sid = self._suggest_lesson()
        self.assertIn("Dismissed", ll.dismiss_suggestion(sid))
        self.assertEqual(ll.pending_suggestions(), [])
        # Mining again does not resurrect it.
        self.assertEqual(ll.mine_traces(
            [{"user": "Don't call it Shiro, call it Ciro", "persona": ""}]), [])

    def test_unknown_id(self):
        self.assertIn("No suggestion", ll.apply_suggestion("ll-99"))


class ToolTests(LoopTestCase):
    def test_tools_registered(self):
        for name in ("learning_loop_status", "learning_loop_mine",
                     "learning_loop_apply", "learning_loop_dismiss",
                     "learning_loop_clear"):
            self.assertIn(name, ll.TOOLS)

    def test_mine_and_status_flow(self):
        for _ in range(3):
            ll.record_turn("What are my stream days this week", persona="")
        out = ll.learning_loop_mine()
        self.assertIn("ll-1", out)
        status = ll.learning_loop_status()
        self.assertIn("waiting", status)
        applied = ll.learning_loop_apply("ll-1")
        self.assertIn("Remembered", applied)


if __name__ == "__main__":
    unittest.main()
