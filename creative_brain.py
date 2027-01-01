"""Creative Brain: an independent, embedded local model brain for Jarvis.

It owns its inference instance and model path. It does not mutate Jarvis's
existing backend/profile, does not use Ollama, and never requires credentials.
The GGUF weights are downloaded once into Jarvis's data directory.
"""
import json
import threading
from datetime import datetime
from pathlib import Path

from config import DATA_ROOT
from brain import BrainOffline

MODEL_PATH = DATA_ROOT / "jarvis_models" / "jarvis-creative-4b-q4_k_m.gguf"
_LOCK = threading.RLock()
_MODEL = None


def system_prompt():
    parts = [
        "You are Creative Brain, an independent assistant brain inside Jarvis. "
        "You are a capable, practical reasoning and creative-development partner. "
        "Use the available Jarvis tools for real work; do not claim an action succeeded unless a tool confirms it. "
        "Preserve the user's existing projects and features. Keep spoken replies concise unless detail is requested. "
        "Return exactly one JSON object: either {\"say\":\"...\"} or "
        "{\"say\":\"...\",\"tool\":\"tool_name\",\"args\":{}}.",
        "\nAvailable tools:\n",
    ]
    try:
        from tools import tool_help
        parts.append(tool_help())
    except Exception:
        pass
    parts.append("\nCurrent local time: " + datetime.now().strftime("%A %d %B %Y, %H:%M") + ".")
    try:
        from assistant import memory_summary
        summary = memory_summary()
        if summary:
            parts.append("\nShared Jarvis memory:\n" + summary)
    except Exception:
        pass
    try:
        import learning_memory
        summary = learning_memory.memory_summary(persona="creative")
        if summary:
            parts.append("\nCreative Brain learning memory:\n" + summary)
    except Exception:
        pass
    return "".join(parts)


def _load():
    global _MODEL
    if _MODEL is not None:
        return _MODEL
    if not MODEL_PATH.is_file():
        raise BrainOffline("Creative Brain model is not installed. Install its public GGUF model from Jarvis settings/tools first.")
    try:
        from llama_cpp import Llama
    except ImportError as exc:
        raise BrainOffline("Jarvis's embedded llama.cpp runtime is not installed in this build.") from exc
    try:
        _MODEL = Llama(model_path=str(MODEL_PATH), n_ctx=4096, verbose=False)
    except Exception as exc:
        raise BrainOffline("Creative Brain could not load its local model: " + str(exc)) from exc
    return _MODEL


def chat(messages):
    """Run Creative Brain's own local GGUF model; never falls back to another brain."""
    with _LOCK:
        model = _load()
        result = model.create_chat_completion(
            messages=messages, temperature=0.35, max_tokens=1200,
            response_format={"type": "json_object"})
    return result["choices"][0]["message"]["content"]


def status():
    return {"installed": MODEL_PATH.is_file(), "model_path": str(MODEL_PATH),
            "runtime": "embedded llama.cpp", "credentials_required": False,
            "external_server_required": False}


def status_line():
    info = status()
    if info["installed"]:
        return "Creative Brain model is installed locally and ready to load; inference runs inside Jarvis."
    return "Creative Brain is added, but its local model file has not been downloaded yet."


def unload():
    """Release Creative Brain's model memory without affecting the other brains."""
    global _MODEL
    with _LOCK:
        _MODEL = None
    return "Creative Brain's model memory was released. Its installed model file is unchanged."


def install_status():
    return status_line() + " Model file: " + str(MODEL_PATH)


TOOLS = {"creative_brain_status": install_status, "unload_creative_brain": unload}
