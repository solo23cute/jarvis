"""Tests for the brain connector: brain_connector.py.

Covers loopback-only endpoint validation, settings round-trips (and
that no key-like field is ever stored), model resolution precedence
(explicit > connector per-persona > persona definition > default >
server's first), the OpenAI-compatible chat calls against a fake
local server, tool-calling passthrough, graceful fallback to the
built-in brains, and the tools. The HTTP layer is faked with a stub
urlopen — no real server, no network.
"""
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import brain_connector as bc  # noqa: E402


class _FakeResponse:
    def __init__(self, payload, status=200):
        self._body = json.dumps(payload).encode("utf-8")
        self.status = status

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class ConnectorTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="jarvis-brain-connector-test-")
        self._old_env = os.environ.get("JARVIS_BRAIN_CONNECTOR")
        os.environ["JARVIS_BRAIN_CONNECTOR"] = str(Path(self._tmp) / "connector.json")

    def tearDown(self):
        if self._old_env is None:
            os.environ.pop("JARVIS_BRAIN_CONNECTOR", None)
        else:
            os.environ["JARVIS_BRAIN_CONNECTOR"] = self._old_env

    def fake_server(self, models=("model-a:7b", "model-b:3b"), reply="hello",
                    tool_calls=None):
        """A urlopen stub that behaves like a local OpenAI-compatible server."""
        calls = []

        def fake_urlopen(req, timeout=None):
            url = req.full_url
            calls.append((req.method, url))
            if url.endswith("/models"):
                return _FakeResponse({"data": [{"id": m} for m in models]})
            if url.endswith("/chat/completions"):
                payload = json.loads(req.data.decode("utf-8"))
                calls.append(("payload", payload))
                message = {"role": "assistant", "content": reply}
                if tool_calls is not None:
                    message["tool_calls"] = tool_calls
                return _FakeResponse({"choices": [{"message": message}]})
            raise AssertionError("unexpected URL " + url)

        return fake_urlopen, calls

    def dead_server(self):
        def fake_urlopen(req, timeout=None):
            raise urllib.error.URLError("connection refused")
        return fake_urlopen


class EndpointTests(ConnectorTestCase):
    def test_loopback_endpoints_accepted(self):
        self.assertEqual(bc.valid_endpoint("http://localhost:11434/v1"),
                         "http://localhost:11434/v1")
        self.assertEqual(bc.valid_endpoint("http://127.0.0.1:1234/v1/"),
                         "http://127.0.0.1:1234/v1")
        self.assertEqual(bc.valid_endpoint("http://[::1]:11434/v1"),
                         "http://[::1]:11434/v1")

    def test_remote_and_keyed_endpoints_refused(self):
        self.assertIsNone(bc.valid_endpoint("https://api.openai.com/v1"))
        self.assertIsNone(bc.valid_endpoint("http://192.168.1.20:11434/v1"))
        self.assertIsNone(bc.valid_endpoint("http://user:secret@localhost:11434/v1"))
        self.assertIsNone(bc.valid_endpoint("http://localhost:11434/v1?key=abc"))
        self.assertIsNone(bc.valid_endpoint("ftp://localhost:11434/v1"))
        self.assertIsNone(bc.valid_endpoint(""))

    def test_default_endpoint_is_ollama(self):
        self.assertEqual(bc.endpoint(), bc.OLLAMA_ENDPOINT)
        self.assertFalse(bc.enabled())


class SettingsTests(ConnectorTestCase):
    def test_set_roundtrip_and_no_key_fields(self):
        out = bc.brain_connector_set(endpoint_url=bc.LMSTUDIO_ENDPOINT,
                                     model="model-a:7b", enable="on")
        self.assertIn("updated", out)
        self.assertEqual(bc.endpoint(), bc.LMSTUDIO_ENDPOINT)
        self.assertEqual(bc.default_model(), "model-a:7b")
        self.assertTrue(bc.enabled())
        saved = json.loads(Path(os.environ["JARVIS_BRAIN_CONNECTOR"]).read_text())
        self.assertNotIn("api_key", json.dumps(saved).lower())
        self.assertNotIn("token", json.dumps(saved).lower())

    def test_set_refuses_remote_endpoint(self):
        out = bc.brain_connector_set(endpoint_url="https://api.openai.com/v1")
        self.assertIn("not a local one", out)
        self.assertEqual(bc.endpoint(), bc.OLLAMA_ENDPOINT)

    def test_per_persona_model_saved(self):
        bc.brain_connector_set(persona="Ultron", model="big-model:32b")
        self.assertEqual(bc.persona_models(), {"ultron": "big-model:32b"})
        self.assertEqual(bc.default_model(), "")


class ResolveTests(ConnectorTestCase):
    def test_explicit_wins(self):
        bc.brain_connector_set(model="default:7b")
        bc.brain_connector_set(persona="ultron", model="persona:14b")
        self.assertEqual(bc.resolve_model("ultron", "explicit:70b"), "explicit:70b")
        self.assertEqual(bc.resolve_model("ultron"), "persona:14b")
        self.assertEqual(bc.resolve_model("friday"), "default:7b")
        self.assertEqual(bc.resolve_model(""), "default:7b")

    def test_persona_definition_model_used(self):
        # Built-in personas carry an empty model field; a file persona
        # with a model would win over the connector default. The empty
        # case must fall through to the default, not crash.
        bc.brain_connector_set(model="default:7b")
        self.assertEqual(bc.resolve_model("ultron"), "default:7b")
        self.assertEqual(bc.resolve_model("no-such-persona"), "default:7b")


class ChatTests(ConnectorTestCase):
    def test_list_models_and_reachable(self):
        fake, _ = self.fake_server()
        with mock.patch("urllib.request.urlopen", fake):
            models, error = bc.list_models()
            self.assertIsNone(error)
            self.assertEqual(models, ["model-a:7b", "model-b:3b"])
            self.assertTrue(bc.reachable())

    def test_chat_uses_first_listed_model_by_default(self):
        fake, calls = self.fake_server(reply='{"say": "hi"}')
        with mock.patch("urllib.request.urlopen", fake):
            out = bc.chat([{"role": "user", "content": "hello"}])
        self.assertEqual(out, '{"say": "hi"}')
        payloads = [c[1] for c in calls if c[0] == "payload"]
        self.assertEqual(payloads[0]["model"], "model-a:7b")

    def test_chat_uses_persona_model(self):
        bc.brain_connector_set(persona="ultron", model="model-b:3b")
        fake, calls = self.fake_server()
        with mock.patch("urllib.request.urlopen", fake):
            bc.chat([{"role": "user", "content": "plan"}], persona="ultron")
        payloads = [c[1] for c in calls if c[0] == "payload"]
        self.assertEqual(payloads[0]["model"], "model-b:3b")

    def test_tool_calls_pass_through(self):
        tool_calls = [{"id": "1", "type": "function",
                       "function": {"name": "current_time", "arguments": "{}"}}]
        fake, calls = self.fake_server(reply="", tool_calls=tool_calls)
        tools = [{"type": "function", "function": {"name": "current_time"}}]
        with mock.patch("urllib.request.urlopen", fake):
            message = bc.chat_with_tools([{"role": "user", "content": "time?"}],
                                         tools=tools)
        self.assertEqual(message["tool_calls"], tool_calls)
        payloads = [c[1] for c in calls if c[0] == "payload"]
        self.assertEqual(payloads[0]["tools"], tools)

    def test_dead_server_raises_connector_error(self):
        with mock.patch("urllib.request.urlopen", self.dead_server()):
            self.assertFalse(bc.reachable())
            with self.assertRaises(bc.BrainConnectorError):
                bc.chat([{"role": "user", "content": "hello"}])

    def test_fallback_when_server_down(self):
        with mock.patch("urllib.request.urlopen", self.dead_server()), \
                mock.patch.object(bc, "_fallback_chat",
                                  return_value="built-in answer") as fb:
            out = bc.chat_or_fallback([{"role": "user", "content": "hello"}])
        self.assertEqual(out, "built-in answer")
        fb.assert_called_once()

    def test_no_fallback_when_server_answers(self):
        fake, _ = self.fake_server(reply="local answer")
        with mock.patch("urllib.request.urlopen", fake), \
                mock.patch.object(bc, "_fallback_chat",
                                  side_effect=AssertionError("must not fall back")):
            out = bc.chat_or_fallback([{"role": "user", "content": "hello"}])
        self.assertEqual(out, "local answer")


class ToolTests(ConnectorTestCase):
    def test_tools_registered(self):
        for name in ("brain_connector_status", "brain_connector_models",
                     "brain_connector_set", "brain_connector_ask"):
            self.assertIn(name, bc.TOOLS)

    def test_status_mentions_state_without_keys(self):
        fake, _ = self.fake_server()
        with mock.patch("urllib.request.urlopen", fake):
            out = bc.brain_connector_status()
        self.assertIn("off", out)
        self.assertIn("model-a:7b", out)
        self.assertNotIn("key", out.lower())

    def test_ask_parses_say(self):
        fake, _ = self.fake_server(reply='{"say": "Local brain says hi."}')
        with mock.patch("urllib.request.urlopen", fake):
            out = bc.brain_connector_ask("say hi")
        self.assertEqual(out, "Local brain says hi.")


if __name__ == "__main__":
    unittest.main()
