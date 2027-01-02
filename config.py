"""Central settings. Every value can be overridden with an environment variable."""
import os
import shutil
import sys
from pathlib import Path

# A quantized local chat model is a few GB and needs additional room for download.
MODEL_NEEDS_BYTES = 4 * 1024 ** 3


def _writable(path):
    """True when Jarvis can make the folder and write a small test file in it."""
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".jarvis_write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def _free_bytes(path):
    try:
        return shutil.disk_usage(str(path)).free
    except OSError:
        return 0


def _windows_drives():
    drives = []
    if os.name == "nt":
        for letter in "DEFGHIJKLMNOPQRSTUVWXYZ":
            root = Path(f"{letter}:\\")
            try:
                if root.exists():
                    drives.append(root)
            except OSError:
                pass
    return drives


def _data_root():
    """Folder for Jarvis data, so the exe runs from any folder or drive.

    Order: JARVIS_DATA_DIR if set; a folder that already holds Jarvis data; then the
    first writable place with room for the chat model (next to Jarvis.exe, the user's
    app data, the home folder, then other drives); then the roomiest writable place.
    """
    env = os.environ.get("JARVIS_DATA_DIR", "").strip()
    if env:
        chosen = Path(env).expanduser()
        if _writable(chosen):
            return chosen
    if not getattr(sys, "frozen", False):
        return Path.home()
    exe_dir = Path(sys.executable).resolve().parent
    candidates = [exe_dir / "Jarvis_Data"]
    local = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    if local:
        candidates.append(Path(local) / "Jarvis")
    try:
        candidates.append(Path.home() / "Jarvis_Data")
    except RuntimeError:
        pass
    candidates.extend(drive / "Jarvis_Data" for drive in _windows_drives())
    # Keep using a folder that already has Jarvis data.
    for folder in candidates:
        if (folder / ".jarvis_token").exists() or (folder / "jarvis_assistant").exists():
            if _writable(folder):
                return folder
    writable = []
    for folder in candidates:
        if _writable(folder):
            if _free_bytes(folder) >= MODEL_NEEDS_BYTES:
                return folder
            writable.append(folder)
    if writable:
        return max(writable, key=_free_bytes)
    try:
        home = Path.home() / "Jarvis_Data"
    except RuntimeError:
        home = Path(os.environ.get("SystemDrive", "C:\\")) / "Jarvis_Data"
    return home


DATA_ROOT = _data_root()
# Optional folder next to the exe. Set JARVIS_DATA_DIR to pick another folder or drive.
DATA_DIR = DATA_ROOT

# Where all your projects live (each project is a folder with a project.json).
WORKSPACE = Path(os.environ.get("JARVIS_WORKSPACE", DATA_ROOT / "jarvis_projects")).expanduser().resolve()

# Jarvis runs its model directly through its embedded llama.cpp runtime.
# A legacy Ollama backend remains optional only when explicitly selected.
OLLAMA_URL = os.environ.get("JARVIS_OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("JARVIS_MODEL", "qwen2.5-coder:7b")
LLM_BACKEND = os.environ.get("JARVIS_LLM", "llamacpp")
LLAMA_MODEL_PATH = Path(os.environ.get("JARVIS_GGUF", DATA_ROOT / "jarvis_models" / "jarvis-creative-4b-q4_k_m.gguf")).expanduser()
LLAMA_CTX = int(os.environ.get("JARVIS_CTX", "4096"))

# Wake word. Jarvis listens for this word before it starts a conversation.
WAKE_WORD = os.environ.get("JARVIS_WAKE", "jarvis").lower()

# Seconds Jarvis stays in conversation after you last spoke, so you can talk back and forth
# without repeating the wake word.
CONVERSATION_WINDOW = int(os.environ.get("JARVIS_CONVO_WINDOW", "45"))

# Jarvis's voice: a free, offline Piper neural voice. Default is an American female voice
# (en_US-lessac-high, the high-quality US female model). Run `python setup_voice.py` once to download it.
# Alternative warm US female voice: en_US-amy-medium
VOICE_DIR = Path(os.environ.get("JARVIS_VOICE_DIR", DATA_ROOT / "jarvis_voices")).expanduser()
PIPER_VOICE = os.environ.get("JARVIS_VOICE", "en_US-lessac-high")
PIPER_MODEL = os.environ.get("JARVIS_PIPER_MODEL", str(VOICE_DIR / f"{PIPER_VOICE}.onnx"))
# Voice style: "normal" or "anime" (a brighter, higher-pitched version of the same free voice).
VOICE_STYLE = os.environ.get("JARVIS_VOICE_STYLE", "normal")
ANIME_PITCH = float(os.environ.get("JARVIS_ANIME_PITCH", "1.2"))  # 1.2 = 20% higher, a little faster

# Optional: path to an unzipped Vosk model folder for offline speech recognition.
# Download from https://alphacephei.com/vosk/models (e.g. vosk-model-small-en-us-0.15)
VOSK_MODEL = os.environ.get("JARVIS_VOSK_MODEL", "")

# Safety: commands Jarvis runs inside projects must be approved by you first.
REQUIRE_COMMAND_APPROVAL = True

# Screen helper (jarvis_vision.py): a free local vision model that can see your screen.
# Pull one with: ollama pull qwen2.5vl:7b   (any Ollama vision model works)
VISION_MODEL = os.environ.get("JARVIS_VISION_MODEL", "qwen2.5vl:7b")
# Global hotkey for asking about the screen (pynput format).
SCREEN_HOTKEY = os.environ.get("JARVIS_SCREEN_HOTKEY", "<ctrl>+<shift>+<space>")

# Desktop agent: when true, background tasks (from the phone) show their steps but never touch the mouse or keyboard.
DESKTOP_DRY_RUN = os.environ.get("JARVIS_DESKTOP_DRY_RUN", "0") == "1"

# Folder that holds Jarvis's own files (knowledge guides, phone web app).
BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))  # PyInstaller bundles files here

# The brain Jarvis ships with: a GGUF model bundled inside the app at
# packaging time (see EMBEDDED-BRAIN-WORKFLOW-DIFF.md). It is the shelf's
# vetted "steady-bear" (Qwen2.5-1.5B-Instruct Q4_K_M, Apache-2.0, ~1.0 GB).
# When it is present and Solo has not picked another model, it IS Jarvis's
# model: a fresh install thinks with its own brain — nothing to download.
BUNDLED_MODEL_FILENAME = "qwen2.5-1.5b-instruct-q4_k_m.gguf"
BUNDLED_MODEL_PATH = BASE_DIR / "bundled_model" / BUNDLED_MODEL_FILENAME
if not os.environ.get("JARVIS_GGUF", "").strip() \
        and not LLAMA_MODEL_PATH.is_file() and BUNDLED_MODEL_PATH.is_file():
    LLAMA_MODEL_PATH = BUNDLED_MODEL_PATH

# Phone / browser access (python server.py). The token is created on first run and
# must be sent with every chat request, so strangers on your Wi-Fi cannot use Jarvis.
WEB_PORT = int(os.environ.get("JARVIS_PORT", "8765"))
TOKEN_FILE = Path(os.environ.get("JARVIS_TOKEN_FILE", DATA_ROOT / ".jarvis_token")).expanduser()

# GitHub one-tap connect (github_connect.py): the OAuth App client id is PUBLIC
# (it is not a secret), so it ships inside Jarvis and Solo never pastes anything.
# Empty until the free GitHub OAuth App is registered once -- see
# docs/GITHUB-CONNECT.md. JARVIS_GH_CLIENT_ID can override it.
GITHUB_CLIENT_ID = os.environ.get("JARVIS_GH_CLIENT_ID", "")

# Personal assistant data: memory, reminders, to-do and shopping lists, calendar, meals, drafts.
ASSISTANT_DIR = Path(os.environ.get("JARVIS_ASSISTANT_DIR", DATA_ROOT / "jarvis_assistant")).expanduser()
# Your city for weather, time and briefings, for example "London, UK". Empty = detect from the internet connection.
LOCATION = os.environ.get("JARVIS_LOCATION", "")
# Optional smart-home control through Home Assistant (https://www.home-assistant.io).
# Set JARVIS_HA_URL (for example http://homeassistant.local:8123) and JARVIS_HA_TOKEN to turn it on.
HA_URL = os.environ.get("JARVIS_HA_URL", "").rstrip("/")
HA_TOKEN = os.environ.get("JARVIS_HA_TOKEN", "")
# Extra tools (plugins): each .py file in this folder defines TOOLS = {"tool_name": function}.
PLUGIN_DIR = Path(os.environ.get("JARVIS_PLUGINS", DATA_ROOT / "jarvis_plugins")).expanduser()
# Where screenshots taken by the PC-control tools are saved.
SCREENSHOT_DIR = Path(os.environ.get("JARVIS_SCREENSHOTS", DATA_ROOT / "jarvis_screenshots")).expanduser()
# Where zipped project builds go.
BUILDS_DIR = Path(os.environ.get("JARVIS_BUILDS", DATA_ROOT / "jarvis_builds")).expanduser()
# How often (seconds) the PC checks for due reminders.
REMINDER_CHECK_SECONDS = int(os.environ.get("JARVIS_REMINDER_CHECK", "15"))
# Jarvis is 100% free: no paid APIs, no API keys, no accounts. (The share of data: nothing is sent to a paid service.)
