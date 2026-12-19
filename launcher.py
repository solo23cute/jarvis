"""Jarvis for Windows (and any PC): one program that runs the phone web app and the voice assistant.

Run it directly with `python launcher.py`, or build Jarvis.exe with build_windows.bat.
The phone web app listens on your Wi-Fi, so Windows may ask to allow it through the firewall.
"""
import sys
import threading

import main as jarvis_voice
import server


def start_web_app():
    sys.argv = ["server.py", "--lan"]
    server.main()


def run():
    threading.Thread(target=start_web_app, daemon=True).start()
    sys.argv = ["main.py"]
    jarvis_voice.main()


if __name__ == "__main__":
    run()
