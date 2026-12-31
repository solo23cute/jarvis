"""Jarvis for Windows (and any PC): one program that runs the phone web app and the voice assistant.

Run it directly with `python launcher.py`, or build Jarvis.exe with build_windows.bat.
The phone web app listens on your Wi-Fi, so Windows may ask to allow it through the firewall.

By default Jarvis.exe opens its own desktop window with the voice orb, chat, voice and a phone link.
The same program also starts the screen helper:
    Jarvis.exe --vision           hold Ctrl+Shift+Space and ask about your screen
    Jarvis.exe --vision --text    type questions about your screen
(or type 'vision' inside Jarvis)
Terminal mode without the window: Jarvis.exe --console (or python launcher.py --text)
"""
import os
import shutil
import sys
import threading
from pathlib import Path

import get_model
import main as jarvis_voice
import server


def start_web_app():
    sys.argv = ["server.py", "--lan"]
    server.main()


def ensure_model():
    """First run: offer to download the chat model (about 4.7 GB, once).

    Jarvis still runs without the model (it uses the free online brain or built-in answers), so a
    full or small disk never stops it from starting.
    """
    from config import DATA_ROOT, LLAMA_MODEL_PATH, LLM_BACKEND, MODEL_NEEDS_BYTES
    if LLAMA_MODEL_PATH.exists():
        return
    try:
        free = shutil.disk_usage(str(DATA_ROOT)).free
    except OSError:
        free = 0
    if free < MODEL_NEEDS_BYTES:
        print("Jarvis starts now without the big chat model.")
        print(f"There is not enough free space at {DATA_ROOT} (needs about 6 GB).")
        print("Jarvis can still start with its lightweight online or offline fallback. Install the full local brain later.")
        print("Set JARVIS_DATA_DIR to a folder on a drive with space to get the model later.")
        return
    try:
        answer = input("Jarvis can install its built-in local brain (about 2.5 GB). Download now? (yes/no): ")
    except (EOFError, OSError):
        return
    if answer.strip().lower() in ("y", "yes"):
        try:
            get_model.main()
        except Exception as exc:
            print(f"Could not download the model now ({exc}). Jarvis still works without it.")


def run():
    try:  # crisp DPI before any window (fuzzy-fix); gui.run repeats it safely
        import gui as _gui
        _gui.enable_crisp_dpi()
    except Exception:
        pass
    # Run from the exe folder, so working files always resolve next to the program.
    if getattr(sys, "frozen", False):
        try:
            os.chdir(Path(sys.executable).resolve().parent)
        except OSError:
            pass
    # In a windowed exe there is no terminal; send text output to nowhere instead of crashing.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    # Full-app window mode: Jarvis.exe --full-app-window <url>. This child process owns the main thread.
    if len(sys.argv) > 2 and sys.argv[1] == "--full-app-window":
        import app_window
        app_window.show_url(sys.argv[2])
        return
    # Screen helper mode: Jarvis.exe --vision [--text|--once QUESTION|--pointer x y label seconds]
    if len(sys.argv) > 1 and sys.argv[1] in ("--vision", "--screen", "--pointer"):
        import jarvis_vision
        if sys.argv[1] == "--pointer":
            sys.argv = ["jarvis_vision.py"] + sys.argv[1:]
        else:
            sys.argv = ["jarvis_vision.py"] + sys.argv[2:]
        jarvis_vision.main()
        return
    args = sys.argv[1:]
    console_mode = ("--text" in args or "--console" in args or os.environ.get("JARVIS_CONSOLE") == "1")
    if console_mode:
        ensure_model()
        threading.Thread(target=start_web_app, daemon=True).start()
        sys.argv = ["main.py"] + (["--text"] if "--text" in args else [])
        jarvis_voice.main()
        return
    # Default: Jarvis runs in its own window, with the phone web app running in the background.
    threading.Thread(target=start_web_app, daemon=True).start()
    try:
        import gui
        gui.run()
    except Exception:
        # No Tk HUD (for example a server without a display). Try the full Jarvis
        # application window on the main thread; fall back to the terminal assistant.
        try:
            import time
            from config import TOKEN_FILE, WEB_PORT
            tok = TOKEN_FILE.read_text(encoding="utf-8").strip() if TOKEN_FILE.exists() else ""
            time.sleep(1.5)
            url = f"http://127.0.0.1:{WEB_PORT}/" + (f"?token={tok}" if tok else "")
            import app_window
            app_window.show_url(url)
            return
        except Exception:
            pass
        ensure_model()
        sys.argv = ["main.py"]
        jarvis_voice.main()


if __name__ == "__main__":
    run()
