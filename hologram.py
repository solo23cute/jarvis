"""Open the Jarvis hologram screen in your web browser (Edge or Chrome).

Run:  py hologram.py
That is the only step. The hologram page is web/hologram.html:
glowing blue rings, big words, a Listen button.
"""
import webbrowser
from pathlib import Path


def hologram_path():
    return Path(__file__).resolve().parent / "web" / "hologram.html"


def main():
    page = hologram_path()
    print("Opening the Jarvis hologram in your browser...")
    print(page)
    webbrowser.open(page.as_uri())


if __name__ == "__main__":
    main()
