"""Jarvis for Windows (and any PC): one program that runs the phone web app and the voice assistant.

Run it directly with `python launcher.py`, or build Jarvis.exe with build_windows.bat.
The phone web app listens on your Wi-Fi, so Windows may ask to allow it through the firewall.

By default Jarvis.exe opens the FULL Jarvis app in its own application
window (app_window.py, pywebview) — never in a web browser. The Tk
control panel (gui.py) is only a fallback for when the app window
cannot open, and the terminal assistant is the last resort. The same
program also starts its house speech server as its own invisible
child (speech_server.py) and stops it on exit, and the screen helper:
    Jarvis.exe --vision           hold Ctrl+Shift+Space and ask about your screen
    Jarvis.exe --vision --text    type questions about your screen
(or type 'vision' inside Jarvis)
Terminal mode without the window: Jarvis.exe --console (or python launcher.py --text)
"""
import atexit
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


def _app_url(timeout=15.0):
    """The full app's local URL, waiting briefly for its token file."""
    import time
    from config import TOKEN_FILE, WEB_PORT
    deadline = time.monotonic() + timeout
    tok = ""
    while True:
        try:
            if TOKEN_FILE.exists():
                tok = TOKEN_FILE.read_text(encoding="utf-8").strip()
        except OSError:
            tok = ""
        if tok or time.monotonic() >= deadline:
            break
        time.sleep(0.2)
    return f"http://127.0.0.1:{WEB_PORT}/" + (f"?token={tok}" if tok else "")


def _note_startup_problem(text):
    """Record a startup problem where it can be found, not swallowed.

    The windowed exe has no terminal, so a printed error would go to
    devnull and vanish — the old silent-failure trap. Problems are
    appended to jarvis-startup.log in Jarvis's data folder, where
    Solo (or lilbear, helping her) can actually read them.
    """
    print(text)
    try:
        from config import DATA_ROOT
        log = Path(DATA_ROOT) / "jarvis-startup.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        import datetime
        with open(log, "a", encoding="utf-8") as f:
            f.write("%s  %s\n" % (datetime.datetime.now().isoformat(
                timespec="seconds"), text))
    except Exception:
        pass


def _start_speech_server():
    """Start the house speech server as Jarvis's own invisible child."""
    try:
        import speech_server
        result = speech_server.start_child()
        if result.startswith("failed"):
            _note_startup_problem(
                "The speech server did not start (%s). Jarvis can still "
                "talk with his own voice; the house voice is off until "
                "this is fixed." % result)
        else:
            atexit.register(_stop_speech_server)
    except Exception as exc:
        _note_startup_problem("The speech server could not be started "
                              "(%s)." % exc)


def _stop_speech_server():
    try:
        import speech_server
        speech_server.stop_child()
    except Exception:
        pass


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
    # Speech-server mode: Jarvis.exe --speech-server. This child process
    # is the house speech server the app starts for itself (invisible).
    if len(sys.argv) > 1 and sys.argv[1] == "--speech-server":
        import speech_server
        speech_server.serve()
        return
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
        _start_speech_server()
        sys.argv = ["main.py"] + (["--text"] if "--text" in args else [])
        jarvis_voice.main()
        _stop_speech_server()
        return
    # Default: the FULL Jarvis app in its own application window, on the
    # main thread, with the phone web app running in the background.
    # Jarvis never opens a web browser for his own interface. The Tk
    # control panel is the fallback when the app window cannot open,
    # and the terminal assistant is the last resort — each fallback is
    # recorded in jarvis-startup.log instead of failing silently.
    threading.Thread(target=start_web_app, daemon=True).start()
    _start_speech_server()
    url = _app_url()
    try:
        import app_window
        app_window.show_url(url)
        _stop_speech_server()
        return
    except Exception as exc:
        _note_startup_problem(
            "The Jarvis app window could not open (%s: %s). Falling "
            "back to the Jarvis control panel."
            % (type(exc).__name__, exc))
    try:
        import gui
        gui.run()
        _stop_speech_server()
        return
    except Exception as exc:
        _note_startup_problem(
            "The Jarvis control panel could not open either (%s: %s). "
            "Falling back to the terminal assistant."
            % (type(exc).__name__, exc))
    ensure_model()
    sys.argv = ["main.py"]
    jarvis_voice.main()
    _stop_speech_server()


if __name__ == "__main__":
    run()
