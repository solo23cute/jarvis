import unittest
from unittest.mock import patch

import specialist_brains


class SpecialistBrainsTests(unittest.TestCase):
    def test_catalog_has_distinct_specialists(self):
        brains = specialist_brains.list_specialist_brains()
        ids = [item["id"] for item in brains]
        self.assertGreaterEqual(len(ids), 10)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("engineering", ids)
        self.assertIn("security", ids)
        self.assertIn("game_design", ids)
        for brain_id in ("general", "art", "three_d", "animation", "education", "streaming", "app_development", "media_production", "katana", "cortana"):
            self.assertIn(brain_id, ids)

    def test_each_brain_has_distinct_prompt(self):
        prompts = {
            key: specialist_brains.specialist_prompt(key)
            for key in specialist_brains._SPECIALISTS
        }
        self.assertEqual(len(set(prompts.values())), len(prompts))
        self.assertIn("Engineering Brain", prompts["engineering"])
        self.assertIn("Research Brain", prompts["research"])
        self.assertIn("General Knowledge Brain", prompts["general"])
        self.assertIn("Art Brain", prompts["art"])
        self.assertIn("Streaming and Media Brain", prompts["streaming"])\n        self.assertIn("Katana", prompts["katana"])\n        self.assertIn("Cortana", prompts["cortana"])\n        self.assertIn("disciplined", prompts["katana"])\n        self.assertIn("dry humor", prompts["cortana"])

    def test_unknown_brain_is_rejected(self):
        with self.assertRaises(ValueError):
            specialist_brains.specialist_prompt("unknown")

    def test_ask_uses_existing_jarvis_engine(self):
        with patch.object(specialist_brains.brain, "chat", return_value="done") as chat:
            self.assertEqual(specialist_brains.ask_specialist_brain("engineering", "Fix tests"), "done")
        messages = chat.call_args.args[0]
        self.assertIn("senior software engineer", messages[0]["content"])
        self.assertEqual(messages[1]["content"], "Fix tests")

    def test_empty_question_does_not_call_engine(self):
        with patch.object(specialist_brains.brain, "chat") as chat:
            result = specialist_brains.ask_specialist_brain("research", " ")
        chat.assert_not_called()
        self.assertIn("provide a question", result)

    def test_catalog_has_no_paid_or_model_download_requirement(self):
        status = specialist_brains.specialist_brain_status()
        self.assertFalse(status["separate_model_download_required"])
        self.assertFalse(status["paid_unlock_required"])
        self.assertGreaterEqual(status["count"], 20)\n        catalog = {item["id"]: item for item in specialist_brains.list_specialist_brains()}\n        self.assertIn("voice_style", catalog["katana"])\n        self.assertIn("voice_style", catalog["cortana"])


    def test_engineering_brain_includes_shared_autonomous_workflow(self):
        prompt = specialist_brains.specialist_prompt("engineering")
        self.assertIn("REPOSITORY AGENT WORKFLOW", prompt)
        self.assertIn("Run focused tests", prompt)

    def test_private_memory_controls_use_isolated_partition(self):
        with patch.object(specialist_brains.learning_memory, "remember", return_value={"text": "note"}) as remember:
            specialist_brains.remember_for_specialist("research", "note")
        self.assertEqual(remember.call_args.kwargs["partition"], "specialist_research")
        with patch.object(specialist_brains.learning_memory, "recall", return_value=[]) as recall:
            specialist_brains.recall_for_specialist("engineering", "build")
        self.assertEqual(recall.call_args.kwargs["partition"], "specialist_engineering")
        with patch.object(specialist_brains.learning_memory, "forget", return_value=1) as forget:
            specialist_brains.forget_for_specialist("ideation", "old note")
        self.assertEqual(forget.call_args.kwargs["partition"], "specialist_ideation")

    def test_specialist_memory_does_not_accept_unknown_brain(self):
        for fn, args in (
            (specialist_brains.remember_for_specialist, ("unknown", "x")),
            (specialist_brains.recall_for_specialist, ("unknown", "")),
            (specialist_brains.forget_for_specialist, ("unknown", "x")),
        ):
            with self.assertRaises(ValueError):
                fn(*args)


if __name__ == "__main__":
    unittest.main()
