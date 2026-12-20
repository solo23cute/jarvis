"""Jarvis for Windows (and any PC): one program that runs the phone web app and the voice assistant.

Run it directly with `python launcher.py`, or build Jarvis.exe with build_windows.bat.
The phone web app listens on your Wi-Fi, so Windows may ask to allow it through the firewall.

The same program also starts the screen helper:
    Jarvis.exe --vision           hold Ctrl+Shift+Space and ask about your screen
    Jarvis.exe --vision --text    type questions about your screen
(or type 'vision' inside Jarvis)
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
    # Screen helper mode: Jarvis.exe --vision [--text|--once QUESTION|--pointer x y label seconds]
    if len(sys.argv) > 1 and sys.argv[1] in ("--vision", "--screen", "--pointer"):
        import jarvis_vision
        if sys.argv[1] == "--pointer":
            sys.argv = ["jarvis_vision.py"] + sys.argv[1:]
        else:
            sys.argv = ["jarvis_vision.py"] + sys.argv[2:]
        jarvis_vision.main()
        return
    ensure_model()
    threading.Thread(target=start_web_app, daemon=True).start()
    sys.argv = ["main.py"]
    jarvis_voice.main()


if __name__ == "__main__":
    run()
