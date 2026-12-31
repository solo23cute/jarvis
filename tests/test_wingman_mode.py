import unittest
import desktop_agent


class WingmanModeTests(unittest.TestCase):
    def test_wingman_is_a_supported_mode(self):
        self.assertEqual(desktop_agent.normalize_mode("wingman"), "wingman")
        self.assertIn("Wingman", desktop_agent.MODE_LABELS["wingman"])

    def test_wingman_alias_is_normalized(self):
        self.assertEqual(desktop_agent.normalize_mode("Wing Man"), "wingman")


if __name__ == "__main__":
    unittest.main()
