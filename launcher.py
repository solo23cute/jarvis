"""Jarvis for Windows (and any PC): one program that runs the phone web app and the voice assistant.

Run it directly with `python launcher.py`, or build Jarvis.exe with build_windows.bat.
The phone web app listens on your Wi-Fi, so Windows may ask to allow it through the firewall.
"""
import sys
import threading

import get_model
import main as jarvis_voice
import server


def start_web_app():
    sys.argv = ["server.py", "--lan"]
    server.main()


def ensure_model():
    """First run: offer to download the chat model (about 4.7 GB, once)."""
    from config import LLAMA_MODEL_PATH, LLM_BACKEND
    if LLM_BACKEND == "ollama" or LLAMA_MODEL_PATH.exists():
        return
    answer = input("Jarvis needs its chat model (about 4.7 GB, downloaded once). Download now? (yes/no): ")
    if answer.strip().lower() in ("y", "yes"):
        get_model.main()


def run():
    ensure_model()
    threading.Thread(target=start_web_app, daemon=True).start()
    sys.argv = ["main.py"]
    jarvis_voice.main()


if __name__ == "__main__":
    run()
