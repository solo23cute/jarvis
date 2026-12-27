import json
import unittest

import openai_voice


class FakeResponse:
    def __init__(self, payload, headers=None):
        self.payload = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


class OpenAIVoiceTests(unittest.TestCase):
    def test_requires_server_side_api_key(self):
        with self.assertRaises(openai_voice.RealtimeVoiceError):
            openai_voice.create_webrtc_session("v=0\\r\\n", api_key="")

    def test_webrtc_session_uses_server_key_and_returns_only_sdp(self):
        captured = {}
        answer = "v=0\\r\\no=- 123 2 IN IP4 127.0.0.1\\r\\ns=-\\r\\nt=0 0\\r\\n"

        def opener(request, timeout):
            captured["authorization"] = request.get_header("Authorization")
            captured["content_type"] = request.get_header("Content-type")
            captured["body"] = request.data.decode("utf-8")
            captured["timeout"] = timeout
            return FakeResponse(answer.encode("utf-8"), {"Location": "/v1/realtime/calls/rtc_test123"})

        result = openai_voice.create_webrtc_session(
            "v=0\\r\\no=- 456 2 IN IP4 127.0.0.1\\r\\ns=-\\r\\nt=0 0\\r\\n",
            api_key="sk-server-secret", opener=opener
        )
        self.assertEqual(captured["authorization"], "Bearer sk-server-secret")
        self.assertIn("multipart/form-data; boundary=", captured["content_type"])
        self.assertIn('name="sdp"', captured["body"])
        self.assertIn('name="session"', captured["body"])
        self.assertIn("request_wingman_task", captured["body"])
        self.assertIn("request_phone_task", captured["body"])
        self.assertIn("request_phone_screen_read", captured["body"])
        self.assertIn("request_phone_point", captured["body"])
        self.assertEqual(captured["timeout"], 30)
        self.assertEqual(result["sdp"], answer)
        self.assertEqual(result["call_id"], "rtc_test123")
        self.assertNotIn("sk-server-secret", json.dumps(result))

    def test_webrtc_session_rejects_invalid_sdp_before_network(self):
        called = []
        with self.assertRaises(openai_voice.RealtimeVoiceError):
            openai_voice.create_webrtc_session(
                "not sdp", api_key="sk-server-secret",
                opener=lambda *a, **k: called.append(True)
            )
        self.assertEqual(called, [])

    def test_webrtc_session_rejects_invalid_voice(self):
        import unittest.mock
        with unittest.mock.patch.dict("os.environ", {"JARVIS_OPENAI_VOICE": "not-a-voice"}):
            with self.assertRaises(openai_voice.RealtimeVoiceError):
                openai_voice.create_webrtc_session(
                    "v=0\\r\\n", api_key="sk-server-secret",
                    opener=lambda *a, **k: None
                )

    def test_rejects_malformed_upstream_answer(self):
        with self.assertRaises(openai_voice.RealtimeVoiceError):
            openai_voice.create_webrtc_session(
                "v=0\\r\\n", api_key="sk-server-secret",
                opener=lambda *a, **k: FakeResponse(b"not an SDP answer", {})
            )


if __name__ == "__main__":
    unittest.main()
