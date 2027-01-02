"""Jarvis's own brain: the model runs INSIDE Jarvis, nowhere else.

Solo's direction (2027-01-01, clarified the same day): Jarvis should
have his OWN brain, and it must run **by itself inside Jarvis** — no
external programs for Solo to install or run (no Ollama, no LM
Studio), no rented GPU, no API, no accounts, no keys. She opens
Jarvis; the brain is simply there, running, because Jarvis carries it.

How that is built here:

- **Embedded runtime.** Inference runs through llama.cpp (MIT) that
  Jarvis carries as his own internal component, in one of two forms,
  resolved in this order:
  1. the `llama_cpp` Python binding, loaded **in Jarvis's own
     process** (the same engine brain._chat_llamacpp uses), or
  2. a `llama-server` binary **bundled in Jarvis's own runtime
     folder** (`runtime/` beside the app, or the assistant data
     folder's `runtime/`), which Jarvis starts as a child process on
     a loopback port he picks, health-checks, and stops on exit.
  Either way Jarvis starts the brain when he starts (warm_up, called
  from main.py on a background thread) and stops it when he stops
  (stop(), plus atexit for the child process). From Solo's side there
  is no second program to open, ever.
- **The model ships inside Jarvis.** A GGUF model (the shelf's
  vetted "steady-bear": Qwen2.5-1.5B-Instruct Q4_K_M, Apache-2.0,
  ~1.0 GB) is bundled into the app at packaging time and lives at
  config.BUNDLED_MODEL_PATH (`bundled_model/` inside the app).
  installed_models() always counts it, so a fresh install has a
  working brain from the first run — nothing to download, ever.
  Bigger brains remain available as OPTIONAL shelf extras in
  model_profiles.MODEL_DIR (Jarvis's data folder, jarvis_models/);
  own_brain_download_model fetches one only when Solo asks for it.
  Only if a copy of Jarvis somehow has no model anywhere is the own
  brain asleep: everything falls back to the existing brains, and
  the status tools say plainly that the model is missing from that
  copy — they never pitch a download.
- **Model choice rides the existing brain layers.** The model picker
  (model_picker.py, layer 1) informs which installed GGUF the own
  brain loads: Solo's saved override / the picker's recommendation
  when it names an installed file, then the biggest file the
  machine's tier can carry. The own brain is also listed in the
  picker as a first-class choice ("Jarvis's own brain (embedded)"),
  and the Jarvis persona defaults to it whenever it is available
  (brain.chat tries it first; see try_chat).
- **Memory rides the existing per-persona memory** (memory_engine.py):
  own_brain_ask feeds the persona's remembered facts into the prompt
  and notes the conversation back, in the persona's own partition.
  No parallel memory is invented here.
- **Streaming and timeouts.** chat(..., on_token=callback) streams
  reply chunks as they are generated. Every chat runs on a daemon
  worker thread joined with the caller's timeout, so a stuck runtime
  can never hang the app — the call raises OwnBrainUnavailable and
  the fallback brains answer instead.

What is NOT here, by design: no HTTP calls to any model server Solo
runs, no cloud endpoints, no API keys or token boxes in any screen.
(The bundled-server form talks only to Jarvis's own child process on
127.0.0.1 — a part of Jarvis himself, started and stopped by Jarvis.)

Packaging note (honest): this module is the complete integration and
launcher. The llama.cpp runtime itself is bundled at packaging time —
either `pip install llama-cpp-python` into Jarvis's environment, or a
`llama-server` binary placed in the runtime folder (see
docs/OWN-BRAIN.md and SETUP-PC.md) — and so is the bundled brain
model (see EMBEDDED-BRAIN-WORKFLOW-DIFF.md). Until the runtime is
present, detection reports the brain asleep and the fallback brains
serve.

Free and local only. Original implementation; llama.cpp is MIT.
"""
import atexit
import json
import os
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

_LOCK = threading.RLock()

CHOICE_NAME = "Jarvis's own brain (embedded)"

# Optional extra brains Solo can ask Jarvis to fetch (free, from
# Hugging Face, through model_profiles.install_local_model — which
# asks Solo first). These are shelf extras only: the brain Jarvis
# ships with is the bundled model in config.BUNDLED_MODEL_PATH. The
# 7B Q4_K_M file is ~4.7 GB: it fits a 6 GB VRAM card with room for
# context. The 3B is the smaller fallback for tight machines.
RECOMMENDED_REPO = "Qwen/Qwen2.5-Coder-7B-Instruct-GGUF"
RECOMMENDED_FILE = "qwen2.5-coder-7b-instruct-q4_k_m.gguf"
FALLBACK_REPO = "bartowski/Llama-3.2-3B-Instruct-GGUF"
FALLBACK_FILE = "Llama-3.2-3B-Instruct-Q4_K_M.gguf"

CACHE_SECONDS = 10.0     # how long a detection result is trusted
START_TIMEOUT = 60.0     # loading a model into memory/VRAM takes a moment
DEFAULT_TIMEOUT = 120    # seconds; a thinking model gets real time


class OwnBrainUnavailable(Exception):
    """The own brain cannot answer (no runtime, no model, or it stalled)."""


# ------------------------------------------------------------------- runtimes
#
# A runtime is Jarvis's own inference engine, behind one small
# interface: probe() (can it run here?), start(model_path) / stop(),
# and chat(messages, on_token) -> reply text. own_brain never talks to
# anything else.

class InProcessRuntime:
    """llama.cpp's Python binding, loaded inside Jarvis's own process."""

    name = "llama.cpp (in Jarvis's process)"

    def __init__(self):
        self._llama = None
        self._model_path = None

    def probe(self):
        try:
            import llama_cpp  # noqa: F401
            return True
        except Exception:
            return False

    def start(self, model_path):
        if self._llama is not None and self._model_path == str(model_path):
            return
        self.stop()
        from llama_cpp import Llama
        import config
        self._llama = Llama(model_path=str(model_path),
                            n_ctx=config.LLAMA_CTX, verbose=False)
        self._model_path = str(model_path)

    def stop(self):
        self._llama = None
        self._model_path = None

    @property
    def running(self):
        return self._llama is not None

    def chat(self, messages, on_token=None):
        if self._llama is None:
            raise OwnBrainUnavailable("The embedded runtime is not started.")
        if on_token is None:
            result = self._llama.create_chat_completion(
                messages=messages, temperature=0.3, max_tokens=1024)
            return result["choices"][0]["message"]["content"] or ""
        chunks = []
        stream = self._llama.create_chat_completion(
            messages=messages, temperature=0.3, max_tokens=1024, stream=True)
        for part in stream:
            delta = (part["choices"][0].get("delta") or {}).get("content") or ""
            if delta:
                chunks.append(delta)
                _safe_token(on_token, delta)
        return "".join(chunks)


def runtime_dirs():
    """Folders where a bundled llama-server binary may live."""
    dirs = []
    override = (os.environ.get("JARVIS_RUNTIME_DIR") or "").strip()
    if override:
        dirs.append(Path(override).expanduser())
    dirs.append(Path(__file__).resolve().parent / "runtime")
    try:
        import config
        dirs.append(config.ASSISTANT_DIR / "runtime")
    except Exception:
        pass
    return dirs


def _server_binary():
    names = ("llama-server.exe", "llama-server") if os.name == "nt" \
        else ("llama-server", "llama-server.exe")
    for folder in runtime_dirs():
        for name in names:
            candidate = folder / name
            if candidate.is_file():
                return candidate
    return None


class BundledServerRuntime:
    """A llama-server binary bundled with Jarvis, run as his own child.

    Jarvis picks a free loopback port, starts the binary with the
    chosen GGUF, waits for its health check, and terminates it on
    stop()/exit. Solo never sees or manages this process — it is a
    component of Jarvis, not a program she runs.
    """

    name = "llama.cpp (bundled, started by Jarvis)"

    def __init__(self):
        self._proc = None
        self._port = None
        self._model_path = None

    def probe(self):
        return _server_binary() is not None

    def start(self, model_path):
        if self._proc is not None and self._proc.poll() is None \
                and self._model_path == str(model_path):
            return
        self.stop()
        binary = _server_binary()
        if binary is None:
            raise OwnBrainUnavailable(
                "No bundled llama-server binary in Jarvis's runtime folder.")
        import config
        import socket
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        self._port = sock.getsockname()[1]
        sock.close()
        cmd = [str(binary), "-m", str(model_path), "--host", "127.0.0.1",
               "--port", str(self._port), "-c", str(config.LLAMA_CTX)]
        try:
            self._proc = subprocess.Popen(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as exc:
            self._proc = None
            raise OwnBrainUnavailable(
                "Jarvis could not start his bundled runtime: %s" % exc) from exc
        self._model_path = str(model_path)
        atexit.register(self.stop)
        deadline = time.monotonic() + START_TIMEOUT
        while time.monotonic() < deadline:
            if self._proc.poll() is not None:
                raise OwnBrainUnavailable(
                    "Jarvis's bundled runtime exited while loading the model.")
            try:
                req = urllib.request.Request(
                    "http://127.0.0.1:%d/health" % self._port, method="GET")
                with urllib.request.urlopen(req, timeout=2) as resp:
                    if resp.status == 200:
                        return
            except Exception:
                time.sleep(0.25)
        self.stop()
        raise OwnBrainUnavailable(
            "Jarvis's bundled runtime did not become ready in time.")

    def stop(self):
        proc, self._proc = self._proc, None
        self._model_path = None
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    @property
    def running(self):
        return self._proc is not None and self._proc.poll() is None

    def chat(self, messages, on_token=None):
        if not self.running:
            raise OwnBrainUnavailable("The bundled runtime is not running.")
        payload = {"messages": list(messages), "temperature": 0.3,
                   "stream": on_token is not None}
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            "http://127.0.0.1:%d/v1/chat/completions" % self._port,
            data=data, headers={"Content-Type": "application/json"},
            method="POST")
        try:
            resp = urllib.request.urlopen(req, timeout=DEFAULT_TIMEOUT)
        except (urllib.error.URLError, ConnectionError, OSError) as exc:
            raise OwnBrainUnavailable(
                "Jarvis's bundled runtime stopped answering (%s)." % exc) from exc
        chunks = []
        with resp:
            if on_token is None:
                body = resp.read().decode("utf-8", "replace")
                obj = json.loads(body) if body.strip() else {}
                choices = obj.get("choices") or []
                if choices:
                    chunks.append(
                        (choices[0].get("message") or {}).get("content") or "")
            else:
                for raw in resp:
                    line = raw.decode("utf-8", "replace").strip()
                    if not line.startswith("data:"):
                        continue
                    data_text = line[5:].strip()
                    if data_text == "[DONE]":
                        break
                    try:
                        obj = json.loads(data_text)
                    except ValueError:
                        continue
                    choices = obj.get("choices") or []
                    if choices:
                        delta = (choices[0].get("delta") or {}).get("content") or ""
                        if delta:
                            chunks.append(delta)
                            _safe_token(on_token, delta)
        return "".join(chunks)


def _safe_token(on_token, chunk):
    try:
        on_token(chunk)
    except Exception:
        pass  # a broken display callback never kills a reply


_registered_runtime = None
_runtime_cache = {"resolved": False, "runtime": None}


def register_runtime(runtime):
    """Register a runtime to use instead of resolving the real ones.

    This is the seam the tests use (a fake runtime), and a future
    packaging step can use it too. Pass None to clear.
    """
    global _registered_runtime
    with _LOCK:
        _registered_runtime = runtime
        _runtime_cache["resolved"] = False
        _runtime_cache["runtime"] = None
        _cache["status"] = None
        _cache["at"] = 0.0


def _make_runtime():
    """Resolve the embedded runtime Jarvis will use, or None."""
    with _LOCK:
        if _registered_runtime is not None:
            return _registered_runtime
        if _runtime_cache["resolved"]:
            return _runtime_cache["runtime"]
        chosen = None
        for candidate in (InProcessRuntime(), BundledServerRuntime()):
            try:
                if candidate.probe():
                    chosen = candidate
                    break
            except Exception:
                continue
        _runtime_cache["resolved"] = True
        _runtime_cache["runtime"] = chosen
        return chosen


# --------------------------------------------------------------------- models

def _model_dir():
    try:
        import model_profiles
        return Path(model_profiles.MODEL_DIR)
    except Exception:
        return None


def installed_models():
    """GGUF model files Jarvis carries (Paths, may be []).

    That is the brain bundled inside the app itself (config's
    BUNDLED_MODEL_PATH — present in every packaged copy) plus any
    optional extra models in Jarvis's own model folder.
    """
    files = []
    try:
        import config
        bundled = Path(config.BUNDLED_MODEL_PATH)
        if bundled.is_file():
            files.append(bundled)
    except Exception:
        pass
    folder = _model_dir()
    if folder is not None:
        try:
            if folder.is_dir():
                files.extend(sorted(folder.glob("*.gguf")))
        except OSError:
            pass
    return files


def _choose_model(persona, files):
    """Which installed GGUF the own brain loads, via the model picker.

    The picker (layer 1) knows Solo's saved choices and this machine's
    tier: its recommendation wins when it names an installed file;
    otherwise the biggest installed file the tier can carry; otherwise
    the file config already selects; otherwise the smallest file (the
    one most certain to load).
    """
    if not files:
        return None
    by_name = {p.name.lower(): p for p in files}
    try:
        import model_picker
        rec = model_picker.recommend(persona)
        wanted = str(rec.get("model") or "").lower()
        if wanted:
            for name, path in by_name.items():
                if wanted in name or name.replace(".gguf", "") in wanted:
                    return path
        profile = model_picker.machine_profile()
        _suggested, cap = model_picker._tier_row(profile["tier"])
        fitting = [p for p in files
                   if (model_picker._params_billions(p.name) or 0) <= cap
                   and model_picker._params_billions(p.name) is not None]
        if fitting:
            return max(fitting,
                       key=lambda p: model_picker._params_billions(p.name))
    except Exception:
        pass
    try:
        import config
        selected = Path(config.LLAMA_MODEL_PATH)
        if selected.name.lower() in by_name:
            return by_name[selected.name.lower()]
    except Exception:
        pass
    return min(files, key=lambda p: p.stat().st_size if p.exists() else 0)


# ------------------------------------------------------------------ detection

_cache = {"at": 0.0, "status": None}


def detect(persona="", force=False):
    """Is Jarvis's own brain ready to think, and with what?

    Returns {available, runtime, models, model, model_path, error}.
    'Available' means: an embedded runtime is present AND a model
    file is installed. Cached for CACHE_SECONDS; never raises.
    """
    pid = str(persona or "").strip().lower()
    now = time.monotonic()
    with _LOCK:
        cached = _cache["status"]
        if (not force and cached is not None
                and now - _cache["at"] < CACHE_SECONDS
                and cached.get("_persona") == pid):
            return {k: v for k, v in cached.items() if not k.startswith("_")}
    status = {"available": False, "runtime": None, "models": [],
              "model": "", "model_path": "", "error": None, "_persona": pid}
    runtime = _make_runtime()
    if runtime is not None:
        try:
            if not runtime.probe():
                runtime = None
        except Exception:
            runtime = None
    if runtime is not None:
        status["runtime"] = runtime.name
    files = installed_models()
    status["models"] = [p.name for p in files]
    chosen = _choose_model(pid, files)
    if chosen is not None:
        status["model"] = chosen.name
        status["model_path"] = str(chosen)
    if runtime is None:
        status["error"] = (
            "Jarvis's embedded runtime is missing from this copy of Jarvis.")
    elif not files:
        status["error"] = (
            "No brain model is installed in this copy of Jarvis.")
    else:
        status["available"] = True
    with _LOCK:
        _cache["status"] = status
        _cache["at"] = time.monotonic()
    return {k: v for k, v in status.items() if not k.startswith("_")}


def available(persona=""):
    """True when the own brain can think for this persona right now."""
    return detect(persona).get("available", False)


# ------------------------------------------------------------------ lifecycle

_started = {"runtime": None, "model_path": "", "ready": None, "error": None}


def _start_runtime(runtime, model_path):
    try:
        runtime.start(model_path)
        _started["error"] = None
    except Exception as exc:
        _started["error"] = str(exc)
    finally:
        if _started["ready"] is not None:
            _started["ready"].set()


def _ensure_started(status, timeout):
    """Start the embedded runtime if needed; wait (bounded) until ready."""
    runtime = _make_runtime()
    if runtime is not None:
        try:
            if not runtime.probe():
                runtime = None
        except Exception:
            runtime = None
    if runtime is None:
        raise OwnBrainUnavailable(status["error"] or "No embedded runtime.")
    model_path = status["model_path"]
    with _LOCK:
        if _started["runtime"] is runtime and _started["model_path"] == model_path \
                and getattr(runtime, "running", False):
            return runtime
        if _started["ready"] is None or _started["ready"].is_set():
            _started["runtime"] = runtime
            _started["model_path"] = model_path
            _started["ready"] = threading.Event()
            _started["error"] = None
            threading.Thread(target=_start_runtime,
                             args=(runtime, model_path), daemon=True).start()
        ready = _started["ready"]
    if not ready.wait(timeout=max(1.0, timeout)):
        raise OwnBrainUnavailable(
            "Jarvis's own brain is still loading its model; try again in "
            "a moment.")
    if _started["error"]:
        raise OwnBrainUnavailable(_started["error"])
    return runtime


def warm_up(persona=""):
    """Startup hook: detect, and start loading the model in the background.

    Called from main.py on a background thread. Never raises, never
    blocks startup: if the brain cannot start, the fallback brains
    are in charge, exactly as before.
    """
    try:
        status = detect(persona, force=True)
        if status["available"]:
            runtime = _make_runtime()
            with _LOCK:
                if _started["ready"] is None or _started["ready"].is_set():
                    _started["runtime"] = runtime
                    _started["model_path"] = status["model_path"]
                    _started["ready"] = threading.Event()
                    _started["error"] = None
                    threading.Thread(target=_start_runtime,
                                     args=(runtime, status["model_path"]),
                                     daemon=True).start()
        return status
    except Exception:
        return {"available": False, "runtime": None, "models": [],
                "model": "", "model_path": "", "error": "warm-up failed"}


def stop():
    """Stop the embedded runtime (Jarvis shutting down / switching)."""
    with _LOCK:
        runtime = _started["runtime"]
        _started["runtime"] = None
        _started["model_path"] = ""
        _started["ready"] = None
        _started["error"] = None
    if runtime is not None:
        try:
            runtime.stop()
        except Exception:
            pass


def startup_check(persona=""):
    """A one-line startup report: which brain is in charge, and why."""
    status = detect(persona)
    if status["available"]:
        return ("%s is awake: model '%s', running inside Jarvis (%s)."
                % (CHOICE_NAME, status["model"], status["runtime"]))
    return ("%s is asleep, so the built-in brains are in charge. %s"
            % (CHOICE_NAME, status["error"] or ""))


# ---------------------------------------------------------------------- chat

def chat(messages, persona="", model="", timeout=DEFAULT_TIMEOUT,
         on_token=None, json_format=False):
    """Ask Jarvis's own brain. Returns the reply text.

    The generation runs on a daemon worker thread joined with
    `timeout`: a stalled runtime raises OwnBrainUnavailable instead of
    hanging the app. With on_token, reply chunks stream to the
    callback as they are generated; the full text is still returned.
    `model` may name another installed GGUF file to think with.
    (json_format is accepted for brain.chat compatibility; the
    embedded runtime follows the system prompt's JSON instruction,
    like the existing llamacpp path in brain.py.)
    """
    status = detect(persona)
    if not status["available"]:
        raise OwnBrainUnavailable(status["error"] or
                                  "Jarvis's own brain is not available.")
    if model:
        wanted = " ".join(str(model).split()).strip().lower()
        for path in installed_models():
            if path.name.lower() == wanted:
                status = dict(status, model=path.name,
                              model_path=str(path))
                break
    runtime = _ensure_started(status, timeout)
    result = {}

    def work():
        try:
            result["text"] = runtime.chat(messages, on_token=on_token)
        except Exception as exc:
            result["error"] = exc

    worker = threading.Thread(target=work, daemon=True)
    worker.start()
    worker.join(timeout=max(1.0, timeout))
    if worker.is_alive():
        raise OwnBrainUnavailable(
            "Jarvis's own brain did not answer in time; the built-in "
            "brains will take this one.")
    if "error" in result:
        raise OwnBrainUnavailable(str(result["error"]))
    text = result.get("text") or ""
    if not text.strip():
        raise OwnBrainUnavailable("Jarvis's own brain returned an empty reply.")
    return text


def try_chat(messages, persona="", model="", json_format=False):
    """The own brain's reply, or None when it is not available.

    This is the hook brain.chat uses: the Jarvis persona thinks with
    his own brain whenever it is awake, and with the existing brains
    whenever it is not — with no error either way.
    """
    try:
        return chat(messages, persona=persona, model=model,
                    json_format=json_format)
    except OwnBrainUnavailable:
        return None
    except Exception:
        return None


def _fallback_chat(messages):
    """The existing brains, exactly as they were before the own brain."""
    import brain
    return brain.chat(messages)


def chat_or_fallback(messages, persona="", model=""):
    """Own brain first; the existing brains when it cannot answer.

    Never raises for a sleeping own brain — the fallback is the whole
    point. (brain.chat itself may still raise BrainOffline when every
    built-in engine is down; callers already guard for that.)
    """
    reply = try_chat(messages, persona=persona, model=model)
    if reply is not None:
        return reply
    return _fallback_chat(messages)


# --------------------------------------------------------------------- tools

def own_brain_status():
    """Report Jarvis's own brain: whether his embedded runtime and model are ready inside Jarvis, which model he thinks with, and what happens on first run. No accounts or keys exist in this design, so none are ever shown."""
    status = detect(force=True)
    lines = ["%s: %s." % (CHOICE_NAME,
                          "AWAKE" if status["available"] else "asleep"),
             "Runtime: %s." % (status["runtime"] or "missing from this copy"),
             "Model folder: %s." % (_model_dir() or "(unknown)")]
    if status["models"]:
        lines.append("Installed models: %s." % ", ".join(status["models"][:12]))
    if status["available"]:
        running = getattr(_make_runtime(), "running", False)
        lines.append("Jarvis thinks with: %s (%s)."
                     % (status["model"],
                        "loaded and running" if running else "loads when Jarvis starts"))
    elif status["error"]:
        lines.append(status["error"])
    lines.append("The brain starts and stops with Jarvis — there is no "
                 "other program to open. When it is asleep, the built-in "
                 "brains answer instead.")
    return "\n".join(lines)


def own_brain_models():
    """List the brain model files stored in Jarvis's own model folder, with sizes."""
    files = installed_models()
    if not files:
        return "No brain model is installed in this copy of Jarvis."
    lines = ["Brain models in %s:" % _model_dir()]
    for path in files:
        try:
            size = path.stat().st_size / (1024 ** 3)
            lines.append("- %s (%.2f GiB)" % (path.name, size))
        except OSError:
            lines.append("- %s" % path.name)
    return "\n".join(lines)


def own_brain_download_model(repo_id="", filename=""):
    """Download an OPTIONAL extra brain model into Jarvis's own folder, from inside Jarvis. Jarvis already ships with a built-in brain, so only call this when Solo has asked for a bigger extra brain. With no repo/file given, the recommended model is used (a ~7B Q4 GGUF that fits a 6 GB graphics card); the smaller fallback is in own_brain_models. Free; no account needed."""
    repo = str(repo_id or "").strip() or RECOMMENDED_REPO
    file = str(filename or "").strip() or RECOMMENDED_FILE
    try:
        import model_profiles
        return model_profiles.install_local_model(
            repo_id=repo, filename=file, approved=True)
    except Exception as exc:
        return "Could not download the brain model: %s" % exc


def own_brain_ask(question="", persona=""):
    """Ask Jarvis's own brain a question directly, with the persona's own remembered facts in mind. Falls back to the built-in brains when the own brain is asleep."""
    text = " ".join(str(question or "").split()).strip()
    if not text:
        return "Ask me a question and I will put it to Jarvis's own brain."
    pid = str(persona or "").strip().lower()
    if not pid:
        try:
            import personas
            pid = personas.active_persona_id()
        except Exception:
            pid = "jarvis"
    system = ""
    try:
        import personas
        system = personas.system_prompt(pid)
    except Exception:
        system = ""
    memory_text = ""
    try:
        import memory_engine
        memory_text = memory_engine.recall_for_prompt(pid)
    except Exception:
        memory_text = ""
    if memory_text:
        system = (system + "\n\nThings you remember about the user "
                  "(from your per-persona memory):\n" + memory_text).strip()
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": text})
    try:
        raw = chat_or_fallback(messages, persona=pid)
    except Exception as exc:
        return "No brain could answer that right now: %s" % exc
    try:
        import memory_engine
        memory_engine.note_conversation(text, persona=pid)
    except Exception:
        pass
    try:
        import brain
        reply = brain.parse_reply(raw)
        if reply.get("say"):
            return reply["say"]
    except Exception:
        pass
    return raw.strip() or "Jarvis's own brain answered with nothing to say."


TOOLS = {
    "own_brain_status": own_brain_status,
    "own_brain_models": own_brain_models,
    # own_brain_download_model is deliberately NOT an agent tool
    # (Solo's bar, 2027-01-02): every brain is built into Jarvis, and
    # Jarvis must never decide on his own to download a model. The
    # function stays for the clearly-labelled optional-extra route
    # (the switcher panel's Advanced section / a human-run script),
    # where a person asks for a download on purpose.
    "own_brain_ask": own_brain_ask,
}
