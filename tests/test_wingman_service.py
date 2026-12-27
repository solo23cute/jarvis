import threading
import unittest
from unittest.mock import patch

import desktop_agent
import wingman_service


class WingmanServiceTests(unittest.TestCase):
    def setUp(self):
        wingman_service.stop()
        with wingman_service._lock:
            wingman_service._thread = None
            wingman_service._state.update(status="idle", task="", last_message="", updated_at=0)

    def test_task_requires_explicit_confirmation(self):
        with patch.object(desktop_agent, "run_task") as run:
            result = wingman_service.start("Open settings", confirmed=False)
        self.assertTrue(result["needsConfirmation"])
        run.assert_not_called()

    def test_task_is_bounded_and_nonempty(self):
        self.assertFalse(wingman_service.start("", confirmed=True)["ok"])
        self.assertFalse(wingman_service.start("x" * 1001, confirmed=True)["ok"])

    def test_active_task_prevents_second_task(self):
        entered = threading.Event()
        release = threading.Event()

        def hold_task(*args, **kwargs):
            entered.set()
            release.wait(timeout=2)

        with patch.object(desktop_agent, "run_task", side_effect=hold_task):
            first = wingman_service.start("Open settings", confirmed=True)
            self.assertTrue(first["ok"])
            self.assertTrue(entered.wait(timeout=1), "worker should enter the mocked task")
            second = wingman_service.start("Open browser", confirmed=True)
            self.assertTrue(second.get("busy"))
            release.set()
            worker = wingman_service._thread
            worker.join(timeout=1)
            self.assertFalse(worker.is_alive())


if __name__ == "__main__":
    unittest.main()
