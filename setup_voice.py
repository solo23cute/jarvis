"""Download Jarvis's free American female Piper voice to your computer. Run once:

    python setup_voice.py            # downloads en_US-lessac-high (default)
    python setup_voice.py amy        # downloads en_US-amy-medium instead
"""
import sys
import urllib.request

from config import PIPER_VOICE, VOICE_DIR

ALIASES = {
    "lessac": "en_US-lessac-high",
    "amy": "en_US-amy-medium",
    "kristin": "en_US-kristin-medium",  # cheerful, bright: a good base for the anime style
}
BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US"


def download(name):
    name = ALIASES.get(name, name)
    # Voice names look like en_US-<speaker>-<quality>, e.g. en_US-lessac-high
    _, speaker, quality = name.split("-", 2)
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    for suffix in (".onnx", ".onnx.json"):
        url = f"{BASE}/{speaker}/{quality}/{name}{suffix}"
        target = VOICE_DIR / f"{name}{suffix}"
        if target.exists():
            print(f"Already have {target.name}")
            continue
        print(f"Downloading {url}")
        urllib.request.urlretrieve(url, target)
    print(f"Done. Voice saved in {VOICE_DIR}. Set JARVIS_VOICE={name} if you want a different one.")


if __name__ == "__main__":
    download(sys.argv[1] if len(sys.argv) > 1 else PIPER_VOICE)
