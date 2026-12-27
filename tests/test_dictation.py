import unittest
from unittest.mock import patch

import dictation


class DictationFormattingTests(unittest.TestCase):
    def test_punctuation_commands(self):
        self.assertEqual(dictation.format_spoken_text("Hello comma world period"), "Hello, world.")
        self.assertEqual(dictation.format_spoken_text("new paragraph"), "\n\n")
        self.assertEqual(dictation.format_spoken_text("question mark"), "?")

    def test_plain_text_gets_trailing_space(self):
        self.assertEqual(dictation.format_spoken_text("Hello there"), "Hello there ")

    def test_empty_text_is_ignored(self):
        self.assertEqual(dictation.format_spoken_text("  "), "")

    def test_insert_uses_clipboard_and_restores_it(self):
        with patch("pyperclip.paste", return_value="old"), patch("pyperclip.copy") as copy, \
             patch("pyautogui.hotkey") as hotkey, patch("dictation.time.sleep"):
            self.assertTrue(dictation.insert_at_cursor("new text"))
        self.assertEqual(copy.call_args_list[0].args[0], "new text")
        self.assertEqual(copy.call_args_list[-1].args[0], "old")
        hotkey.assert_called_once_with("ctrl", "v")


if __name__ == "__main__":
    unittest.main()
