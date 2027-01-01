"""Item G: calling — call-on-finish decisions respect the toggle and the
per-task choice, quick tasks don't ring unless asked, and a finished task
creates a call record. The phone link is faked; no real call is placed."""
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_TMP = tempfile.mkdtemp(prefix="jarvis-calling-test-")
os.environ["JARVIS_CALLING_SETTINGS"] = str(Path(_TMP) / "calling.json")

import call_on_finish  # noqa: E402


class _FakePhone:
    def __init__(self):
        self.calls = []

    def online(self):
        return True

    def phone_call(self, message):
        self.calls.append(message)
        return "Calling your phone now."


class CallingTest(unittest.TestCase):
    def setUp(self):
        call_on_finish._history.clear()
        call_on_finish.set_settings(enabled=True, min_seconds=60)
        self.phone = _FakePhone()
        fake = types.SimpleNamespace(online=self.phone.online,
                                     phone_call=self.phone.phone_call)
        self._patch = mock.patch.dict(sys.modules, {"phone": fake})
        self._patch.start()

    def tearDown(self):
        self._patch.stop()

    def test_quick_task_no_call_unless_asked(self):
        will, _why = call_on_finish.should_call(duration_s=5, call_me=None)
        self.assertFalse(will)
        decision = call_on_finish.notify_task_done("quick thing", "done", duration_s=5)
        self.assertFalse(decision["will_call"])
        self.assertEqual(self.phone.calls, [])

    def test_long_task_calls_and_records(self):
        decision = call_on_finish.notify_task_done("big build", "finished fine",
                                                   duration_s=3600)
        self.assertTrue(decision["will_call"])
        # delivery happens on a thread; wait for the record to settle
        import time
        for _ in range(50):
            rows = call_on_finish.history()
            if rows and rows[0]["status"] == "called":
                break
            time.sleep(0.1)
        self.assertEqual(len(self.phone.calls), 1)
        self.assertIn("big build", self.phone.calls[0])
        self.assertEqual(call_on_finish.history()[0]["status"], "called")

    def test_per_task_opt_out_and_toggle(self):
        will, _ = call_on_finish.should_call(duration_s=3600, call_me=False)
        self.assertFalse(will)
        call_on_finish.set_settings(enabled=False)
        will, _ = call_on_finish.should_call(duration_s=3600, call_me=True)
        self.assertFalse(will)  # master toggle wins
        call_on_finish.set_settings(enabled=True)
        will, _ = call_on_finish.should_call(duration_s=1, call_me=True)
        self.assertTrue(will)  # explicit ask beats the minimum-time rule

    def test_call_in_creates_task_and_callback(self):
        ran = []

        def fake_run(text):
            ran.append(text)
            return "the answer"
        with mock.patch.object(call_on_finish, "_run_agent_text", fake_run):
            thread = call_on_finish.start_agent_task("check my storage", call_me=True)
            thread.join(timeout=10)
        self.assertEqual(ran, ["check my storage"])
        rows = call_on_finish.history()
        self.assertTrue(any(r["kind"] == "finish" for r in rows))


if __name__ == "__main__":
    unittest.main()
