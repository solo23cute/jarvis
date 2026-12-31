"""Inspect and switch between already-installed local Jarvis models.

No model is downloaded or executed by this module. Ollama is queried only on
localhost; GGUF selection requires an existing file chosen by the user.
"""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from config import ASSISTANT_DIR, LLAMA_MODEL_PATH, LLM_BACKEND, OLLAMA_MODEL, OLLAMA_URL


def _ollama_tags():
    request = urllib.request.Request(f"{OLLAMA_URL}/api/tags")
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, urllib.error.URLError, ValueError) as exc:
        return None, str(exc)
    return payload.get("models", []), None


def list_local_models():
    """List installed Ollama models and the configured GGUF model, without downloading."""
    models, error = _ollama_tags()
    lines = ["Local model inventory (read-only; no model downloads are started):"]
    if models is None:
        lines.append(f"Ollama is not reachable at {OLLAMA_URL}: {error}")
    elif not models:
        lines.append("Ollama is reachable but has no installed models.")
    else:
        lines.append("Installed Ollama models:")
        for item in models:
            name = item.get("name") or item.get("model") or "unnamed"
            size = item.get("size")
            size_text = f", {size / (1024 ** 3):.1f} GiB" if isinstance(size, (int, float)) else ""
            lines.append(f"- {name}{size_text}")
    lines.append(f"Configured GGUF: {LLAMA_MODEL_PATH} ({'present' if LLAMA_MODEL_PATH.is_file() else 'not found'})")
    lines.append(f"Active backend setting: {LLM_BACKEND}; Ollama model setting: {OLLAMA_MODEL}")
    lines.append("This Jarvis runtime does not expose the user's installed model inventory until this tool runs on their PC.")
    return "\n".join(lines)


def select_local_model(backend="ollama", model="", model_path=""):
    """Switch the current Jarvis process to an installed Ollama model or existing GGUF file."""
    backend = str(backend).strip().lower()
    if backend == "ollama":
        chosen = str(model).strip()
        if not chosen:
            return "Choose an exact installed Ollama model name. Use list_local_models first."
        models, error = _ollama_tags()
        if models is None:
            return f"Cannot switch: Ollama is not reachable at {OLLAMA_URL}: {error}"
        installed = {item.get("name") or item.get("model") for item in models}
        if chosen not in installed:
            return f"Cannot switch: '{chosen}' is not installed locally. No download was attempted."
        from brain import set_model_profile
        set_model_profile("ollama", ollama_model=chosen)
        _save_selection({"backend": "ollama", "model": chosen})
        return f"Jarvis switched this running session to installed Ollama model '{chosen}'. No model was downloaded."
    if backend in ("llamacpp", "gguf"):
        chosen_path = Path(str(model_path).strip()).expanduser()
        if not str(model_path).strip() or not chosen_path.is_file() or chosen_path.suffix.lower() != ".gguf":
            return "Choose an existing .gguf model file. Jarvis will not download or run an unverified file."
        from brain import set_model_profile
        set_model_profile("llamacpp", llama_model_path=chosen_path)
        _save_selection({"backend": "llamacpp", "model_path": str(chosen_path.resolve())})
        return f"Jarvis switched this running session to the existing GGUF file: {chosen_path.resolve()}"
    return "Supported backends are 'ollama' and 'llamacpp'. Use list_local_models to inspect what is installed."


def install_ollama_model(source="", alias="jarvis-creative:4b", approved=False):
    """Install a model in local Ollama, assign a neutral alias, and switch Jarvis to it.

    Requires explicit approval because model weights can be several GB. The source
    is a model identifier, never a URL or shell command.
    """
    import re
    source = str(source or "").strip()
    alias = str(alias or "").strip()
    if not approved:
        return "Ask the user to approve this model download, then call again with approved=True."
    if not source or len(source) > 180 or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/:@+-]*", source):
        return "Choose a valid model identifier."
    if not alias or len(alias) > 90 or not re.fullmatch(r"[a-z0-9][a-z0-9._:-]*", alias):
        return "Choose a lowercase local alias."
    def post(path, payload, timeout):
        request = urllib.request.Request(
            f"{OLLAMA_URL}{path}", data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read().decode("utf-8", "replace")
        except (OSError, urllib.error.URLError, TimeoutError) as exc:
            raise RuntimeError(str(exc)) from exc
        data = json.loads(raw) if raw.strip() else {}
        if data.get("error"):
            raise RuntimeError(str(data["error"]))
        return data
    try:
        pulled = post("/api/pull", {"model": source, "stream": False}, 1800)
        if pulled.get("status") not in (None, "success"):
            return "The model download did not finish: " + str(pulled.get("status"))
        post("/api/copy", {"source": source, "destination": alias}, 120)
        models, error = _ollama_tags()
        if error or models is None:
            return "The model was copied, but Jarvis could not verify it: " + str(error)
        installed = {item.get("name") or item.get("model") for item in models}
        if alias not in installed:
            return "The local alias was not found after copying."
        return select_local_model(backend="ollama", model=alias)
    except Exception as exc:
        return "Could not install the local model: " + str(exc)


def _save_selection(selection):
    """Persist only the selected model identifier; never store credentials or model data."""
    try:
        ASSISTANT_DIR.mkdir(parents=True, exist_ok=True)
        target = ASSISTANT_DIR / "model_profile.json"
        target.write_text(json.dumps(selection, indent=2), encoding="utf-8")
    except OSError:
        # Runtime switch remains valid for this process even if persistence is unavailable.
        pass


TOOLS = {
    "list_local_models": list_local_models,
    "select_local_model": select_local_model,
    "install_ollama_model": install_ollama_model,
}
