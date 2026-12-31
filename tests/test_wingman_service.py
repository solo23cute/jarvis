import threading
import unittest
from unittest.mock import patch
import desktop_agent
import wingman_service


class WingmanServiceTests(unittest.TestCase):
    def setUp(self):
        with wingman_service._lock:
            wingman_service._thread = None
            wingman_service._state.update(status="idle", task="", last_message="", updated_at=0)
        desktop_agent.stop_event.clear()

    def test_requires_explicit_approval(self):
        with patch.object(desktop_agent, "run_task") as run:
            result = wingman_service.start("Open my project", confirmed=False)
        self.assertTrue(result["needsConfirmation"])
        run.assert_not_called()

    def test_rejects_empty_or_oversized_tasks(self):
        self.assertFalse(wingman_service.start("", confirmed=True)["ok"])
        self.assertFalse(wingman_service.start("x" * 1001, confirmed=True)["ok"])

    def test_runs_after_approval_and_reports_status(self):
        entered, release = threading.Event(), threading.Event()
        def fake_run(task, say, mode=None, **kwargs):
            entered.set()
            release.wait(1)
        with patch.object(desktop_agent, "run_task", side_effect=fake_run):
            result = wingman_service.start("Inspect the build", confirmed=True)
            self.assertTrue(result["ok"])
            self.assertTrue(entered.wait(1))
            self.assertTrue(wingman_service.status()["running"])
            self.assertEqual(wingman_service.status()["task"], "Inspect the build")
            release.set()
            wingman_service._thread.join(1)
        self.assertEqual(wingman_service.status()["status"], "completed")

    def test_stop_requests_cooperative_shutdown(self):
        entered = threading.Event()
        def fake_run(task, say, mode=None, **kwargs):
            entered.set()
            while not desktop_agent.stop_event.wait(0.01):
                pass
            raise desktop_agent.StopRequested()
        with patch.object(desktop_agent, "run_task", side_effect=fake_run):
            result = wingman_service.start("Wait for stop", confirmed=True)
            self.assertTrue(result["ok"])
            self.assertTrue(entered.wait(1))
            self.assertEqual(wingman_service.stop()["status"], "stopping")
            wingman_service._thread.join(1)
        self.assertEqual(wingman_service.status()["status"], "stopped")


if __name__ == "__main__":
    unittest.main()
