"""Tests for voice delivery: voice_delivery.py.

Covers the per-persona delivery settings (emotion dial, default
emotion, rate/pitch scales) and their persistence, the performed-beat
parser ([sigh], [laugh], [whisper] spans), the delivery plan maths
(intensity blending, whisper slowdown, pause segments), and the
tools. State is isolated with JARVIS_VOICE_DELIVERY into a temp
folder. No audio, no network, no engines.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_TMP = tempfile.mkdtemp(prefix="jarvis-voice-delivery-")
_SETTINGS = str(Path(_TMP) / "voice_delivery.json")
_SAVED = os.environ.get("JARVIS_VOICE_DELIVERY")
os.environ["JARVIS_VOICE_DELIVERY"] = _SETTINGS

import voice_delivery  # noqa: E402


def tearDownModule():
    if _SAVED is None:
        os.environ.pop("JARVIS_VOICE_DELIVERY", None)
    else:
        os.environ["JARVIS_VOICE_DELIVERY"] = _SAVED


class SettingsTests(unittest.TestCase):
    def setUp(self):
        if os.path.exists(_SETTINGS):
            os.remove(_SETTINGS)

    def test_defaults_ship_per_persona(self):
        self.assertEqual(voice_delivery.get_delivery("ultron")["emotion"], "dry")
        self.assertEqual(voice_delivery.get_delivery("ultron")["intensity"], 0.7)
        self.assertEqual(voice_delivery.get_delivery("sage")["emotion"], "calm")
        self.assertEqual(voice_delivery.get_delivery("nona")["emotion"], "gentle")
        unknown = voice_delivery.get_delivery("nobody")
        self.assertEqual(unknown, voice_delivery.NEUTRAL)

    def test_set_and_persist(self):
        voice_delivery.set_delivery("friday", intensity=0.9, emotion="dramatic")
        merged = voice_delivery.get_delivery("friday")
        self.assertEqual(merged["intensity"], 0.9)
        self.assertEqual(merged["emotion"], "dramatic")
        self.assertEqual(merged["rate"], 1.0)  # untouched default survives
        # A fresh read from disk sees it too (the file is the state).
        self.assertTrue(os.path.exists(_SETTINGS))
        other = voice_delivery.get_delivery("jarvis")
        self.assertEqual(other["emotion"], "warm")

    def test_validation(self):
        with self.assertRaises(ValueError):
            voice_delivery.set_delivery("friday", emotion="shouty")
        with self.assertRaises(ValueError):
            voice_delivery.set_delivery("friday", intensity=1.5)
        with self.assertRaises(ValueError):
            voice_delivery.set_delivery("friday", rate=0.1)
        with self.assertRaises(ValueError):
            voice_delivery.set_delivery("", emotion="calm")
        with self.assertRaises(ValueError):
            voice_delivery.set_delivery("friday")


class BeatParserTests(unittest.TestCase):
    def test_plain_line_is_one_segment(self):
        self.assertEqual(voice_delivery.parse_beats("Hello Solo."),
                         [{"beat": None, "text": "Hello Solo."}])

    def test_whisper_span(self):
        segs = voice_delivery.parse_beats(
            "Listen. [whisper] This part is quiet. [/whisper] Done.")
        self.assertEqual([s["beat"] for s in segs], [None, "whisper", None])
        self.assertEqual(segs[1]["text"], "This part is quiet.")
        self.assertEqual(voice_delivery.plain_text(
            "Listen. [whisper] This part is quiet. [/whisper] Done."),
            "Listen. This part is quiet. Done.")

    def test_sigh_and_laugh_stand_alone(self):
        segs = voice_delivery.parse_beats("[sigh] Long day. [laugh] But we won.")
        beats = [s["beat"] for s in segs if not s["text"]]
        self.assertEqual(beats, ["sigh", "laugh"])
        words = " ".join(s["text"] for s in segs if s["text"])
        self.assertEqual(words, "Long day. But we won.")

    def test_unknown_tags_are_left_alone(self):
        segs = voice_delivery.parse_beats("Read [chapter 2] aloud.")
        self.assertEqual(len(segs), 1)
        self.assertIn("[chapter 2]", segs[0]["text"])
        self.assertFalse(voice_delivery.has_beats("Read [chapter 2] aloud."))
        self.assertTrue(voice_delivery.has_beats("[sigh] Oh."))


class PlanTests(unittest.TestCase):
    def setUp(self):
        if os.path.exists(_SETTINGS):
            os.remove(_SETTINGS)

    def test_intensity_zero_is_the_plain_style(self):
        voice_delivery.set_delivery("jarvis", intensity=0.0, emotion="dramatic")
        pitch, rate = voice_delivery.effective("jarvis", 1.1, 200)
        self.assertAlmostEqual(pitch, 1.1)
        self.assertAlmostEqual(rate, 200)

    def test_emotion_blends_with_intensity(self):
        voice_delivery.set_delivery("jarvis", intensity=1.0, emotion="dramatic")
        pitch, rate = voice_delivery.effective("jarvis", 1.0, 100)
        self.assertAlmostEqual(pitch, 1.04)
        self.assertAlmostEqual(rate, 102.0)

    def test_plan_whisper_slows_and_lowers(self):
        # Jarvis default delivery: warm at intensity 0.4 leans the rate
        # to 200 * 0.988 first; the whisper span then takes 85% of it.
        plan = voice_delivery.plan("[whisper] Quiet now.", "jarvis",
                                   base_pitch=1.0, base_rate=200)
        self.assertEqual(len(plan), 1)
        self.assertAlmostEqual(plan[0]["rate"], 200 * 0.988 * 0.85, places=3)
        self.assertLess(plan[0]["pitch"], 1.0)

    def test_plan_sigh_becomes_a_pause(self):
        plan = voice_delivery.plan("[sigh] Long day.", "jarvis",
                                   base_pitch=1.0, base_rate=185)
        self.assertEqual(plan[0]["text"], "")
        self.assertEqual(plan[0]["pause_ms"], 350)
        self.assertEqual(plan[1]["text"], "Long day.")

    def test_plan_plain_line_single_segment(self):
        plan = voice_delivery.plan("Hello.", "wren", base_pitch=1.04,
                                   base_rate=168)
        self.assertEqual(len(plan), 1)
        self.assertEqual(plan[0]["text"], "Hello.")
        self.assertEqual(plan[0]["pause_ms"], 0)


class ToolAndEngineTests(unittest.TestCase):
    def setUp(self):
        if os.path.exists(_SETTINGS):
            os.remove(_SETTINGS)

    def test_expressive_engine_is_honest(self):
        # Chatterbox is not installed in this environment; if it ever
        # is, the only other honest answer is its name.
        self.assertIn(voice_delivery.expressive_engine(), (None, "chatterbox"))

    def test_status_tool_names_the_fallback(self):
        text = voice_delivery.voice_delivery_status("sage")
        self.assertIn("Sage", text)
        self.assertIn("calm", text)
        if voice_delivery.expressive_engine() is None:
            self.assertIn("none installed", text)

    def test_set_tool_round_trip(self):
        out = voice_delivery.voice_delivery_set(
            persona="nona", intensity="0.8", emotion="warm")
        self.assertIn("Nona", out)
        self.assertEqual(voice_delivery.get_delivery("nona")["intensity"], 0.8)
        bad = voice_delivery.voice_delivery_set(persona="nona", emotion="loud")
        self.assertIn("Unknown emotion", bad)


if __name__ == "__main__":
    unittest.main()
