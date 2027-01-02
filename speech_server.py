"""Speech server: one speech server for the whole house.

From Solo's Jarvis-others research (2026-12-30, top-5 #5; approved
2026-12-31): the Speaches pattern — the PC runs one small local
service that is simply "Jarvis's ears and mouth", behind the same
OpenAI-style API shape the brain connector already speaks
(brain_connector.py), but for speech:

    GET  /v1/models                 what ears and mouths are live
    POST /v1/audio/transcriptions   audio in  -> text out   (ears)
    POST /v1/audio/speech           text in   -> WAV out    (mouth)

Phone, tablet and any future satellite all send audio there and get
speech back: the good recogniser and the good voices live in one
place, every device sounds like the same Jarvis, and the phone
stops spending its own battery on listening. Spoken replies go
through the persona voice-delivery plan (voice_delivery.py), so a
persona sounds like itself on every device.

What is real here, and what is not — stated plainly:

- REAL: the server, the API, the routing, the delivery-plan
  performance, the WAV assembly (per-segment synthesis with real
  silence where a [sigh] / [laugh] pause lands). It binds to
  loopback by default; LAN access for the phone/tablet is an
  explicit opt-in (`--lan`, or JARVIS_SPEECH_SERVER_LAN=1) because
  the house network is Solo's call, not a default.
- ENGINE-DEPENDENT: the ears and mouths are pluggable. This module
  registers whatever the machine actually has — faster-whisper or
  Windows Speech for ears (the same local options voice.listen
  uses), Piper or pyttsx3-to-file for the mouth. In an environment
  with none of those installed, the endpoints answer with a clear
  503 naming what is missing — never a fake transcript, never
  silent fake audio. Install faster-whisper + a Piper voice on the
  PC (the Video Studio notes name the same pair) and the same
  server serves real speech with no code change.

Free and local only. Original implementation — Speaches supplied
the pattern (one OpenAI-shaped speech service), never code.
"""
import base64
import io
import json
import os
import subprocess
import sys
import threading
import urllib.error
import urllib.request
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DEFAULT_PORT = 8642


def base_url():
    override = (os.environ.get("JARVIS_SPEECH_SERVER") or "").strip().rstrip("/")
    if override:
        return override
    return "http://127.0.0.1:%d/v1" % DEFAULT_PORT


# ------------------------------------------------------------------- engines
# Each transcriber: fn(wav_bytes) -> text, raising on failure.
# Each synthesizer: fn(text, pitch, rate) -> WAV bytes, raising on failure.
# Registration is capability-based: an engine is only listed when its
# package/binary is actually present, so /v1/models never lies.

def _piper_synthesize(text, pitch, rate):
    import shutil
    import subprocess
    import tempfile
    import voice
    from config import PIPER_MODEL
    if not (os.path.exists(PIPER_MODEL) and shutil.which("piper")):
        raise RuntimeError("Piper is not set up on this computer.")
    fd, wav = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        subprocess.run(["piper", "--model", PIPER_MODEL, "--output_file", wav],
                       input=text.encode("utf-8"), check=True, capture_output=True)
        if pitch and pitch != 1.0:
            voice._anime_wav(wav, pitch)
        return Path(wav).read_bytes()
    finally:
        if os.path.exists(wav):
            os.remove(wav)


def _pyttsx3_synthesize(text, pitch, rate):
    import tempfile
    import pyttsx3
    fd, wav = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        engine = pyttsx3.init()
        engine.setProperty("rate", int(round(rate)))
        engine.save_to_file(text, wav)
        engine.runAndWait()
        data = Path(wav).read_bytes()
        if len(data) <= 44:  # header only: this driver cannot render to file
            raise RuntimeError("This computer's speech driver cannot "
                               "render speech to a file.")
        return data
    finally:
        if os.path.exists(wav):
            os.remove(wav)


def _faster_whisper_transcribe(wav_bytes):
    import voice
    return voice.transcribe_faster_whisper(wav_bytes)


def _windows_speech_transcribe(wav_bytes):
    import voice
    return voice.transcribe_windows_speech(wav_bytes)


def transcribers():
    """[(name, fn)] for every speech-to-text engine this machine has."""
    import importlib.util
    found = []
    try:
        if importlib.util.find_spec("faster_whisper") is not None:
            found.append(("faster-whisper", _faster_whisper_transcribe))
    except Exception:
        pass
    try:
        import voice
        if voice.windows_speech_available():
            found.append(("windows-speech", _windows_speech_transcribe))
    except Exception:
        pass
    return found


def synthesizers():
    """[(name, fn)] for every text-to-speech engine this machine has."""
    import importlib.util
    import shutil
    from config import PIPER_MODEL
    found = []
    if os.path.exists(PIPER_MODEL) and shutil.which("piper"):
        found.append(("piper", _piper_synthesize))
    try:
        if importlib.util.find_spec("pyttsx3") is not None:
            found.append(("pyttsx3", _pyttsx3_synthesize))
    except Exception:
        pass
    return found


# Test seam: when set (a list), these replace the discovered engines.
_FORCED_TRANSCRIBERS = None
_FORCED_SYNTHESIZERS = None


def _live_transcribers():
    return _FORCED_TRANSCRIBERS if _FORCED_TRANSCRIBERS is not None else transcribers()


def _live_synthesizers():
    return _FORCED_SYNTHESIZERS if _FORCED_SYNTHESIZERS is not None else synthesizers()


# ------------------------------------------------------------------ wav help

def _wav_params(data):
    with wave.open(io.BytesIO(data), "rb") as src:
        return src.getparams(), src.readframes(src.getnframes())


def _silence_wav(params, pause_ms):
    out = io.BytesIO()
    with wave.open(out, "wb") as dst:
        dst.setparams(params)
        frames = int(params.framerate * pause_ms / 1000.0)
        dst.writeframes(b"\x00" * frames * params.nchannels * params.sampwidth)
    return out.getvalue()


def _concat_wavs(parts):
    """Join WAV byte strings that share parameters, in order."""
    if len(parts) == 1:
        return parts[0]
    params, frames = _wav_params(parts[0])
    chunks = [frames]
    for part in parts[1:]:
        other, frames = _wav_params(part)
        if (other.nchannels, other.sampwidth, other.framerate) != \
                (params.nchannels, params.sampwidth, params.framerate):
            raise RuntimeError("Speech segments came back in different "
                               "audio formats and cannot be joined.")
        chunks.append(frames)
    out = io.BytesIO()
    with wave.open(out, "wb") as dst:
        dst.setparams(params)
        for chunk in chunks:
            dst.writeframes(chunk)
    return out.getvalue()


# --------------------------------------------------------------- speech work

def transcribe(wav_bytes):
    """Audio -> text through the first live ear. Raises RuntimeError
    with a plain message when no ear is installed or all fail."""
    engines = _live_transcribers()
    if not engines:
        raise RuntimeError(
            "No speech-to-text engine is installed on this computer yet "
            "(faster-whisper or Windows Speech). The speech server is "
            "running, but it has no ears until one is installed.")
    errors = []
    for _name, fn in engines:
        try:
            text = fn(wav_bytes)
            if text:
                return text
        except Exception as exc:
            errors.append(str(exc))
    raise RuntimeError("No ear could understand that recording. (%s)"
                       % "; ".join(errors)[:200])


def synthesize(text, persona=""):
    """Text -> WAV bytes through the first live mouth, performed with
    the persona's voice-delivery plan (voice_delivery.py)."""
    engines = _live_synthesizers()
    if not engines:
        raise RuntimeError(
            "No text-to-speech engine is installed on this computer yet "
            "(a Piper voice or pyttsx3). The speech server is running, "
            "but it has no mouth until one is installed.")
    import voice_delivery
    try:
        import personas
        pid = persona or personas.active_persona_id()
    except Exception:
        pid = persona or ""
    try:
        import voice as voice_mod
        style = voice_mod.VOICE_STYLES[voice_mod.voice_style()]
        base_pitch, base_rate = style["pitch"] or 1.0, style["rate"]
    except Exception:
        base_pitch, base_rate = 1.0, 185
    segments = voice_delivery.plan(text, pid, base_pitch=base_pitch,
                                   base_rate=base_rate)
    _name, fn = engines[0]
    # Synthesize every spoken segment first (in order), then assemble:
    # a pause can only become silence once one real segment has taught
    # us the audio format — and a leading [sigh] still deserves its
    # pause, so assembly happens after, not during, synthesis.
    rendered = []  # ("audio", bytes) | ("pause", ms)
    params = None
    for segment in segments:
        if segment["pause_ms"]:
            rendered.append(("pause", segment["pause_ms"]))
            continue
        if not segment["text"]:
            continue
        data = fn(segment["text"], segment["pitch"], segment["rate"])
        if params is None:
            params, _frames = _wav_params(data)
        rendered.append(("audio", data))
    if params is None:
        raise RuntimeError("Nothing to say.")
    parts = [(_silence_wav(params, value) if kind == "pause" else value)
             for kind, value in rendered]
    return _concat_wavs(parts)


# -------------------------------------------------------------------- server

def _error(status, message):
    return status, "application/json", json.dumps(
        {"error": {"message": message, "type": "speech_server_error"}}
    ).encode("utf-8")


def _parse_multipart(body, content_type):
    """Minimal multipart/form-data reader: {field: (filename, bytes)}."""
    marker = "boundary="
    if marker not in content_type:
        return {}
    boundary = content_type.split(marker, 1)[1].strip().strip('"')
    delimiter = ("--" + boundary).encode("utf-8")
    fields = {}
    for part in body.split(delimiter):
        if b"\r\n\r\n" not in part:
            continue
        head, data = part.split(b"\r\n\r\n", 1)
        data = data.rstrip(b"\r\n")
        if data.endswith(b"--"):
            data = data[:-2].rstrip(b"\r\n")
        name = None
        filename = None
        for line in head.decode("utf-8", "replace").splitlines():
            if "content-disposition" in line.lower():
                for piece in line.split(";"):
                    piece = piece.strip()
                    if piece.startswith("name="):
                        name = piece[5:].strip('"')
                    elif piece.startswith("filename="):
                        filename = piece[9:].strip('"')
        if name:
            fields[name] = (filename, data)
    return fields


def _handle(method, path, body, content_type):
    """The whole API, transport-free so tests can call it directly.
    Returns (status, content_type, bytes)."""
    if method == "GET" and path in ("/v1/models", "/models"):
        data = []
        for name, _fn in _live_transcribers():
            data.append({"id": "whisper-%s" % name, "object": "model",
                         "kind": "transcription", "engine": name})
        for name, _fn in _live_synthesizers():
            data.append({"id": "tts-%s" % name, "object": "model",
                         "kind": "speech", "engine": name})
        return 200, "application/json", json.dumps(
            {"object": "list", "data": data}).encode("utf-8")
    if method == "POST" and path in ("/v1/audio/transcriptions", "/audio/transcriptions"):
        audio = None
        if "multipart/form-data" in content_type:
            fields = _parse_multipart(body, content_type)
            if "file" in fields:
                audio = fields["file"][1]
        elif "application/json" in content_type:
            try:
                payload = json.loads(body.decode("utf-8") or "{}")
                audio = base64.b64decode(payload.get("audio") or "")
            except (ValueError, TypeError):
                return _error(400, "The request body was not valid JSON "
                                   "with a base64 'audio' field.")
        if not audio:
            return _error(400, "No audio was sent. Send a 'file' part "
                               "(multipart) or a base64 'audio' field (JSON).")
        try:
            text = transcribe(audio)
        except RuntimeError as exc:
            return _error(503, str(exc))
        payload = {"text": text}
        # Speaker note (Solo, 2027-01-02): when Lady Bear's voiceprint
        # is enrolled (voiceprint.py, stored on this PC only), every
        # transcription also carries how well the voice matched hers,
        # so callers can tell her apart from the room. A heuristic
        # score, reported as-is — never a certainty.
        try:
            import voiceprint
            match = voiceprint.verify(audio)
            if match.get("enrolled"):
                payload["speaker"] = match
        except Exception:
            pass
        return 200, "application/json", json.dumps(payload).encode("utf-8")
    if method == "POST" and path in ("/v1/audio/speech", "/audio/speech"):
        try:
            payload = json.loads(body.decode("utf-8") or "{}")
        except ValueError:
            return _error(400, "The request body was not valid JSON.")
        text = str(payload.get("input") or "").strip()
        if not text:
            return _error(400, "No 'input' text was sent.")
        persona = str(payload.get("persona") or payload.get("voice") or "")
        try:
            data = synthesize(text, persona=persona)
        except RuntimeError as exc:
            return _error(503, str(exc))
        return 200, "audio/wav", data
    return _error(404, "Unknown speech-server path: %s" % path)


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):  # keep the console quiet
        pass

    def _dispatch(self, method):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        status, ctype, data = _handle(method, self.path.split("?")[0], body,
                                      self.headers.get("Content-Type") or "")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if method != "HEAD":
            self.wfile.write(data)

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")


def make_server(host="127.0.0.1", port=DEFAULT_PORT):
    return ThreadingHTTPServer((host, port), _Handler)


# ------------------------------------------------------- app-owned child
#
# The app starts its speech server itself (added with the own-window
# fix, 2027-01-01): Solo should never have to open a second program
# or a terminal to give Jarvis his house voice. launcher.py calls
# start_child() at launch and stop_child() on exit; the child is
# invisible (no window, output discarded) and loopback-only. When a
# server is already answering — Solo started one by hand, or another
# Jarvis instance did — start_child() adopts it and starts nothing.

_child = None
_child_lock = threading.Lock()


def _server_answering():
    _models, error = server_models(timeout=1)
    return not error


def child_running():
    """True when the app-started speech-server child is alive."""
    with _child_lock:
        return _child is not None and _child.poll() is None


def start_child():
    """Start the speech server as the app's own child, if not running.

    Returns "already" (a server is answering), "started", or
    "failed: ..." — honestly, so the caller can surface it.
    """
    global _child
    if _server_answering():
        return "already"
    with _child_lock:
        if _child is not None and _child.poll() is None:
            return "started"
        try:
            if getattr(sys, "frozen", False):
                cmd = [sys.executable, "--speech-server"]
            else:
                cmd = [sys.executable, str(Path(__file__).resolve())]
            kwargs = {"stdout": subprocess.DEVNULL,
                      "stderr": subprocess.DEVNULL}
            if os.name == "nt":
                kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
            _child = subprocess.Popen(cmd, **kwargs)
        except Exception as exc:
            return "failed: %s" % exc
    return "started"


def stop_child():
    """Stop the app-started speech-server child, if it is running."""
    global _child
    with _child_lock:
        child, _child = _child, None
    if child is not None and child.poll() is None:
        try:
            child.terminate()
            child.wait(timeout=5)
        except Exception:
            try:
                child.kill()
            except Exception:
                pass


def serve(host="127.0.0.1", port=DEFAULT_PORT):
    server = make_server(host, port)
    print("Jarvis speech server listening on http://%s:%d/v1 "
          "(Ctrl+C to stop)" % (host, port))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


# -------------------------------------------------------------------- client

def _post(path, payload, timeout=30):
    req = urllib.request.Request(
        base_url() + path, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.headers.get_content_type(), resp.read()


def server_models(timeout=3):
    """The model list of a running speech server. (models, error)."""
    try:
        req = urllib.request.Request(base_url() + "/models", method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
        return data.get("data") or [], None
    except (urllib.error.URLError, ConnectionError, OSError, ValueError) as exc:
        return [], "No speech server answered at %s (%s)." % (base_url(), exc)


def transcribe_via_server(wav_bytes, timeout=60):
    _ctype, data = _post("/audio/transcriptions",
                         {"audio": base64.b64encode(wav_bytes).decode("ascii")},
                         timeout=timeout)
    return json.loads(data.decode("utf-8", "replace")).get("text") or ""


def speak_via_server(text, persona="", timeout=60):
    """Ask the house speech server to say a line; returns WAV bytes."""
    _ctype, data = _post("/audio/speech",
                         {"input": text, "persona": persona}, timeout=timeout)
    return data


# --------------------------------------------------------------------- tools

def speech_server_status():
    """Report the house speech server: which ears (speech-to-text) and mouths (text-to-speech) this computer actually has, and whether the server is answering. Engines are never faked — an engine is listed only when it is installed."""
    ears = [name for name, _fn in transcribers()]
    mouths = [name for name, _fn in synthesizers()]
    lines = ["House speech server: %s" % base_url(),
             "Ears on this computer: %s." % (", ".join(ears) if ears else
              "none installed yet (faster-whisper or Windows Speech)"),
             "Mouths on this computer: %s." % (", ".join(mouths) if mouths else
              "none installed yet (a Piper voice or pyttsx3)")]
    models, error = server_models()
    if error:
        lines.append("Server: not running. Start it with: python speech_server.py "
                     "(add --lan only when Solo wants the phone and tablet to "
                     "reach it over the house Wi-Fi).")
    else:
        lines.append("Server: answering, with %d speech model(s) live."
                     % len(models))
    return "\n".join(lines)


def speech_server_say(text="", persona=""):
    """Say a line through the house speech server, so the shared house voice speaks it. Needs the server running (speech_server_status shows how); the reply is honest when it is not."""
    line = " ".join(str(text or "").split()).strip()
    if not line:
        return "Tell me what to say."
    try:
        data = speak_via_server(line, persona=persona)
    except urllib.error.HTTPError as exc:
        try:
            detail = json.loads(exc.read().decode("utf-8", "replace"))["error"]["message"]
        except Exception:
            detail = str(exc)
        return "The speech server could not say that: %s" % detail
    except (urllib.error.URLError, ConnectionError, OSError):
        return ("The speech server is not running. Start it with: "
                "python speech_server.py — then I can say it through the "
                "house voice.")
    import tempfile
    import voice
    fd, wav = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        Path(wav).write_bytes(data)
        voice._play_wav(wav)
    finally:
        if os.path.exists(wav):
            os.remove(wav)
    return "Said through the house speech server: %s" % line


TOOLS = {
    "speech_server_status": speech_server_status,
    "speech_server_say": speech_server_say,
}


if __name__ == "__main__":
    import sys
    args = sys.argv[1:]
    port = DEFAULT_PORT
    host = "127.0.0.1"
    if "--port" in args:
        port = int(args[args.index("--port") + 1])
    if "--lan" in args or os.environ.get("JARVIS_SPEECH_SERVER_LAN") == "1":
        host = "0.0.0.0"
        print("LAN mode: the phone and tablet on this house Wi-Fi can "
              "reach the speech server. Only run it this way at home.")
    serve(host=host, port=port)
