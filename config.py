"""Central settings. Every value can be overridden with an environment variable."""
import os
import sys
from pathlib import Path

# Where all your projects live (each project is a folder with a project.json).
WORKSPACE = Path(os.environ.get("JARVIS_WORKSPACE", Path.home() / "jarvis_projects")).expanduser().resolve()

# Local LLM via Ollama (free, runs on your computer). Install: https://ollama.com
# then run:  ollama pull qwen2.5-coder:7b
OLLAMA_URL = os.environ.get("JARVIS_OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("JARVIS_MODEL", "qwen2.5-coder:7b")
# Chat brain: "auto" tries Ollama, then falls back to the built-in model file (no Ollama needed).
# Set "llamacpp" to skip Ollama entirely, or "ollama" to use Ollama only.
LLM_BACKEND = os.environ.get("JARVIS_LLM", "auto")
LLAMA_MODEL_PATH = Path(os.environ.get("JARVIS_GGUF", Path.home() / "jarvis_models" / "Qwen2.5-Coder-7B-Instruct-Q4_K_M.gguf")).expanduser()
LLAMA_CTX = int(os.environ.get("JARVIS_CTX", "4096"))

# Wake word. Jarvis listens for this word before it starts a conversation.
WAKE_WORD = os.environ.get("JARVIS_WAKE", "jarvis").lower()

# Seconds Jarvis stays in conversation after you last spoke, so you can talk back and forth
# without repeating the wake word.
CONVERSATION_WINDOW = int(os.environ.get("JARVIS_CONVO_WINDOW", "45"))

# Jarvis's voice: a free, offline Piper neural voice. Default is an American female voice
# (en_US-lessac-high, the high-quality US female model). Run `python setup_voice.py` once to download it.
# Alternative warm US female voice: en_US-amy-medium
VOICE_DIR = Path(os.environ.get("JARVIS_VOICE_DIR", Path.home() / "jarvis_voices")).expanduser()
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

# Phone / browser access (python server.py). The token is created on first run and
# must be sent with every chat request, so strangers on your Wi-Fi cannot use Jarvis.
WEB_PORT = int(os.environ.get("JARVIS_PORT", "8765"))
TOKEN_FILE = Path(os.environ.get("JARVIS_TOKEN_FILE", Path.home() / ".jarvis_token")).expanduser()

# Personal assistant data: memory, reminders, to-do and shopping lists, calendar, meals, drafts.
ASSISTANT_DIR = Path(os.environ.get("JARVIS_ASSISTANT_DIR", Path.home() / "jarvis_assistant")).expanduser()
# Your city for weather, time and briefings, for example "London, UK". Empty = detect from the internet connection.
LOCATION = os.environ.get("JARVIS_LOCATION", "")
# Optional smart-home control through Home Assistant (https://www.home-assistant.io).
# Set JARVIS_HA_URL (for example http://homeassistant.local:8123) and JARVIS_HA_TOKEN to turn it on.
HA_URL = os.environ.get("JARVIS_HA_URL", "").rstrip("/")
HA_TOKEN = os.environ.get("JARVIS_HA_TOKEN", "")
# Extra tools (plugins): each .py file in this folder defines TOOLS = {"tool_name": function}.
PLUGIN_DIR = Path(os.environ.get("JARVIS_PLUGINS", Path.home() / "jarvis_plugins")).expanduser()
# Where screenshots taken by the PC-control tools are saved.
SCREENSHOT_DIR = Path(os.environ.get("JARVIS_SCREENSHOTS", Path.home() / "jarvis_screenshots")).expanduser()
# How often (seconds) the PC checks for due reminders.
REMINDER_CHECK_SECONDS = int(os.environ.get("JARVIS_REMINDER_CHECK", "15"))
# Optional: let Jarvis call a real phone number from its own number (Twilio). Not free forever:
# a trial gives some credit and a trial number. Free in-app calls (phone_call) need no account.
TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM_NUMBER = os.environ.get("TWILIO_FROM_NUMBER", "")
PHONE_NUMBER = os.environ.get("JARVIS_PHONE_NUMBER", "")
