import unittest

import uncensored_ecosystem
import tools


class UncensoredEcosystemTests(unittest.TestCase):
    def test_catalog_mentions_major_open_projects(self):
        result = uncensored_ecosystem.uncensored_ai_ecosystem()
        for name in ("OpenHoof", "Ship-Systems/Jarvis", "Jarvis Workshop",
                     "OpenJarvis", "Open.Jarvis", "PersonalJarvis"):
            with self.subTest(project=name):
                self.assertIn(name, result)

    def test_creative_policy_keeps_freedom_and_execution_boundaries(self):
        result = uncensored_ecosystem.creative_freedom_policy()
        self.assertIn("adult fictional themes", result)
        self.assertIn("dark humor", result)
        self.assertIn("authorized security education", result)
        self.assertIn("real-world harm", result)
        self.assertIn("user approval", result)

    def test_tools_registered(self):
        self.assertIn("uncensored_ai_ecosystem", tools.TOOLS)
        self.assertIn("creative_freedom_policy", tools.TOOLS)


if __name__ == "__main__":
    unittest.main()
