"""Tests for Jarvis's own brain: own_brain.py.

The own brain is EMBEDDED: llama.cpp runs inside Jarvis (in-process
binding or a bundled llama-server child Jarvis starts/stops), and the
model is a GGUF file in Jarvis's own model folder. There is no
external model server and nothing for the user to run separately.

Covers: detection (runtime+model present / no model yet / runtime not
bundled), model choice through the model picker, lifecycle (warm-up
starts it, stop stops it, chat auto-starts it), chat round-trip,
streaming, timeouts that raise instead of hanging, graceful fallback
to the built-in brains, the bundled-server launcher end-to-end
against a fake llama-server script, and the tools. The runtime is
faked through own_brain.register_runtime — no real llama.cpp, no
network.
"""
import json
import os
import sys
import tempfile
import textwrap
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config  # noqa: E402
import model_profiles  # noqa: E402
import own_brain as ob  # noqa: E402

MODEL_NAME = "jarvis-creative-4b-q4_k_m.gguf"


class FakeRuntime:
    """A stand-in embedded runtime behind own_brain's runtime interface."""

    name = "fake embedded runtime"

    def __init__(self, reply="hello", probe_ok=True, chat_sleep=0.0):
        self.reply = reply
        self.probe_ok = probe_ok
        self.chat_sleep = chat_sleep
        self.running = False
        self.started_with = []
        self.chat_calls = []

    def probe(self):
        return self.probe_ok

    def start(self, model_path):
        self.started_with.append(str(model_path))
        self.running = True

    def stop(self):
        self.running = False

    def chat(self, messages, on_token=None):
        self.chat_calls.append(messages)
        if self.chat_sleep:
            time.sleep(self.chat_sleep)
        if on_token is not None:
            third = max(1, len(self.reply) // 3)
            for i in range(0, len(self.reply), third):
                on_token(self.reply[i:i + third])
        return self.reply


class OwnBrainTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="jarvis-own-brain-test-")
        self.model_dir = Path(self._tmp) / "jarvis_models"
        self.model_dir.mkdir()
        self._old_model_dir = model_profiles.MODEL_DIR
        model_profiles.MODEL_DIR = self.model_dir
        self._old_env = {k: os.environ.get(k) for k in
                         ("JARVIS_MODEL_PICKER", "JARVIS_RUNTIME_DIR")}
        os.environ["JARVIS_MODEL_PICKER"] = str(Path(self._tmp) / "picker.json")
        self.runtime = FakeRuntime()
        ob.register_runtime(self.runtime)

    def tearDown(self):
        ob.stop()
        ob.register_runtime(None)
        model_profiles.MODEL_DIR = self._old_model_dir
        for key, value in self._old_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def add_model(self, name=MODEL_NAME, size=1024):
        path = self.model_dir / name
        path.write_bytes(b"\0" * size)
        ob._cache["status"] = None
        ob._cache["at"] = 0.0
        return path


class DetectionTests(OwnBrainTestCase):
    def test_detects_runtime_and_model(self):
        self.add_model()
        status = ob.detect("jarvis", force=True)
        self.assertTrue(status["available"])
        self.assertEqual(status["runtime"], "fake embedded runtime")
        self.assertEqual(status["models"], [MODEL_NAME])
        self.assertEqual(status["model"], MODEL_NAME)
        self.assertIsNone(status["error"])

    def test_no_model_anywhere_means_asleep_without_download_pitch(self):
        status = ob.detect("jarvis", force=True)
        self.assertFalse(status["available"])
        self.assertEqual(status["error"],
                         "No brain model is installed in this copy of Jarvis.")
        self.assertNotIn("download", status["error"].lower())
        self.assertIsNone(ob.try_chat([{"role": "user", "content": "hi"}]))
        with self.assertRaises(ob.OwnBrainUnavailable):
            ob.chat([{"role": "user", "content": "hi"}])

    def test_bundled_model_counts_as_installed(self):
        # The brain Jarvis ships with: a GGUF at config.BUNDLED_MODEL_PATH,
        # outside the model folder. Detection must see it, so a packaged
        # fresh install wakes up with a working brain and no error.
        bundled = Path(self._tmp) / "bundled_model" / config.BUNDLED_MODEL_FILENAME
        bundled.parent.mkdir()
        bundled.write_bytes(b"\0" * 2048)
        with mock.patch.object(config, "BUNDLED_MODEL_PATH", bundled):
            status = ob.detect("jarvis", force=True)
            self.assertTrue(status["available"])
            self.assertIsNone(status["error"])
            self.assertEqual(status["models"], [bundled.name])
            self.assertEqual(status["model_path"], str(bundled))
            out = ob.chat([{"role": "user", "content": "hello"}],
                          persona="jarvis")
            self.assertEqual(out, "hello")
            self.assertEqual(self.runtime.started_with, [str(bundled)])

    def test_unbundled_runtime_means_asleep(self):
        self.add_model()
        ob.register_runtime(FakeRuntime(probe_ok=False))
        status = ob.detect("jarvis", force=True)
        self.assertFalse(status["available"])
        self.assertIn("missing from this copy", status["error"])

    def test_no_runtime_resolvable_at_all(self):
        self.add_model()
        ob.register_runtime(None)
        with mock.patch.object(ob.InProcessRuntime, "probe",
                               return_value=False), \
                mock.patch.object(ob, "_server_binary", return_value=None):
            ob._runtime_cache["resolved"] = False
            ob._runtime_cache["runtime"] = None
            status = ob.detect("jarvis", force=True)
        self.assertFalse(status["available"])
        self.assertIsNone(status["runtime"])

    def test_detection_is_cached(self):
        self.add_model()
        first = ob.detect("jarvis", force=True)
        self.assertTrue(first["available"])
        # Model deleted; the cached answer still holds for the window.
        (self.model_dir / MODEL_NAME).unlink()
        second = ob.detect("jarvis")
        self.assertTrue(second["available"])

    def test_startup_check_lines(self):
        self.add_model()
        line = ob.startup_check("jarvis")
        self.assertIn("awake", line)
        self.assertIn(MODEL_NAME, line)
        self.assertIn("inside Jarvis", line)


class LifecycleTests(OwnBrainTestCase):
    def test_chat_auto_starts_runtime_with_chosen_model(self):
        model = self.add_model()
        out = ob.chat([{"role": "user", "content": "hello"}], persona="jarvis")
        self.assertEqual(out, "hello")
        self.assertEqual(self.runtime.started_with, [str(model)])
        self.assertTrue(self.runtime.running)

    def test_warm_up_starts_and_stop_stops(self):
        self.add_model()
        ob.warm_up("jarvis")
        deadline = time.monotonic() + 5
        while not self.runtime.running and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertTrue(self.runtime.running)
        ob.stop()
        self.assertFalse(self.runtime.running)

    def test_explicit_model_argument_switches_file(self):
        self.add_model()
        other = self.add_model("other-3b-q4_k_m.gguf")
        ob.chat([{"role": "user", "content": "hi"}])
        ob.chat([{"role": "user", "content": "hi"}], model=other.name)
        self.assertEqual(self.runtime.started_with[-1], str(other))


class ChatTests(OwnBrainTestCase):
    def test_streaming_chat(self):
        self.add_model()
        self.runtime.reply = "streamed reply"
        seen = []
        out = ob.chat([{"role": "user", "content": "hello"}],
                      on_token=seen.append)
        self.assertEqual(out, "streamed reply")
        self.assertEqual("".join(seen), "streamed reply")

    def test_chat_timeout_raises_instead_of_hanging(self):
        self.add_model()
        self.runtime.chat_sleep = 3.0
        started = time.monotonic()
        with self.assertRaises(ob.OwnBrainUnavailable):
            ob.chat([{"role": "user", "content": "hello"}], timeout=0.3)
        self.assertLess(time.monotonic() - started, 2.5)

    def test_fallback_when_asleep(self):
        with mock.patch.object(ob, "_fallback_chat",
                               return_value="built-in answer") as fb:
            out = ob.chat_or_fallback([{"role": "user", "content": "hello"}])
        self.assertEqual(out, "built-in answer")
        fb.assert_called_once()

    def test_no_fallback_when_awake(self):
        self.add_model()
        self.runtime.reply = "own answer"
        with mock.patch.object(ob, "_fallback_chat",
                               side_effect=AssertionError("no fallback")):
            out = ob.chat_or_fallback([{"role": "user", "content": "hi"}])
        self.assertEqual(out, "own answer")


FAKE_SERVER_SCRIPT = textwrap.dedent("""
    import json, sys
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    port = int(sys.argv[sys.argv.index("--port") + 1])

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path == "/health":
                body = b"{}"
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.end_headers()

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(length) or b"{}")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            if payload.get("stream"):
                for chunk in ("bun", "dled"):
                    line = json.dumps({"choices": [{"delta": {"content": chunk}}]})
                    self.wfile.write(("data: " + line + "\\n\\n").encode())
                    self.wfile.flush()
                self.wfile.write(b"data: [DONE]\\n\\n")
            else:
                body = json.dumps({"choices": [
                    {"message": {"content": "bundled reply"}}]}).encode()
                self.wfile.write(body)

    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
""")


class BundledServerTests(OwnBrainTestCase):
    def test_bundled_launcher_end_to_end(self):
        self.add_model()
        runtime_dir = Path(self._tmp) / "runtime"
        runtime_dir.mkdir()
        binary = runtime_dir / "llama-server"
        binary.write_text("#!%s\n%s" % (sys.executable, FAKE_SERVER_SCRIPT))
        binary.chmod(0o755)
        os.environ["JARVIS_RUNTIME_DIR"] = str(runtime_dir)
        ob.register_runtime(None)
        with mock.patch.object(ob.InProcessRuntime, "probe",
                               return_value=False):
            ob._runtime_cache["resolved"] = False
            ob._runtime_cache["runtime"] = None
            status = ob.detect("jarvis", force=True)
            self.assertTrue(status["available"])
            self.assertIn("bundled", status["runtime"])
            try:
                out = ob.chat([{"role": "user", "content": "hi"}],
                              persona="jarvis")
                self.assertEqual(out, "bundled reply")
                seen = []
                out = ob.chat([{"role": "user", "content": "hi"}],
                              on_token=seen.append)
                self.assertEqual(out, "bundled")
                self.assertEqual("".join(seen), "bundled")
            finally:
                ob.stop()
            runtime = ob._runtime_cache["runtime"]
            self.assertFalse(runtime.running)


class ToolsTests(OwnBrainTestCase):
    def test_tools_registered(self):
        for name in ("own_brain_status", "own_brain_models",
                     "own_brain_ask"):
            self.assertIn(name, ob.TOOLS)
        # Solo's bar (2027-01-02): the download helper must NOT be an
        # agent tool — Jarvis never decides to download a model; every
        # brain is built in. It stays callable only via the labelled
        # optional-extra route.
        self.assertNotIn("own_brain_download_model", ob.TOOLS)

    def test_status_mentions_model_without_keys(self):
        self.add_model()
        out = ob.own_brain_status()
        self.assertIn("AWAKE", out)
        self.assertIn(MODEL_NAME, out)
        self.assertIn("fake embedded runtime", out)
        self.assertNotIn("api_key", out.lower())

    def test_models_tool_lists_files_without_download_pitch(self):
        out = ob.own_brain_models()
        self.assertIn("No brain model is installed in this copy of Jarvis.", out)
        self.assertNotIn("download", out.lower())
        self.add_model()
        out = ob.own_brain_models()
        self.assertIn(MODEL_NAME, out)

    def test_download_tool_uses_recommended_and_approval_path(self):
        with mock.patch.object(model_profiles, "install_local_model",
                               return_value="installed ok") as install:
            out = ob.own_brain_download_model()
        self.assertEqual(out, "installed ok")
        install.assert_called_once_with(repo_id=ob.RECOMMENDED_REPO,
                                        filename=ob.RECOMMENDED_FILE,
                                        approved=True)

    def test_ask_uses_persona_memory_and_parses_say(self):
        self.add_model()
        self.runtime.reply = '{"say": "From my own brain."}'
        out = ob.own_brain_ask("say hi", persona="jarvis")
        self.assertEqual(out, "From my own brain.")
        roles = [m["role"] for m in self.runtime.chat_calls[0]]
        self.assertIn("system", roles)

    def test_picker_lists_own_brain_first_and_default(self):
        import model_picker
        self.add_model()
        entries = model_picker.choices("jarvis")
        self.assertEqual(entries[0]["id"], "own")
        self.assertTrue(entries[0]["available"])
        self.assertTrue(entries[0]["default"])
        self.assertIn("own brain", entries[0]["name"])


if __name__ == "__main__":
    unittest.main()
