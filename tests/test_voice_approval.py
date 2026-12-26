import unittest

from voice_approval import is_approval, normalize_answer


class VoiceApprovalTests(unittest.TestCase):
    def test_clear_yes_phrases(self):
        for phrase in ("yes", "yes jarvis", "go ahead", "yes, proceed", "approve", "do it"):
            with self.subTest(phrase=phrase):
                self.assertTrue(is_approval(phrase))

    def test_no_and_ambiguous_phrases_fail_closed(self):
        for phrase in ("no", "not sure", "yes but don't", "stop", "cancel", "", "yesterday"):
            with self.subTest(phrase=phrase):
                self.assertFalse(is_approval(phrase))

    def test_normalization(self):
        self.assertEqual(normalize_answer("  YES, Proceed! "), "yes proceed")


if __name__ == "__main__":
    unittest.main()
