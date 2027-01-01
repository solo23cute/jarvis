"""Item D: computer_check — storage / GPU / CPU-RAM / email status,
graceful when a source is missing (no nvidia-smi, Gmail not connected)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import computer_check  # noqa: E402


class ComputerCheckTest(unittest.TestCase):
    def test_status_keys_present(self):
        status = computer_check.status()
        for key in ("computer", "cpu_ram", "storage", "gpu", "email"):
            self.assertIn(key, status)
        self.assertTrue(status["storage"])  # at least the data drive row
        self.assertIn("cores", status["cpu_ram"])

    def test_gpu_graceful_without_nvidia_smi(self):
        with mock.patch.object(computer_check.shutil, "which", return_value=None):
            gpu = computer_check._gpu()
        self.assertIn("note", gpu)  # honest note, not a fake GPU name

    def test_email_graceful_when_not_connected(self):
        status = computer_check.status()
        mail = status["email"]
        self.assertIn("connected", mail)
        if not mail["connected"]:
            self.assertTrue(mail.get("note"))  # says what to do, never invents mail

    def test_report_is_plain_text(self):
        text = computer_check.report()
        self.assertIn("Storage", text)
        self.assertIn("GPU", text)


if __name__ == "__main__":
    unittest.main()
