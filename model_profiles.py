"""Manage model files that Jarvis loads directly through its embedded inference runtime.

No separate model server is required. Model weights live in Jarvis's data folder.
"""
import json
import re
import shutil
from pathlib import Path

from config import ASSISTANT_DIR, DATA_ROOT, LLAMA_MODEL_PATH, LLM_BACKEND

MODEL_DIR = DATA_ROOT / "jarvis_models"
DEFAULT_MODEL_FILENAME = "jarvis-creative-4b-q4_k_m.gguf"


def list_local_models():
    """List the brain Jarvis ships with, plus any optional extra GGUF files."""
    lines = ["Jarvis local brain files:"]
    try:
        import config
        bundled = Path(config.BUNDLED_MODEL_PATH)
    except Exception:
        bundled = None
    bundled_listed = bundled is not None and bundled.is_file()
    if bundled_listed:
        lines.append(f"- Built-in brain: {bundled.name} (inside Jarvis — always there)")
    try:
        files = sorted(MODEL_DIR.glob("*.gguf")) if MODEL_DIR.is_dir() else []
    except OSError:
        files = []
    if not files:
        if bundled_listed:
            lines.append("No optional extra models installed — the built-in brain above is the one Jarvis thinks with.")
        else:
            lines.append("No brain model is installed in this copy of Jarvis.")
    for path in files:
        try:
            size = path.stat().st_size / (1024 ** 3)
            lines.append(f"- {path.name} ({size:.2f} GiB)")
        except OSError:
            lines.append(f"- {path.name}")
    lines.append(f"Active backend: {LLM_BACKEND}")
    lines.append(f"Selected model: {LLAMA_MODEL_PATH} ({'ready' if LLAMA_MODEL_PATH.is_file() else 'not installed'})")
    return "\n".join(lines)


def select_local_model(model_path=""):
    """Switch Jarvis directly to an installed GGUF model file."""
    chosen = Path(str(model_path or LLAMA_MODEL_PATH).strip()).expanduser()
    if not chosen.is_file() or chosen.suffix.lower() != ".gguf":
        return "Choose an existing GGUF model file in Jarvis's local model folder."
    from brain import set_model_profile
    set_model_profile("llamacpp", llama_model_path=chosen)
    _save_selection({"backend": "llamacpp", "model_path": str(chosen.resolve())})
    return f"Jarvis switched its built-in brain to {chosen.name}. No separate model server is used."


def install_local_model(repo_id="", filename="", approved=False):
    """Download a GGUF into Jarvis's data folder after explicit user approval.

    The source is supplied at runtime. The installed copy is renamed to a neutral
    local filename, so model branding is not embedded in project source files.
    """
    repo_id = str(repo_id or "").strip()
    filename = str(filename or "").strip()
    if not approved:
        return "Ask the user to approve the model download before continuing."
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo_id):
        return "Choose a valid Hugging Face repository ID."
    if not filename or Path(filename).name != filename or not filename.lower().endswith(".gguf"):
        return "Choose a single GGUF filename from that model repository."
    try:
        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        from huggingface_hub import hf_hub_download
        # Public model repositories are fetched anonymously. Never read or require a token.
        downloaded = Path(hf_hub_download(repo_id=repo_id, filename=filename, token=False))
        if not downloaded.is_file() or downloaded.stat().st_size < 100_000_000:
            return "The downloaded model file is missing or unexpectedly small; it was not activated."
        target = MODEL_DIR / DEFAULT_MODEL_FILENAME
        if downloaded.resolve() != target.resolve():
            shutil.copy2(downloaded, target)
        if not target.is_file() or target.stat().st_size != downloaded.stat().st_size:
            return "The local model copy could not be verified; it was not activated."
        return ("Creative Brain model installed and verified at " + str(target) +
                ". Jarvis and Lilbear model selections were not changed. Switch with switch_brain('creative').")
    except Exception as exc:
        return f"Could not install the local brain: {exc}"


def _save_selection(selection):
    """Persist only the selected model path; never store model weights or credentials."""
    try:
        ASSISTANT_DIR.mkdir(parents=True, exist_ok=True)
        (ASSISTANT_DIR / "model_profile.json").write_text(
            json.dumps(selection, indent=2), encoding="utf-8"
        )
    except OSError:
        pass


TOOLS = {
    "list_local_models": list_local_models,
    "select_local_model": select_local_model,
    "install_local_model": install_local_model,
}
