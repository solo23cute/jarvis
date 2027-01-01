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

    def test_each_brain_has_distinct_prompt(self):
        prompts = {
            key: specialist_brains.specialist_prompt(key)
            for key in specialist_brains._SPECIALISTS
        }
        self.assertEqual(len(set(prompts.values())), len(prompts))
        self.assertIn("Engineering Brain", prompts["engineering"])
        self.assertIn("Research Brain", prompts["research"])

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
        self.assertGreaterEqual(status["count"], 10)


if __name__ == "__main__":
    unittest.main()
