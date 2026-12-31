import unittest
from walkthrough import parse_steps


class WalkthroughParserTests(unittest.TestCase):
    def test_target_marker_is_parsed_without_losing_spoken_instruction(self):
        steps = parse_steps("STEP: Click the File menu | TARGET: File menu")
        self.assertEqual(steps, [{"say": "Click the File menu", "target": "File menu"}])

    def test_legacy_double_colon_and_pipe_forms_still_work(self):
        self.assertEqual(parse_steps("Click Save :: Save")[0],
                         {"say": "Click Save", "target": "Save"})
        self.assertEqual(parse_steps("Click Save | Save")[0],
                         {"say": "Click Save", "target": "Save"})

    def test_voice_only_step_is_preserved(self):
        self.assertEqual(parse_steps("Press Enter")[0],
                         {"say": "Press Enter", "target": ""})


if __name__ == "__main__":
    unittest.main()
