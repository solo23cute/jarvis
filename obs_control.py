"""OBS voice control: Jarvis drives OBS Studio by voice for Solo's streams.

"Jarvis, start the stream." "Switch to the game scene." "Mute the mic."
Jarvis connects to OBS Studio's built-in WebSocket server (OBS 28 and
newer have it built in — free, no plugin, no account, no API key) and sends
the same requests the OBS remote-control apps send.

The WebSocket client here is written on the Python standard library only
(RFC 6455 handshake and framing, plus the obs-websocket v5 identify/auth
handshake built on hashlib/base64). That is deliberate: this environment
has no third-party websocket package, and OBS control should not depend
on one. Original implementation, written for this project.

Connection settings live in ~/.jarvis/obs.json (env override:
JARVIS_OBS_SETTINGS): host, port and the WebSocket password Solo sets in
OBS itself. The password is read from that file only, is never written to
the repo, and is never printed or logged by this module.

Honest limits (see docs/OBS-VOICE.md): OBS must be open with its
WebSocket server switched on, on the same computer/network. This build
was tested against a fake OBS server in the test suite; the first run
against Solo's real OBS on her PC is still owed.
"""
import base64
import hashlib
import json
import os
import socket
import struct
import threading
import time
from pathlib import Path

_LOCK = threading.RLock()
_WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

DEFAULT_HOST = "localhost"
DEFAULT_PORT = 4455


class ObsError(Exception):
    """A plain-words OBS problem the tools can say out loud."""


# ------------------------------------------------------------------ settings

def settings_path():
    override = (os.environ.get("JARVIS_OBS_SETTINGS") or "").strip()
    if override:
        return override
    return str(Path.home() / ".jarvis" / "obs.json")


def load_settings():
    """Read host/port/password from the local settings file (defaults if none)."""
    data = {}
    try:
        with open(settings_path(), "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            data = loaded
    except (OSError, ValueError):
        pass
    host = str(data.get("host") or DEFAULT_HOST).strip() or DEFAULT_HOST
    try:
        port = int(data.get("port") or DEFAULT_PORT)
    except (TypeError, ValueError):
        port = DEFAULT_PORT
    password = str(data.get("password") or "")
    return {"host": host, "port": port, "password": password}


def save_settings(host="", port=0, password=None):
    """Save OBS connection settings to ~/.jarvis/obs.json. Returns the settings.

    The password is stored only in that local file so Jarvis can reconnect
    on his own; it is never returned in tool output or written anywhere else.
    Passing password=None keeps the saved password; "" clears it.
    """
    current = load_settings()
    if host:
        current["host"] = str(host).strip()
    if port:
        try:
            current["port"] = int(port)
        except (TypeError, ValueError):
            raise ObsError("That port is not a number.")
    if password is not None:
        current["password"] = str(password)
    path = settings_path()
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(current, f, indent=2)
    os.replace(tmp, path)
    return {"host": current["host"], "port": current["port"],
            "password_set": bool(current["password"])}


# ------------------------------------------------------- RFC 6455 (stdlib only)

class WebSocketClosed(Exception):
    def __init__(self, code=1006, reason=""):
        super().__init__(reason or ("closed with code %s" % code))
        self.code = code
        self.reason = reason


class WebSocketClient:
    """The smallest honest RFC 6455 client: handshake, masked sends,
    framed receives, ping/pong, close. Enough for obs-websocket."""

    def __init__(self, host, port, timeout=10.0, subprotocol="obswebsocket.json"):
        self.host = host
        self.port = int(port)
        self.timeout = timeout
        self.subprotocol = subprotocol
        self._sock = None
        self._buf = b""

    # -- connection ------------------------------------------------------
    def connect(self):
        self._sock = socket.create_connection((self.host, self.port),
                                              timeout=self.timeout)
        self._sock.settimeout(self.timeout)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        lines = [
            "GET / HTTP/1.1",
            "Host: %s:%s" % (self.host, self.port),
            "Upgrade: websocket",
            "Connection: Upgrade",
            "Sec-WebSocket-Key: %s" % key,
            "Sec-WebSocket-Version: 13",
        ]
        if self.subprotocol:
            lines.append("Sec-WebSocket-Protocol: %s" % self.subprotocol)
        self._sock.sendall(("\r\n".join(lines) + "\r\n\r\n").encode("ascii"))
        response = self._read_until(b"\r\n\r\n").decode("iso-8859-1")
        head = response.split("\r\n\r\n", 1)[0]
        status = head.split("\r\n", 1)[0]
        if " 101" not in status:
            self.close()
            raise ObsError("OBS answered the connection but did not accept "
                           "the WebSocket upgrade (%s)." % status.strip())
        expected = base64.b64encode(
            hashlib.sha1((key + _WS_GUID).encode("ascii")).digest()).decode("ascii")
        accept = ""
        for line in head.split("\r\n")[1:]:
            if line.lower().startswith("sec-websocket-accept:"):
                accept = line.split(":", 1)[1].strip()
        if accept != expected:
            self.close()
            raise ObsError("The WebSocket handshake check failed — whatever "
                           "answered on that port is not OBS's server.")
        return self

    def close(self):
        try:
            if self._sock is not None:
                try:
                    self._send_frame(0x8, b"")
                except OSError:
                    pass
                self._sock.close()
        finally:
            self._sock = None
            self._buf = b""

    # -- byte plumbing ----------------------------------------------------
    def _read_until(self, marker):
        while marker not in self._buf:
            chunk = self._sock.recv(4096)
            if not chunk:
                raise WebSocketClosed(1006, "connection ended mid-handshake")
            self._buf += chunk
        head, self._buf = self._buf.split(marker, 1)
        return head + marker

    def _read_exact(self, count):
        while len(self._buf) < count:
            chunk = self._sock.recv(65536)
            if not chunk:
                raise WebSocketClosed(1006, "connection ended")
            self._buf += chunk
        out, self._buf = self._buf[:count], self._buf[count:]
        return out

    def _send_frame(self, opcode, payload):
        payload = bytes(payload)
        header = bytearray([0x80 | opcode])
        length = len(payload)
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header += struct.pack(">H", length)
        else:
            header.append(0x80 | 127)
            header += struct.pack(">Q", length)
        mask = os.urandom(4)
        header += mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self._sock.sendall(bytes(header) + masked)

    def _read_frame(self):
        """Return (opcode, payload) for one complete frame, answering pings."""
        fragments = []
        while True:
            first, second = self._read_exact(2)
            fin = bool(first & 0x80)
            opcode = first & 0x0F
            masked = bool(second & 0x80)
            length = second & 0x7F
            if length == 126:
                length = struct.unpack(">H", self._read_exact(2))[0]
            elif length == 127:
                length = struct.unpack(">Q", self._read_exact(8))[0]
            mask = self._read_exact(4) if masked else None
            payload = self._read_exact(length) if length else b""
            if mask:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if opcode == 0x9:            # ping -> pong, then keep waiting
                self._send_frame(0xA, payload)
                continue
            if opcode == 0xA:            # pong: ignore
                continue
            if opcode == 0x8:            # close
                code = struct.unpack(">H", payload[:2])[0] if len(payload) >= 2 else 1005
                reason = payload[2:].decode("utf-8", "replace") if len(payload) > 2 else ""
                raise WebSocketClosed(code, reason)
            fragments.append(payload)
            if fin:
                return (0x1 if opcode == 0 else opcode, b"".join(fragments))

    # -- text messages -----------------------------------------------------
    def send_text(self, text):
        self._send_frame(0x1, text.encode("utf-8"))

    def recv_text(self):
        while True:
            opcode, payload = self._read_frame()
            if opcode == 0x1:
                return payload.decode("utf-8")


# ------------------------------------------------------- obs-websocket v5

def compute_authentication(password, salt, challenge):
    """The obs-websocket v5 auth string for a password, salt and challenge."""
    secret = base64.b64encode(
        hashlib.sha256((password + salt).encode("utf-8")).digest()).decode("ascii")
    return base64.b64encode(
        hashlib.sha256((secret + challenge).encode("utf-8")).digest()).decode("ascii")


class ObsClient:
    """One obs-websocket v5 session: Hello -> Identify -> requests."""

    def __init__(self, host, port, password="", timeout=10.0):
        self._ws = WebSocketClient(host, port, timeout=timeout)
        self._password = password or ""
        self._request_seq = 0
        self.identified = False
        self.obs_version = ""
        self.websocket_version = ""

    def connect(self):
        self._ws.connect()
        try:
            hello = json.loads(self._ws.recv_text())
            if hello.get("op") != 0:
                raise ObsError("OBS sent an unexpected first message.")
            data = hello.get("d") or {}
            self.obs_version = str(data.get("obsVersion") or "")
            self.websocket_version = str(data.get("obsWebSocketVersion") or "")
            identify = {"rpcVersion": 1, "eventSubscriptions": 0}
            auth = data.get("authentication") or {}
            if auth:
                if not self._password:
                    raise ObsError(
                        "OBS is asking for its WebSocket password, and Jarvis "
                        "does not have one saved. Set it with obs_setup (type "
                        "the password — don't say it out loud).")
                identify["authentication"] = compute_authentication(
                    self._password, str(auth.get("salt") or ""),
                    str(auth.get("challenge") or ""))
            self._ws.send_text(json.dumps({"op": 1, "d": identify}))
            reply = json.loads(self._ws.recv_text())
            if reply.get("op") != 2:
                raise ObsError("OBS did not accept Jarvis's identify message.")
            self.identified = True
        except WebSocketClosed as exc:
            self.close()
            if exc.code == 4009:
                raise ObsError(
                    "OBS refused the WebSocket password — the password saved "
                    "in Jarvis does not match the one set in OBS. Set it "
                    "again with obs_setup (type it — don't say it out loud).")
            raise ObsError("OBS closed the connection (%s)." %
                           (exc.reason or exc.code))
        except socket.timeout:
            self.close()
            raise ObsError("OBS did not answer in time.")
        return self

    def close(self):
        self.identified = False
        self._ws.close()

    def request(self, request_type, request_data=None):
        """Send one request and return its responseData dict."""
        if not self.identified:
            raise ObsError("Jarvis is not connected to OBS.")
        self._request_seq += 1
        request_id = "jarvis-%d" % self._request_seq
        message = {"op": 6, "d": {"requestType": request_type,
                                  "requestId": request_id}}
        if request_data:
            message["d"]["requestData"] = request_data
        try:
            self._ws.send_text(json.dumps(message))
            deadline = time.time() + 15.0
            while True:
                reply = json.loads(self._ws.recv_text())
                if reply.get("op") != 7:
                    continue  # events and anything else: not our answer
                data = reply.get("d") or {}
                if data.get("requestId") != request_id:
                    continue
                status = data.get("requestStatus") or {}
                if not status.get("result"):
                    comment = status.get("comment") or "OBS said no."
                    raise ObsError("OBS could not do that: %s" % comment)
                return data.get("responseData") or {}
        except WebSocketClosed as exc:
            self.identified = False
            raise ObsError("The OBS connection dropped (%s)." %
                           (exc.reason or exc.code))
        except socket.timeout:
            raise ObsError("OBS did not answer that request in time.")


# ------------------------------------------------------------- shared session

_client = None


def _connect():
    """Connect (or reconnect) the shared OBS session from saved settings."""
    global _client
    with _LOCK:
        if _client is not None and _client.identified:
            return _client
        settings = load_settings()
        client = ObsClient(settings["host"], settings["port"],
                           settings["password"])
        try:
            client.connect()
        except (ConnectionRefusedError, socket.gaierror, OSError) as exc:
            raise ObsError(
                "Jarvis could not reach OBS at %s:%s — %s. Is OBS open, with "
                "its WebSocket server switched on? (In OBS: Tools, then "
                "WebSocket Server Settings.)" %
                (settings["host"], settings["port"], exc.__class__.__name__))
        _client = client
        return _client


def _disconnect():
    global _client
    with _LOCK:
        if _client is not None:
            _client.close()
            _client = None


def _run(action):
    """Run action(client) and turn every failure into a plain sentence."""
    try:
        return action(_connect())
    except ObsError as exc:
        _disconnect()
        return str(exc)
    except Exception as exc:  # never let a socket detail reach Solo raw
        _disconnect()
        return "Something went wrong talking to OBS (%s)." % exc.__class__.__name__


# --------------------------------------------------------------------- tools

def obs_setup(host="", port=0, password=None):
    """Save OBS connection settings and test them. Type the password — never say it out loud."""
    try:
        saved = save_settings(host, port, password)
    except ObsError as exc:
        return str(exc)
    _disconnect()
    status = obs_status()
    return ("Saved OBS settings for %s:%s (password %s). %s" %
            (saved["host"], saved["port"],
             "saved" if saved["password_set"] else "not set", status))


def obs_status():
    """Report whether OBS is reachable, its version, stream/record state and current scene."""
    def action(client):
        version = client.request("GetVersion")
        stream = client.request("GetStreamStatus")
        record = client.request("GetRecordStatus")
        scenes = client.request("GetSceneList")
        parts = ["OBS is connected (OBS %s, WebSocket %s)." %
                 (version.get("obsVersion") or client.obs_version or "?",
                  version.get("obsWebSocketVersion") or client.websocket_version or "?")]
        parts.append("Stream: %s." % ("LIVE" if stream.get("outputActive") else "off"))
        parts.append("Recording: %s." % ("on" if record.get("outputActive") else "off"))
        current = scenes.get("currentProgramSceneName") or ""
        if current:
            parts.append("Current scene: %s." % current)
        return " ".join(parts)
    return _run(action)


def obs_start_stream():
    """Start streaming in OBS."""
    def action(client):
        stream = client.request("GetStreamStatus")
        if stream.get("outputActive"):
            return "The stream is already live in OBS."
        client.request("StartStream")
        return "Stream started in OBS. You're live, Solo."
    return _run(action)


def obs_stop_stream():
    """Stop streaming in OBS."""
    def action(client):
        stream = client.request("GetStreamStatus")
        if not stream.get("outputActive"):
            return "The stream is not live in OBS right now."
        client.request("StopStream")
        return "Stream stopped in OBS."
    return _run(action)


def obs_start_recording():
    """Start recording in OBS."""
    def action(client):
        record = client.request("GetRecordStatus")
        if record.get("outputActive"):
            return "OBS is already recording."
        client.request("StartRecord")
        return "Recording started in OBS."
    return _run(action)


def obs_stop_recording():
    """Stop recording in OBS and report where the file landed."""
    def action(client):
        record = client.request("GetRecordStatus")
        if not record.get("outputActive"):
            return "OBS is not recording right now."
        data = client.request("StopRecord")
        path = data.get("outputPath") or ""
        return "Recording stopped in OBS.%s" % (
            (" Saved to %s." % path) if path else "")
    return _run(action)


def obs_list_scenes():
    """List the scenes in OBS, marking the one on air."""
    def action(client):
        scenes = client.request("GetSceneList")
        current = scenes.get("currentProgramSceneName") or ""
        names = [str(s.get("sceneName") or "") for s in scenes.get("scenes") or []]
        names = [n for n in names if n]
        if not names:
            return "OBS has no scenes yet."
        listing = ", ".join(("%s (on air)" % n) if n == current else n
                            for n in names)
        return "OBS scenes: %s." % listing
    return _run(action)


def obs_switch_scene(scene=""):
    """Switch OBS's program scene. With no scene name, list the scenes instead."""
    name = str(scene or "").strip()
    if not name:
        return ("Which scene? " + obs_list_scenes())
    def action(client):
        scenes = client.request("GetSceneList")
        names = [str(s.get("sceneName") or "") for s in scenes.get("scenes") or []]
        match = next((n for n in names if n.lower() == name.lower()), None)
        if match is None:
            known = ", ".join(n for n in names if n) or "none"
            return "OBS has no scene called \"%s\". Scenes: %s." % (name, known)
        if (scenes.get("currentProgramSceneName") or "") == match:
            return "\"%s\" is already the scene on air." % match
        client.request("SetCurrentProgramScene", {"sceneName": match})
        return "Switched OBS to the \"%s\" scene." % match
    return _run(action)


def obs_mute(source="", unmute=False):
    """Mute an OBS source (a mic, the game sound...). Pass unmute=True to unmute instead."""
    name = str(source or "").strip()
    if not name:
        return "Which source should I mute? Name one of your OBS sources, like your mic."
    def action(client):
        client.request("SetInputMute", {"inputName": name,
                                        "inputMuted": not bool(unmute)})
        return "%s \"%s\" in OBS." % ("Unmuted" if unmute else "Muted", name)
    return _run(action)


def obs_toggle_mute(source=""):
    """Toggle mute on an OBS source and report its new state."""
    name = str(source or "").strip()
    if not name:
        return "Which source should I toggle? Name one of your OBS sources, like your mic."
    def action(client):
        data = client.request("ToggleInputMute", {"inputName": name})
        muted = data.get("inputMuted")
        state = "muted" if muted else "unmuted"
        return "\"%s\" is now %s in OBS." % (name, state)
    return _run(action)


TOOLS = {
    "obs_setup": obs_setup,
    "obs_status": obs_status,
    "obs_start_stream": obs_start_stream,
    "obs_stop_stream": obs_stop_stream,
    "obs_start_recording": obs_start_recording,
    "obs_stop_recording": obs_stop_recording,
    "obs_list_scenes": obs_list_scenes,
    "obs_switch_scene": obs_switch_scene,
    "obs_mute": obs_mute,
    "obs_toggle_mute": obs_toggle_mute,
}
