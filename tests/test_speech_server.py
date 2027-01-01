"""Tests for the house speech server: speech_server.py.

Covers the OpenAI-shaped API (models / transcriptions / speech) with
fake engines injected through the module's test seam — a tiny real
WAV generator for a mouth and a fixed-answer ear — plus the honest
no-engine path against forced-empty registries (this environment has
no speech engines installed, which is exactly the case the 503s
exist for), and one real HTTP round-trip on an ephemeral port.

No network beyond loopback, no real audio engines.
"""
import base64
import io
import json
import sys
import threading
import unittest
import urllib.request
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import speech_server  # noqa: E402


def _tiny_wav(seconds=0.05, rate=8000):
    out = io.BytesIO()
    with wave.open(out, "wb") as dst:
        dst.setnchannels(1)
        dst.setsampwidth(2)
        dst.setframerate(rate)
        dst.writeframes(b"\x00\x00" * int(rate * seconds))
    return out.getvalue()


def _fake_mouth(text, pitch, rate):
    return _tiny_wav()


def _fake_ear(wav_bytes):
    return "hello solo"


def _wav_seconds(data):
    with wave.open(io.BytesIO(data), "rb") as src:
        return src.getnframes() / src.getframerate()


class ForcedEngines:
    def __enter__(self):
        self.saved = (speech_server._FORCED_TRANSCRIBERS,
                      speech_server._FORCED_SYNTHESIZERS)
        speech_server._FORCED_TRANSCRIBERS = [("fake-ear", _fake_ear)]
        speech_server._FORCED_SYNTHESIZERS = [("fake-mouth", _fake_mouth)]
        return self

    def __exit__(self, *_exc):
        (speech_server._FORCED_TRANSCRIBERS,
         speech_server._FORCED_SYNTHESIZERS) = self.saved


class ApiTests(unittest.TestCase):
    def test_models_lists_only_live_engines(self):
        with ForcedEngines():
            status, ctype, body = speech_server._handle(
                "GET", "/v1/models", b"", "")
            self.assertEqual(status, 200)
            data = json.loads(body)
            ids = {m["id"] for m in data["data"]}
            self.assertEqual(ids, {"whisper-fake-ear", "tts-fake-mouth"})

    def test_transcription_json_body(self):
        with ForcedEngines():
            body = json.dumps(
                {"audio": base64.b64encode(b"wav-bytes").decode()}).encode()
            status, _ctype, out = speech_server._handle(
                "POST", "/v1/audio/transcriptions", body, "application/json")
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(out)["text"], "hello solo")

    def test_transcription_multipart_body(self):
        with ForcedEngines():
            boundary = "----shelftest"
            body = (
                ("--%s\r\n" % boundary).encode()
                + b'Content-Disposition: form-data; name="file"; '
                  b'filename="clip.wav"\r\n\r\n'
                + b"wav-bytes"
                + ("\r\n--%s--\r\n" % boundary).encode())
            status, _ctype, out = speech_server._handle(
                "POST", "/v1/audio/transcriptions", body,
                "multipart/form-data; boundary=%s" % boundary)
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(out)["text"], "hello solo")

    def test_transcription_without_audio_is_a_400(self):
        with ForcedEngines():
            status, _ctype, out = speech_server._handle(
                "POST", "/v1/audio/transcriptions", b"{}", "application/json")
            self.assertEqual(status, 400)

    def test_speech_returns_wav_and_pauses_for_a_sigh(self):
        with ForcedEngines():
            plain = speech_server._handle(
                "POST", "/v1/audio/speech",
                json.dumps({"input": "Hello Solo."}).encode(),
                "application/json")
            sighed = speech_server._handle(
                "POST", "/v1/audio/speech",
                json.dumps({"input": "[sigh] Hello Solo."}).encode(),
                "application/json")
            self.assertEqual(plain[0], 200)
            self.assertEqual(plain[1], "audio/wav")
            # The sigh costs a 350 ms pause of real silence in the audio.
            self.assertAlmostEqual(
                _wav_seconds(sighed[2]) - _wav_seconds(plain[2]), 0.35,
                delta=0.02)

    def test_unknown_path_is_a_404(self):
        status, _c, _b = speech_server._handle("GET", "/v1/nope", b"", "")
        self.assertEqual(status, 404)


class NoEngineTests(unittest.TestCase):
    def test_no_engines_means_honest_503s(self):
        saved = (speech_server._FORCED_TRANSCRIBERS,
                 speech_server._FORCED_SYNTHESIZERS)
        speech_server._FORCED_TRANSCRIBERS = []
        speech_server._FORCED_SYNTHESIZERS = []
        try:
            status, _c, body = speech_server._handle(
                "GET", "/v1/models", b"", "")
            self.assertEqual(json.loads(body)["data"], [])
            status, _c, body = speech_server._handle(
                "POST", "/v1/audio/transcriptions",
                json.dumps({"audio": base64.b64encode(b"x").decode()}).encode(),
                "application/json")
            self.assertEqual(status, 503)
            self.assertIn("No speech-to-text engine", body.decode())
            status, _c, body = speech_server._handle(
                "POST", "/v1/audio/speech",
                json.dumps({"input": "Hello."}).encode(), "application/json")
            self.assertEqual(status, 503)
            self.assertIn("No text-to-speech engine", body.decode())
        finally:
            (speech_server._FORCED_TRANSCRIBERS,
             speech_server._FORCED_SYNTHESIZERS) = saved

    def test_real_registry_is_capability_based(self):
        # Whatever this machine has (possibly nothing), the registry
        # only ever lists importable engines — it must not raise.
        self.assertIsInstance(speech_server.transcribers(), list)
        self.assertIsInstance(speech_server.synthesizers(), list)


class HttpRoundTripTests(unittest.TestCase):
    def test_server_over_real_http(self):
        with ForcedEngines():
            server = speech_server.make_server("127.0.0.1", 0)
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever,
                                      daemon=True)
            thread.start()
            try:
                with urllib.request.urlopen(
                        "http://127.0.0.1:%d/v1/models" % port,
                        timeout=5) as resp:
                    data = json.loads(resp.read())
                self.assertEqual(len(data["data"]), 2)
                req = urllib.request.Request(
                    "http://127.0.0.1:%d/v1/audio/speech" % port,
                    data=json.dumps({"input": "Hi."}).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST")
                with urllib.request.urlopen(req, timeout=5) as resp:
                    self.assertEqual(resp.headers.get_content_type(),
                                     "audio/wav")
                    self.assertGreater(len(resp.read()), 44)
            finally:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
