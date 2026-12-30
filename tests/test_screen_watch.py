"""Live screen watch: tests with fake capture frames and a fake vision model.

The fakes sit exactly on screen_watch's seams: capture returns a tiny
stand-in frame (no display needed), describe returns scripted replies,
and speak records instead of talking. The privacy rules are tested, not
just the happy path: a plain look saves nothing, a watch only runs when
started, announces itself, and stops when told.
"""
import contextlib
import importlib
import json
import os
import sys
import tempfile
import threading
import time
import unittest

import screen_watch


class FakeImage:
    """The smallest stand-in for a captured frame."""

    def __init__(self):
        self.saved_to = []

    def save(self, path):
        self.saved_to.append(path)
        with open(path, "wb") as f:
            f.write(b"fake-png")


class ScreenWatchTestBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.state_file = os.path.join(self.tmp, "screen_watch.json")
        self.old_env = os.environ.get("JARVIS_SCREEN_WATCH")
        os.environ["JARVIS_SCREEN_WATCH"] = self.state_file
        self.spoken = []
        self.prompts = []
        screen_watch.capture_screen = lambda: (FakeImage(), 1.0)
        screen_watch.speak_text = self.spoken.append
        screen_watch.MIN_INTERVAL = 0  # let test watches tick fast

    def tearDown(self):
        try:
            screen_watch.screen_watch_stop()
        except Exception:
            pass
        thread = screen_watch._session.get("thread")
        if thread is not None:
            thread.join(timeout=5)
        screen_watch._reset_session()
        screen_watch.capture_screen = None
        screen_watch.describe_screen = None
        screen_watch.speak_text = None
        if self.old_env is None:
            os.environ.pop("JARVIS_SCREEN_WATCH", None)
        else:
            os.environ["JARVIS_SCREEN_WATCH"] = self.old_env

    def script_describe(self, replies):
        """A fake vision model that answers with the scripted replies."""
        answers = list(replies)

        def describe(question, image):
            self.prompts.append(question)
            if len(answers) > 1:
                return answers.pop(0)
            return answers[0]

        screen_watch.describe_screen = describe

    def wait_for(self, predicate, timeout=10.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if predicate():
                return True
            time.sleep(0.05)
        return predicate()


class LookTests(ScreenWatchTestBase):
    def test_look_describes_the_screen(self):
        self.script_describe(["A game menu is open. Nothing looks wrong."])
        out = screen_watch.screen_look()
        self.assertIn("game menu is open", out)
        self.assertIn("Describe what is on this screen", self.prompts[0])

    def test_look_with_a_question_asks_that_question(self):
        self.script_describe(["The save button is top right."])
        out = screen_watch.screen_look("where is the save button?")
        self.assertIn("save button", out)
        self.assertEqual(self.prompts[0], "where is the save button?")

    def test_look_strips_the_point_tag(self):
        self.script_describe(["The game is open. [POINT:10,20:game icon]"])
        out = screen_watch.screen_look()
        self.assertEqual(out, "The game is open.")

    def test_look_saves_nothing_by_default(self):
        import config
        shots = os.path.join(self.tmp, "shots")
        old = config.SCREENSHOT_DIR
        config.SCREENSHOT_DIR = type(old)(shots)
        try:
            self.script_describe(["A desktop."])
            screen_watch.screen_look()
            self.assertFalse(os.path.exists(shots))
        finally:
            config.SCREENSHOT_DIR = old

    def test_look_keep_saves_the_frame(self):
        import config
        shots = os.path.join(self.tmp, "shots")
        old = config.SCREENSHOT_DIR
        config.SCREENSHOT_DIR = type(old)(shots)
        try:
            self.script_describe(["A desktop."])
            out = screen_watch.screen_look(keep=True)
            self.assertIn("saved that screenshot", out)
            files = os.listdir(shots)
            self.assertEqual(len(files), 1)
            self.assertTrue(files[0].endswith(".png"))
        finally:
            config.SCREENSHOT_DIR = old

    def test_look_capture_failure_is_plain(self):
        def boom():
            raise RuntimeError("no display")
        screen_watch.capture_screen = boom
        out = screen_watch.screen_look()
        self.assertIn("couldn't grab the screen", out)

    def test_look_model_failure_is_plain(self):
        def boom(question, image):
            raise RuntimeError("ollama down")
        screen_watch.describe_screen = boom
        out = screen_watch.screen_look()
        self.assertIn("vision model did not answer", out)


class WatchTests(ScreenWatchTestBase):
    def test_start_needs_a_condition(self):
        out = screen_watch.screen_watch_start("")
        self.assertIn("Tell me what to watch for", out)
        self.assertIn("Not watching", screen_watch.screen_watch_status())

    def test_watch_announces_itself_and_records_state(self):
        self.script_describe(["NO, still downloading."])
        out = screen_watch.screen_watch_start("the download is finished",
                                              interval_seconds=1)
        self.assertIn("Watching your screen", out)
        self.assertTrue(any("watching your screen now" in s
                            for s in self.spoken))
        with open(self.state_file, encoding="utf-8") as f:
            state = json.load(f)
        self.assertTrue(state["watching"])
        self.assertEqual(state["condition"], "the download is finished")
        status = screen_watch.screen_watch_status()
        self.assertIn("watching your screen", status)
        screen_watch.screen_watch_stop()

    def test_watch_alerts_the_moment_it_happens_then_stops(self):
        self.script_describe([
            "NO, the bar is at half.",
            "NO, still going.",
            "YES, the download is finished.",
        ])
        screen_watch.screen_watch_start("the download is finished",
                                        interval_seconds=1)
        found = self.wait_for(lambda: bool(screen_watch._session["alert"]))
        self.assertTrue(found, "watch never raised its alert")
        self.assertTrue(self.wait_for(
            lambda: not screen_watch._session["running"]))
        self.assertTrue(any("download is finished" in s for s in self.spoken))
        status = screen_watch.screen_watch_status()
        self.assertIn("did see it", status)
        with open(self.state_file, encoding="utf-8") as f:
            state = json.load(f)
        self.assertFalse(state["watching"])
        self.assertIn("download is finished", state["alert"])

    def test_watch_stop_by_hand(self):
        self.script_describe(["NO, nothing yet."])
        screen_watch.screen_watch_start("an error pops up",
                                        interval_seconds=1)
        self.assertTrue(self.wait_for(
            lambda: screen_watch._session["checks"] >= 1))
        out = screen_watch.screen_watch_stop()
        self.assertIn("had not happened yet", out)
        self.assertTrue(self.wait_for(
            lambda: not screen_watch._session["running"]))
        self.assertTrue(any("Stopped watching" in s for s in self.spoken))

    def test_second_watch_refused_while_one_runs(self):
        self.script_describe(["NO, nothing yet."])
        screen_watch.screen_watch_start("first thing", interval_seconds=1)
        out = screen_watch.screen_watch_start("second thing",
                                              interval_seconds=1)
        self.assertIn("already watching", out)
        screen_watch.screen_watch_stop()

    def test_watch_gives_up_after_repeated_failures(self):
        def boom():
            raise RuntimeError("no display")
        screen_watch.capture_screen = boom
        screen_watch.screen_watch_start("anything", interval_seconds=1)
        self.assertTrue(self.wait_for(
            lambda: not screen_watch._session["running"]))
        status = screen_watch.screen_watch_status()
        self.assertIn("stopped because", status)

    def test_status_when_never_watched(self):
        out = screen_watch.screen_watch_status()
        self.assertTrue(out.startswith("Not watching"))
        self.assertIn("only looks at your screen when you ask", out)


class ScreenWatchRegistrationTests(unittest.TestCase):
    def test_tools_registered(self):
        # Same parked-fake swap pattern as the knowledge pack tests:
        # test_second_brain.py parks fake brain/tools/assistant modules.
        @contextlib.contextmanager
        def real_modules(*names):
            parked = {}
            try:
                for name in names:
                    mod = sys.modules.get(name)
                    if mod is not None and getattr(mod, "__file__", None) is not None:
                        continue
                    parked[name] = mod
                    sys.modules.pop(name, None)
                yield {name: importlib.import_module(name) for name in names}
            finally:
                for name, mod in parked.items():
                    if mod is None:
                        sys.modules.pop(name, None)
                    else:
                        sys.modules[name] = mod

        with real_modules("brain", "tools", "assistant") as mods:
            tools = mods["tools"]
            for name in ("screen_look", "screen_watch_start",
                         "screen_watch_stop", "screen_watch_status"):
                self.assertIn(name, tools.TOOLS)


if __name__ == "__main__":
    unittest.main()
