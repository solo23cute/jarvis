"""OBS voice control: protocol and tool tests against a fake OBS server.

The fake is a real RFC 6455 server written on the standard library in this
file: it does the HTTP upgrade, the obs-websocket v5 Hello/Identify dance
(with real authentication checked the way OBS checks it), then answers
requests from a small canned state. No real OBS, no network beyond
localhost, no third-party websocket package anywhere in the loop.
"""
import base64
import hashlib
import json
import os
import socket
import struct
import tempfile
import threading
import unittest

import obs_control


# ------------------------------------------------------------ fake OBS server

def _server_frame(opcode, payload):
    if isinstance(payload, str):
        payload = payload.encode("utf-8")
    header = bytearray([0x80 | opcode])
    length = len(payload)
    if length < 126:
        header.append(length)
    elif length < 65536:
        header.append(126)
        header += struct.pack(">H", length)
    else:
        header.append(127)
        header += struct.pack(">Q", length)
    return bytes(header) + payload


def _read_exact(conn, buf, count):
    while len(buf) < count:
        chunk = conn.recv(65536)
        if not chunk:
            raise ConnectionError("client went away")
        buf += chunk
    return buf[:count], buf[count:]


def _read_client_frame(conn, buf):
    head, buf = _read_exact(conn, buf, 2)
    opcode = head[0] & 0x0F
    masked = bool(head[1] & 0x80)
    length = head[1] & 0x7F
    if length == 126:
        raw, buf = _read_exact(conn, buf, 2)
        length = struct.unpack(">H", raw)[0]
    elif length == 127:
        raw, buf = _read_exact(conn, buf, 8)
        length = struct.unpack(">Q", raw)[0]
    mask = None
    if masked:
        mask, buf = _read_exact(conn, buf, 4)
    payload = b""
    if length:
        payload, buf = _read_exact(conn, buf, length)
    if mask:
        payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    return opcode, payload, buf


class FakeObsServer(threading.Thread):
    """A one-connection fake OBS WebSocket (v5) server on localhost."""

    SALT = "dGVzdHNhbHQtdGVzdHNhbHQtdGVzdHNhbHQtdGVzdA=="
    CHALLENGE = "Y2hhbGxlbmdlLWNoYWxsZW5nZS1jaGFsbGVuZ2UtY2g="

    def __init__(self, password=""):
        super().__init__(daemon=True)
        self.password = password
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(1)
        self.port = self.listener.getsockname()[1]
        self.requests = []          # (requestType, requestData) in order
        self.pongs = 0
        self.error = None
        # canned OBS state
        self.stream_active = False
        self.record_active = False
        self.scenes = ["Game", "Chatting", "Be Right Back"]
        self.current_scene = "Chatting"
        self.inputs = {"Mic": False, "Game Sound": False}

    # -- protocol helpers --------------------------------------------------
    def _expected_auth(self):
        secret = base64.b64encode(hashlib.sha256(
            (self.password + self.SALT).encode("utf-8")).digest()).decode("ascii")
        return base64.b64encode(hashlib.sha256(
            (secret + self.CHALLENGE).encode("utf-8")).digest()).decode("ascii")

    def _handshake(self, conn):
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = conn.recv(4096)
            if not chunk:
                raise ConnectionError("no handshake")
            buf += chunk
        head, buf = buf.split(b"\r\n\r\n", 1)
        key = ""
        for line in head.decode("iso-8859-1").split("\r\n"):
            if line.lower().startswith("sec-websocket-key:"):
                key = line.split(":", 1)[1].strip()
        accept = base64.b64encode(hashlib.sha1(
            (key + obs_control._WS_GUID).encode("ascii")).digest()).decode("ascii")
        conn.sendall((
            "HTTP/1.1 101 Switching Protocols\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            "Sec-WebSocket-Accept: %s\r\n"
            "Sec-WebSocket-Protocol: obswebsocket.json\r\n\r\n" % accept
        ).encode("ascii"))
        return buf

    def _respond(self, request_type, data):
        """Return (result, responseData) for one request from canned state."""
        if request_type == "GetVersion":
            return True, {"obsVersion": "30.2.3",
                          "obsWebSocketVersion": "5.5.2",
                          "rpcVersion": 1}
        if request_type == "GetStreamStatus":
            return True, {"outputActive": self.stream_active,
                          "outputState": "OBS_WEBSOCKET_OUTPUT_STARTED"
                          if self.stream_active else "OBS_WEBSOCKET_OUTPUT_STOPPED"}
        if request_type == "StartStream":
            self.stream_active = True
            return True, {}
        if request_type == "StopStream":
            self.stream_active = False
            return True, {}
        if request_type == "GetRecordStatus":
            return True, {"outputActive": self.record_active}
        if request_type == "StartRecord":
            self.record_active = True
            return True, {}
        if request_type == "StopRecord":
            self.record_active = False
            return True, {"outputPath": "/videos/stream-recording.mp4"}
        if request_type == "GetSceneList":
            return True, {
                "currentProgramSceneName": self.current_scene,
                "scenes": [{"sceneName": name, "sceneIndex": i}
                           for i, name in enumerate(self.scenes)],
            }
        if request_type == "SetCurrentProgramScene":
            name = data.get("sceneName")
            if name not in self.scenes:
                return False, {}
            self.current_scene = name
            return True, {}
        if request_type == "SetInputMute":
            name = data.get("inputName")
            if name not in self.inputs:
                return False, {}
            self.inputs[name] = bool(data.get("inputMuted"))
            return True, {}
        if request_type == "ToggleInputMute":
            name = data.get("inputName")
            if name not in self.inputs:
                return False, {}
            self.inputs[name] = not self.inputs[name]
            return True, {"inputMuted": self.inputs[name]}
        if request_type == "EchoBlob":
            return True, {"blob": data.get("blob", "")}
        return False, {}

    # -- main loop -----------------------------------------------------------
    def run(self):
        try:
            conn, _ = self.listener.accept()
            conn.settimeout(20)
            with conn:
                buf = self._handshake(conn)
                hello = {"op": 0, "d": {"obsVersion": "30.2.3",
                                         "obsWebSocketVersion": "5.5.2",
                                         "rpcVersion": 1}}
                if self.password:
                    hello["d"]["authentication"] = {
                        "challenge": self.CHALLENGE, "salt": self.SALT}
                conn.sendall(_server_frame(1, json.dumps(hello)))
                opcode, payload, buf = _read_client_frame(conn, buf)
                identify = json.loads(payload.decode("utf-8"))
                assert identify.get("op") == 1, "first frame must be Identify"
                if self.password:
                    given = (identify.get("d") or {}).get("authentication")
                    if given != self._expected_auth():
                        conn.sendall(_server_frame(
                            8, struct.pack(">H", 4009) + b"Authentication failed."))
                        return
                conn.sendall(_server_frame(1, json.dumps(
                    {"op": 2, "d": {"negotiatedRpcVersion": 1}})))
                # A ping out of nowhere: the client must pong and carry on.
                conn.sendall(_server_frame(9, b"jarvis"))
                while True:
                    opcode, payload, buf = _read_client_frame(conn, buf)
                    if opcode == 0xA:
                        self.pongs += 1
                        continue
                    if opcode == 0x8:
                        return
                    message = json.loads(payload.decode("utf-8"))
                    if message.get("op") != 6:
                        continue
                    data = message.get("d") or {}
                    request_type = data.get("requestType")
                    request_data = data.get("requestData") or {}
                    self.requests.append((request_type, request_data))
                    ok, response = self._respond(request_type, request_data)
                    reply = {"op": 7, "d": {
                        "requestType": request_type,
                        "requestId": data.get("requestId"),
                        "requestStatus": {
                            "result": ok,
                            "code": 100 if ok else 600,
                            "comment": "" if ok else "no such thing here",
                        },
                        "responseData": response,
                    }}
                    conn.sendall(_server_frame(1, json.dumps(reply)))
        except (ConnectionError, OSError, AssertionError) as exc:
            self.error = exc
        finally:
            try:
                self.listener.close()
            except OSError:
                pass


# --------------------------------------------------------------------- tests

class ObsSettingsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "obs.json")
        self.old_env = os.environ.get("JARVIS_OBS_SETTINGS")
        os.environ["JARVIS_OBS_SETTINGS"] = self.path
        obs_control._disconnect()

    def tearDown(self):
        obs_control._disconnect()
        if self.old_env is None:
            os.environ.pop("JARVIS_OBS_SETTINGS", None)
        else:
            os.environ["JARVIS_OBS_SETTINGS"] = self.old_env

    def test_defaults_when_no_file(self):
        settings = obs_control.load_settings()
        self.assertEqual(settings["host"], "localhost")
        self.assertEqual(settings["port"], 4455)
        self.assertEqual(settings["password"], "")

    def test_save_load_roundtrip(self):
        saved = obs_control.save_settings("192.168.1.20", 4456, "pw123")
        self.assertEqual(saved["host"], "192.168.1.20")
        self.assertEqual(saved["port"], 4456)
        self.assertTrue(saved["password_set"])
        loaded = obs_control.load_settings()
        self.assertEqual(loaded["host"], "192.168.1.20")
        self.assertEqual(loaded["port"], 4456)
        self.assertEqual(loaded["password"], "pw123")
        # Keeping the password when only the port changes.
        obs_control.save_settings(port=4457)
        self.assertEqual(obs_control.load_settings()["password"], "pw123")
        self.assertEqual(obs_control.load_settings()["port"], 4457)


class ObsAuthTests(unittest.TestCase):
    def test_authentication_matches_obs_formula(self):
        password, salt, challenge = "hunter2", "c2FsdA==", "Y2hhbGxlbmdl"
        secret = base64.b64encode(hashlib.sha256(
            (password + salt).encode("utf-8")).digest()).decode("ascii")
        expected = base64.b64encode(hashlib.sha256(
            (secret + challenge).encode("utf-8")).digest()).decode("ascii")
        self.assertEqual(
            obs_control.compute_authentication(password, salt, challenge),
            expected)


class ObsToolFlowTests(unittest.TestCase):
    PASSWORD = "stream-pw"

    def setUp(self):
        self.server = FakeObsServer(password=self.PASSWORD)
        self.server.start()
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "obs.json")
        self.old_env = os.environ.get("JARVIS_OBS_SETTINGS")
        os.environ["JARVIS_OBS_SETTINGS"] = self.path
        obs_control._disconnect()
        obs_control.save_settings("127.0.0.1", self.server.port, self.PASSWORD)

    def tearDown(self):
        obs_control._disconnect()
        if self.old_env is None:
            os.environ.pop("JARVIS_OBS_SETTINGS", None)
        else:
            os.environ["JARVIS_OBS_SETTINGS"] = self.old_env

    def test_status_reports_version_stream_and_scene(self):
        out = obs_control.obs_status()
        self.assertIn("OBS is connected", out)
        self.assertIn("30.2.3", out)
        self.assertIn("Stream: off", out)
        self.assertIn("Chatting", out)
        self.assertIsNone(self.server.error)

    def test_start_and_stop_stream(self):
        out = obs_control.obs_start_stream()
        self.assertIn("live", out.lower())
        self.assertTrue(self.server.stream_active)
        out = obs_control.obs_start_stream()
        self.assertIn("already live", out)
        out = obs_control.obs_stop_stream()
        self.assertIn("stopped", out)
        self.assertFalse(self.server.stream_active)
        types = [t for t, _ in self.server.requests]
        self.assertEqual(types.count("StartStream"), 1)
        self.assertEqual(types.count("StopStream"), 1)

    def test_recording_roundtrip(self):
        self.assertIn("started", obs_control.obs_start_recording())
        out = obs_control.obs_stop_recording()
        self.assertIn("stopped", out)
        self.assertIn("/videos/stream-recording.mp4", out)

    def test_scene_listing_and_switching(self):
        out = obs_control.obs_list_scenes()
        self.assertIn("Game", out)
        self.assertIn("Chatting (on air)", out)
        out = obs_control.obs_switch_scene("game")  # case-insensitive
        self.assertIn('"Game"', out)
        self.assertEqual(self.server.current_scene, "Game")
        out = obs_control.obs_switch_scene("Nope")
        self.assertIn("no scene called", out)
        out = obs_control.obs_switch_scene("")
        self.assertIn("Which scene?", out)

    def test_mute_unmute_and_toggle(self):
        self.assertIn("Muted", obs_control.obs_mute("Mic"))
        self.assertTrue(self.server.inputs["Mic"])
        self.assertIn("Unmuted", obs_control.obs_mute("Mic", unmute=True))
        self.assertFalse(self.server.inputs["Mic"])
        out = obs_control.obs_toggle_mute("Mic")
        self.assertIn("now muted", out)
        out = obs_control.obs_mute("No Such Source")
        self.assertIn("could not do that", out)
        self.assertIn("Which source", obs_control.obs_mute(""))

    def test_ping_was_ponged(self):
        obs_control.obs_status()
        obs_control.obs_status()
        self.assertGreaterEqual(self.server.pongs, 1)

    def test_large_payload_frames(self):
        client = obs_control.ObsClient("127.0.0.1", self.server.port,
                                       self.PASSWORD)
        try:
            client.connect()
            blob = "x" * 100000  # forces 64-bit frame lengths both ways
            data = client.request("EchoBlob", {"blob": blob})
            self.assertEqual(data.get("blob"), blob)
        finally:
            client.close()


class ObsFailureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "obs.json")
        self.old_env = os.environ.get("JARVIS_OBS_SETTINGS")
        os.environ["JARVIS_OBS_SETTINGS"] = self.path
        obs_control._disconnect()

    def tearDown(self):
        obs_control._disconnect()
        if self.old_env is None:
            os.environ.pop("JARVIS_OBS_SETTINGS", None)
        else:
            os.environ["JARVIS_OBS_SETTINGS"] = self.old_env

    def test_wrong_password_is_a_plain_sentence(self):
        server = FakeObsServer(password="right-pw")
        server.start()
        obs_control.save_settings("127.0.0.1", server.port, "wrong-pw")
        out = obs_control.obs_status()
        self.assertIn("password", out.lower())
        self.assertNotIn("Traceback", out)

    def test_obs_not_running_is_a_plain_sentence(self):
        # Find a port nothing is listening on.
        probe = socket.socket()
        probe.bind(("127.0.0.1", 0))
        dead_port = probe.getsockname()[1]
        probe.close()
        obs_control.save_settings("127.0.0.1", dead_port, "")
        out = obs_control.obs_status()
        self.assertIn("could not reach OBS", out)
        self.assertIn("WebSocket server", out)

    def test_password_required_but_none_saved(self):
        server = FakeObsServer(password="needed")
        server.start()
        obs_control.save_settings("127.0.0.1", server.port, "")
        out = obs_control.obs_status()
        self.assertIn("password", out.lower())


class ObsRegistrationTests(unittest.TestCase):
    def test_tools_registered(self):
        # tests/test_second_brain.py parks fake "brain"/"tools"/"assistant"
        # modules in sys.modules at import time (the same pollution behind
        # two pre-existing baseline failures). Swap in the real modules for
        # this check — the pattern tests/test_knowledge_pack.py established
        # on a sister branch — then put the fakes back untouched.
        import contextlib
        import importlib
        import sys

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
            for name in ("obs_setup", "obs_status", "obs_start_stream",
                         "obs_stop_stream", "obs_start_recording",
                         "obs_stop_recording", "obs_list_scenes",
                         "obs_switch_scene", "obs_mute", "obs_toggle_mute"):
                self.assertIn(name, tools.TOOLS)


if __name__ == "__main__":
    unittest.main()
