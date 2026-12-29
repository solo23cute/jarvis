"""Open the Jarvis hologram screen in the Jarvis application window.

Run:  py hologram.py
That is the only step. The hologram page is web/hologram.html:
glowing blue rings, big words, a Listen button.
"""
from pathlib import Path

import app_window


def hologram_path():
    return Path(__file__).resolve().parent / "web" / "hologram.html"


def main():
    page = hologram_path()
    print("Opening the Jarvis hologram in the Jarvis window...")
    print(page)
    app_window.show_url(page.as_uri(), title="Jarvis")


if __name__ == "__main__":
    main()
