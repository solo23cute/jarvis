"""Voiceprint enrolment + matching (Solo, 2027-01-02).

Synthetic "voices": sums of harmonics with different fundamentals
and formant bands. Enrolling voice A must match a fresh A clip and
reject voice B. No audio hardware, no network, no model files.
"""
import math
import os
import struct
import sys
import tempfile
import unittest
import wave
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_TMP = tempfile.mkdtemp(prefix="jarvis-voiceprint-")
os.environ["JARVIS_VOICEPRINT"] = str(Path(_TMP) / "voiceprint.json")

import voiceprint  # noqa: E402


def _wav(voice, seconds=1.4, rate=16000, jitter=0.0):
    f0, formants = voice
    out = BytesIO()
    with wave.open(out, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        frames = bytearray()
        total = int(seconds * rate)
        for n in range(total):
            t = n / rate
            v = 0.0
            for h in range(1, 7):
                freq = f0 * h * (1.0 + jitter * math.sin(2 * math.pi * 2.3 * t + h))
                amp = 0.55 / h
                for centre, gain in formants:
                    amp *= 1.0 + gain * math.exp(-((freq - centre) ** 2) / (2 * 260 ** 2))
                v += amp * math.sin(2 * math.pi * freq * t)
            v *= 0.5 + 0.28 * math.sin(2 * math.pi * 3.1 * t)  # syllable-ish swell
            frames += struct.pack("<h", int(max(-1.0, min(1.0, v * 0.5)) * 32767))
        wf.writeframes(bytes(frames))
    return out.getvalue()


VOICE_A = (110.0, [(750.0, 2.4), (1150.0, 1.7), (2600.0, 0.5)])
VOICE_B = (205.0, [(480.0, 2.2), (2400.0, 2.0), (900.0, 0.4)])


class VoiceprintTest(unittest.TestCase):
    def setUp(self):
        voiceprint.clear()

    def test_not_enrolled_first(self):
        result = voiceprint.verify(_wav(VOICE_A))
        self.assertFalse(result["enrolled"])
        self.assertIsNone(result["score"])
        self.assertIn("No voiceprint yet", voiceprint.match_line(result))

    def test_enroll_then_match_and_reject(self):
        for i in range(3):
            status = voiceprint.enroll(_wav(VOICE_A, jitter=0.004 * (i + 1)))
        self.assertTrue(status["enrolled"])
        self.assertEqual(status["samples"], 3)

        same = voiceprint.verify(_wav(VOICE_A, jitter=0.009))
        self.assertTrue(same["enrolled"])
        self.assertIsNotNone(same["score"])
        self.assertTrue(same["match"], same)

        other = voiceprint.verify(_wav(VOICE_B, jitter=0.004))
        self.assertIsNotNone(other["score"])
        self.assertLess(other["score"], same["score"])
        self.assertFalse(other["match"], other)
        self.assertIn("NOT sound like Lady Bear",
                      voiceprint.match_line(other))

    def test_quiet_clip_says_so(self):
        voiceprint.enroll(_wav(VOICE_A))
        out = BytesIO()
        with wave.open(out, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(b"\x00\x00" * 16000)  # one second of silence
        result = voiceprint.verify(out.getvalue())
        self.assertTrue(result["enrolled"])
        self.assertIsNone(result["score"])

    def test_clear(self):
        voiceprint.enroll(_wav(VOICE_A))
        self.assertTrue(voiceprint.status()["enrolled"])
        voiceprint.clear()
        self.assertFalse(voiceprint.status()["enrolled"])


if __name__ == "__main__":
    unittest.main()
