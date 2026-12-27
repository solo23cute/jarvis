import unittest

import desktop_agent


class WingmanModeTests(unittest.TestCase):
    def test_wingman_is_a_supported_mode(self):
        self.assertIn("wingman", desktop_agent.MODES)
        self.assertEqual(desktop_agent.normalize_mode("Wingman"), "wingman")
        self.assertIn("voice-led", desktop_agent.MODE_LABELS["wingman"])

    def test_guide_and_dry_run_remain_distinct(self):
        self.assertEqual(desktop_agent.normalize_mode("guide"), "guide")
        self.assertEqual(desktop_agent.normalize_mode("dry-run"), "dry_run")


if __name__ == "__main__":
    unittest.main()
