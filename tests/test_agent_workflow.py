"""Tests that the shared autonomous engineering workflow reaches every persona."""
import unittest
from pathlib import Path
from unittest.mock import patch

import agent
import brain
import lilbear_brain
import personas
from agent_workflow import AGENT_WORKFLOW_PROMPT


class AgentWorkflowTests(unittest.TestCase):
    def test_shared_workflow_defines_inspect_plan_implement_test_review(self):
        for phrase in ("Inspect the actual repository", "Make a concise",
                       "Implement the smallest", "Run focused tests",
                       "Review the final diff", "Ask the user before"):
            self.assertIn(phrase, AGENT_WORKFLOW_PROMPT)

    def test_default_jarvis_receives_workflow(self):
        prompt = agent._system_message(brain.system_prompt())["content"]
        self.assertIn("You are Jarvis", prompt)
        self.assertIn("REPOSITORY AGENT WORKFLOW", prompt)

    def test_every_registered_persona_keeps_identity_and_receives_workflow(self):
        repo_personas = Path(__file__).resolve().parents[1] / "personas"
        with patch.object(personas, "definitions_dir", return_value=repo_personas):
            registry = personas.all_personas()
            expected = {
                "jarvis", "ultron", "friday", "lilbear", "edith", "vision",
                "karen", "oracle", "gecko", "veronica", "forge", "heimdall", "agata"
            }
            self.assertTrue(expected.issubset(set(registry)))
            for persona_id, definition in registry.items():
                if persona_id == "lilbear":
                    base = lilbear_brain.system_prompt()
                else:
                    base = personas.system_prompt(persona_id)
                prompt = agent._system_message(base)["content"]
                self.assertIn("REPOSITORY AGENT WORKFLOW", prompt, persona_id)
                if definition.get("prompt"):
                    self.assertIn(definition["prompt"].splitlines()[0], prompt, persona_id)

    def test_creative_brain_has_its_own_identity_and_shared_workflow(self):
        import creative_brain
        prompt = creative_brain.system_prompt()
        self.assertIn("You are Creative Brain", prompt)
        self.assertIn("REPOSITORY AGENT WORKFLOW", prompt)
        self.assertIn("shared Jarvis engine", prompt)


if __name__ == "__main__":
    unittest.main()
