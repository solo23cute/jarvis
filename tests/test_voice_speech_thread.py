"""Item C: speech runs on ONE dedicated thread that owns its pyttsx3
engine; speak() reports success/failure honestly instead of swallowing."""
import sys
import threading
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import voice  # noqa: E402


class _FakeEngine:
    def __init__(self, log):
        self.log = log
        self.thread_ids = set()

    def setProperty(self, name, value):
        pass

    def getProperty(self, name):
        return []

    def say(self, text):
        self.thread_ids.add(threading.get_ident())
        self.log.append(text)

    def runAndWait(self):
        pass

    def stop(self):
        pass


class VoiceSpeechThreadTest(unittest.TestCase):
    def setUp(self):
        self._saved = sys.modules.get("pyttsx3")
        self.log = []
        engine = _FakeEngine(self.log)
        fake = types.ModuleType("pyttsx3")
        fake.init = lambda *a, **k: engine
        self.engine = engine
        sys.modules["pyttsx3"] = fake
        voice._engine = None
        voice._engine_reset.set()

    def tearDown(self):
        if self._saved is None:
            sys.modules.pop("pyttsx3", None)
        else:
            sys.modules["pyttsx3"] = self._saved
        voice._engine = None

    def test_speak_true_and_engine_on_one_thread(self):
        self.assertTrue(voice.speak("Hello from the test."))
        self.assertEqual(voice.last_speech_error(), "")
        self.assertTrue(any("Hello from the test." in line for line in self.log))
        # every line the engine spoke happened on ONE thread: its own
        self.assertEqual(len(self.engine.thread_ids), 1)
        self.assertNotIn(threading.get_ident(), self.engine.thread_ids)

    def test_speak_failure_is_reported_not_swallowed(self):
        fake = types.ModuleType("pyttsx3")

        def boom(*a, **k):
            raise RuntimeError("no audio device")
        fake.init = boom
        sys.modules["pyttsx3"] = fake
        voice._engine = None
        voice._engine_reset.set()
        self.assertFalse(voice.speak("This cannot be heard."))
        self.assertIn("no audio device", voice.last_speech_error())


if __name__ == "__main__":
    unittest.main()
