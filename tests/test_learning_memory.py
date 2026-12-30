"""Tests for the learning memory: learning_memory.py.

Covers storage round-trips in an isolated ~/.jarvis/memory, kinds and
dedupe, partitions (a persona's private partition vs shared), forget,
corrections stored as lessons, the conservative correction detector
(including everyday sentences that must NOT be treated as corrections),
note_user_message, the prompt summary, the plain-text mirror, and the
tools. No model, no network.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_TMP = tempfile.mkdtemp(prefix="jarvis-learning-memory-test-")
os.environ["JARVIS_MEMORY_DIR"] = _TMP
os.environ["JARVIS_ASSISTANT_DIR"] = _TMP

import learning_memory as lm  # noqa: E402


class LearningMemoryTestCase(unittest.TestCase):
    def setUp(self):
        folder = Path(_TMP)
        for f in folder.glob("*.json"):
            f.unlink()
        mirror = folder / "memory.txt"
        if mirror.exists():
            mirror.unlink()


class StorageTests(LearningMemoryTestCase):
    def test_remember_recall_roundtrip(self):
        entry = lm.remember("Solo streams as ThatLadyBears", kind="fact")
        self.assertEqual(entry["kind"], "fact")
        hits = lm.recall("streams")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["text"], "Solo streams as ThatLadyBears")
        self.assertEqual(hits[0]["partition"], "shared")

    def test_kinds_and_bad_kind_falls_back(self):
        lm.remember("Solo loves Fall Guys", kind="preference")
        lm.remember("Armyverse is a Godot game", kind="project")
        bad = lm.remember("something", kind="nonsense")
        self.assertEqual(bad["kind"], "fact")
        summary = lm.memory_summary()
        self.assertIn("Solo's projects:", summary)
        self.assertIn("Armyverse is a Godot game", summary)
        self.assertIn("Solo loves Fall Guys", summary)

    def test_duplicates_not_stored_twice(self):
        lm.remember("Solo's daughter is Fénix")
        dup = lm.remember("solo's daughter is fénix")
        self.assertTrue(dup.get("duplicate"))
        self.assertEqual(lm.counts()["shared"], 1)

    def test_empty_remember_is_none(self):
        self.assertIsNone(lm.remember("   "))
        self.assertEqual(lm.counts(), {})

    def test_files_are_readable_json_and_mirror_exists(self):
        lm.remember("Solo drinks no alcohol", kind="preference")
        raw = json.loads((Path(_TMP) / "shared.json").read_text(encoding="utf-8"))
        self.assertEqual(raw["entries"][0]["text"], "Solo drinks no alcohol")
        mirror = (Path(_TMP) / "memory.txt").read_text(encoding="utf-8")
        self.assertIn("Solo drinks no alcohol", mirror)
        self.assertIn("Shared memory", mirror)

    def test_recall_no_match(self):
        lm.remember("Solo streams on weekdays")
        self.assertEqual(lm.recall("quantum bananas"), [])


class PartitionTests(LearningMemoryTestCase):
    def test_private_partition_is_separate(self):
        lm.remember("shared fact about Solo")
        lm.remember("Ultron's private plan", partition="ultron")
        self.assertEqual([e["text"] for e in lm.recall("fact")],
                         ["shared fact about Solo"])
        hits = lm.recall("plan", persona="ultron")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["partition"], "ultron")

    def test_persona_recall_sees_shared_too(self):
        lm.remember("Solo's favourite game is Fall Guys", kind="preference")
        lm.remember("Friday's private note", partition="friday")
        hits = lm.recall("game", persona="friday")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["partition"], "shared")
        hits = lm.recall("note", persona="friday")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["partition"], "friday")

    def test_summary_persona_signature(self):
        # The exact call personas.system_prompt() makes on its branch.
        lm.remember("shared truth")
        lm.remember("Ultron only", partition="ultron")
        with_shared = lm.memory_summary(persona="ultron", include_shared=True)
        self.assertIn("shared truth", with_shared)
        self.assertIn("Ultron only", with_shared)
        private_only = lm.memory_summary(persona="ultron", include_shared=False)
        self.assertIn("Ultron only", private_only)
        self.assertNotIn("shared truth", private_only)

    def test_forget_respects_partitions(self):
        lm.remember("the blue mug is hers")
        lm.remember("the blue mug plan", partition="ultron")
        removed = lm.forget("blue mug")  # shared only by default
        self.assertEqual(removed, 1)
        self.assertEqual(len(lm.recall("mug", persona="ultron")), 1)
        removed = lm.forget("blue mug", persona="ultron")
        self.assertEqual(removed, 1)
        self.assertEqual(lm.recall("mug", persona="ultron"), [])


class ForgetTests(LearningMemoryTestCase):
    def test_forget_by_text_and_id(self):
        e1 = lm.remember("keep this one")
        lm.remember("drop this one")
        self.assertEqual(lm.forget("drop this"), 1)
        self.assertEqual(lm.forget(str(e1["id"])), 1)
        self.assertEqual(lm.recall(""), [])
        self.assertEqual(lm.forget("nothing matches this"), 0)
        self.assertEqual(lm.forget(""), 0)


class CorrectionTests(LearningMemoryTestCase):
    def test_learn_correction_both_sides(self):
        entry = lm.learn_correction("Tuesday", "Wednesday")
        self.assertEqual(entry["kind"], "lesson")
        self.assertIn("'Wednesday', not 'Tuesday'", entry["text"])
        summary = lm.memory_summary()
        self.assertIn("Lessons Solo taught you", summary)
        self.assertIn("Wednesday", summary)

    def test_learn_correction_one_sided_and_dedupe(self):
        lm.learn_correction("", "my stream starts at seven")
        dup = lm.learn_correction("", "my stream starts at seven")
        self.assertTrue(dup.get("duplicate"))
        lm.learn_correction("sir", "")
        texts = [e["text"] for e in lm.recall("", partition="shared")]
        self.assertTrue(any("do not say 'sir'" in t for t in texts))
        self.assertIsNone(lm.learn_correction("", ""))

    def test_relevant_lessons(self):
        lm.learn_correction("Tuesday", "Wednesday")
        lm.remember("an unrelated fact about Wednesday", kind="fact")
        lessons = lm.relevant_lessons("is the appointment on Tuesday?")
        self.assertEqual(len(lessons), 1)
        self.assertEqual(lessons[0]["kind"], "lesson")


class DetectorTests(unittest.TestCase):
    def test_dont_say_say(self):
        found = lm.detect_correction("Don't say good morning, say good evening")
        self.assertEqual(found["wrong"], "good morning")
        self.assertEqual(found["right"], "good evening")

    def test_dont_call_it_call_it(self):
        found = lm.detect_correction("Don't call it Jarvis Junior, call it Jarvis")
        self.assertEqual(found["wrong"], "Jarvis Junior")
        self.assertEqual(found["right"], "Jarvis")

    def test_no_not_x_y(self):
        found = lm.detect_correction("No, not Tuesday, Wednesday")
        self.assertEqual(found["wrong"], "Tuesday")
        self.assertEqual(found["right"], "Wednesday")

    def test_no_its(self):
        found = lm.detect_correction("No, it's Wednesday")
        self.assertEqual(found["right"], "Wednesday")

    def test_actually_and_meant_and_called(self):
        self.assertEqual(lm.detect_correction("Actually, it's pronounced Fénix")["right"],
                         "pronounced Fénix")
        self.assertEqual(lm.detect_correction("I meant the red one")["right"], "the red one")
        self.assertEqual(lm.detect_correction("It's called the Bear Den")["right"],
                         "the Bear Den")

    def test_stop_saying(self):
        found = lm.detect_correction("Stop calling me sir")
        self.assertEqual(found["wrong"], "me sir")

    def test_everyday_sentences_are_not_corrections(self):
        for text in ("No problem, thanks", "I actually like that idea",
                     "What time is it?", "No way, that is great",
                     "Tell me about Tuesday", "Actually I was wondering about the weather today"):
            self.assertIsNone(lm.detect_correction(text), text)

    def test_long_message_is_not_a_correction(self):
        text = "Actually, " + ("this is a very long story about my day " * 12)
        self.assertIsNone(lm.detect_correction(text))


class NoteUserMessageTests(LearningMemoryTestCase):
    def test_correction_is_saved_and_returned(self):
        lesson = lm.note_user_message("No, not Tuesday, Wednesday")
        self.assertIsNotNone(lesson)
        self.assertIn("Wednesday", lesson)
        self.assertEqual(lm.counts()["shared"], 1)

    def test_same_correction_twice_stores_once(self):
        lm.note_user_message("No, not Tuesday, Wednesday")
        again = lm.note_user_message("No, not Tuesday, Wednesday")
        self.assertIsNone(again)
        self.assertEqual(lm.counts()["shared"], 1)

    def test_plain_message_stores_nothing(self):
        self.assertIsNone(lm.note_user_message("What is the weather today?"))
        self.assertEqual(lm.counts(), {})


class ToolTests(LearningMemoryTestCase):
    def test_tools_roundtrip(self):
        self.assertIn("Remembered", lm.learn_remember("Solo's cat is named Bear"))
        self.assertIn("Bear", lm.learn_recall("cat"))
        self.assertIn("Forgot 1", lm.learn_forget("cat"))
        self.assertIn("do not remember", lm.learn_recall("cat"))

    def test_tool_correction_and_status(self):
        reply = lm.TOOLS["learn_correction"]("Monday", "Friday")
        self.assertIn("Lesson learned", reply)
        status = lm.learning_memory_status()
        self.assertIn("shared: 1 item(s), 1 of them lessons", status)
        self.assertIn("memory.txt", status)

    def test_tool_persona_partition(self):
        lm.learn_remember("for Ultron's eyes only", persona="ultron")
        self.assertEqual(lm.recall("eyes"), [])  # not in shared
        self.assertEqual(len(lm.recall("eyes", persona="ultron")), 1)
        status = lm.learning_memory_status()
        self.assertIn("private: ultron", status)

    def test_spoken_helpers(self):
        self.assertIn("Remembered", lm.remember_spoken("Solo streams at seven"))
        self.assertIn("already remember", lm.remember_spoken("Solo streams at seven"))
        self.assertIn("seven", lm.recall_spoken("streams"))
        self.assertIn("Forgot 1", lm.forget_spoken("streams"))
        self.assertIn("so I forgot nothing", lm.forget_spoken("streams"))


if __name__ == "__main__":
    unittest.main()
