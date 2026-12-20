"""Screen helper for Jarvis: it looks at your screen, answers out loud, and points at what you mean.

It runs entirely on your computer with free tools:
  - Vision and answers: a free local model through Ollama (default qwen2.5vl:7b)
  - Voice: free speech recognition and voices (Vosk, Piper or pyttsx3), from voice.py
  - Hotkey: pynput (free)
  - Pointer: a transparent tkinter window (free)

Run:
    python jarvis_vision.py                 hold the hotkey (Ctrl+Shift+Space) and ask out loud
    python jarvis_vision.py --text          press Enter, then type your question
    python jarvis_vision.py --once "where is the save button?"   answer once and exit
    Jarvis.exe --vision                     the same, from the built Windows program
    (or type 'vision' inside Jarvis to start it in a new window)

Mac: allow Screen Recording and Accessibility for your terminal in System Settings > Privacy & Security.
This version handles one screen (the main display).
"""
import argparse
import base64
import io
import json
import platform
import re
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

from config import OLLAMA_URL, SCREEN_HOTKEY, VISION_MODEL

POINT_PROMPT = """You are Jarvis, a friendly, screen-aware assistant. You can see the user's screen in the image.
Answer in one to three short spoken sentences, casual and direct. Do not describe the whole screen unless asked.

If pointing at something on screen would help, end your reply with a tag in exactly this form:
[POINT:x,y:label]
x and y are integer pixel coordinates in the image. label is a short 1-3 word description of the element,
like "search bar" or "save button". If pointing wouldn't help, end with [POINT:none].

Examples:
- user asks how to open the colour inspector: "Open the colour inspector, it's up in the top right of the toolbar. [POINT:1100,42:colour inspector]"
- user asks what HTML is: "HTML is the skeleton of every web page. [POINT:none]"
"""

# Pointing tag: [POINT:x,y:label] or [POINT:none], at the end of the reply.
POINT_RE = re.compile(r"\[POINT:(?:none|(\d+)\s*,\s*(\d+)(?::([^\]:\s][^\]:]*?))?)\]\s*$")


def parse_point(reply):
    """Split a reply into (spoken text, point). point is None when the model said [POINT:none] or gave no tag."""
    text = reply.strip()
    match = POINT_RE.search(text)
    if not match:
        return text, None
    spoken = text[:match.start()].strip()
    if match.group(1) is None:
        return spoken, None
    return spoken, {"x": int(match.group(1)), "y": int(match.group(2)),
                    "label": (match.group(3) or "").strip()}


def capture_screen(max_width=1280):
    """Grab the main screen. Returns (image, scale) where scale maps image pixels back to real screen pixels."""
    from PIL import ImageGrab
    img = ImageGrab.grab().convert("RGB")
    scale = min(1.0, max_width / img.width)
    if scale < 1.0:
        img = img.resize((int(img.width * scale), int(img.height * scale)))
    return img, scale


def build_vision_payload(question, img):
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    image_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return {
        "model": VISION_MODEL,
        "stream": False,
        "messages": [
            {"role": "system", "content": POINT_PROMPT},
            {"role": "user", "content": question, "images": [image_b64]},
        ],
        "options": {"temperature": 0.2},
    }


def ask_screen(question, img):
    """Send the screenshot and question to the local vision model. Returns the raw reply text."""
    payload = json.dumps(build_vision_payload(question, img)).encode("utf-8")
    req = urllib.request.Request(f"{OLLAMA_URL}/api/chat", data=payload,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, ConnectionError) as exc:
        raise RuntimeError("The local vision model is not running. Start Ollama and pull "
                           f"{VISION_MODEL} (ollama pull {VISION_MODEL}).") from exc
    return data.get("message", {}).get("content", "")


def show_pointer(x, y, label, seconds=4):
    """Open a short-lived transparent window with a marker. Runs as its own process so tkinter gets a main thread."""
    if getattr(sys, "frozen", False):
        # Inside Jarvis.exe: start a second copy of the program in pointer mode.
        cmd = [sys.executable, "--vision", "--pointer", str(x), str(y), label, str(seconds)]
    else:
        cmd = [sys.executable, str(Path(__file__).resolve()), "--pointer", str(x), str(y), label, str(seconds)]
    subprocess.Popen(cmd)


def start_screen_helper(text_mode=False):
    """Start the screen helper in its own window/process. Works from source and from Jarvis.exe."""
    args = ["--vision"] + (["--text"] if text_mode else [])
    if getattr(sys, "frozen", False):
        cmd = [sys.executable] + args
    else:
        cmd = [sys.executable, str(Path(__file__).resolve())] + args[1:]
    subprocess.Popen(cmd)


def draw_pointer(x, y, label, seconds):
    """Runs in the pointer process: draw the marker in real screen pixels, then close."""
    import tkinter as tk
    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    width, height = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry(f"{width}x{height}+0+0")
    background = "black"
    system = platform.system()
    try:
        if system == "Windows":
            root.attributes("-transparentcolor", background)
        elif system == "Darwin":
            root.attributes("-transparent", True)
            background = "systemTransparent"
    except tk.TclError:
        pass  # no transparency support: a plain dark window still works
    root.configure(bg=background)
    canvas = tk.Canvas(root, width=width, height=height, bg=background, highlightthickness=0)
    canvas.pack()
    radius = 22
    canvas.create_oval(x - radius, y - radius, x + radius, y + radius, outline="#3b82f6", width=4)
    canvas.create_oval(x - 6, y - 6, x + 6, y + 6, fill="#3b82f6", outline="")
    if label:
        canvas.create_text(x + radius + 10, y, text=label, anchor="w", fill="#ffffff",
                           font=("Helvetica", 18, "bold"))
    root.after(int(float(seconds) * 1000), root.destroy)
    root.mainloop()


def answer_about_screen(question):
    """Look at the screen, answer out loud, and point if it helps."""
    import voice
    img, scale = capture_screen()
    reply = ask_screen(question, img)
    spoken, point = parse_point(reply)
    voice.speak(spoken or "Here you go.")
    if point:
        show_pointer(round(point["x"] / scale), round(point["y"] / scale), point["label"])
    return spoken, point


def run_hotkey_mode():
    import voice
    try:
        from pynput import keyboard
    except ImportError:
        print("pynput is not installed. Run: pip install pynput. Falling back to --text.")
        return run_text_mode()
    busy = threading.Lock()

    def on_hotkey():
        if not busy.acquire(blocking=False):
            return  # already answering
        try:
            voice.speak("Yes?")
            question = voice.listen(timeout=8, phrase_limit=15)
            if question:
                answer_about_screen(question)
        except Exception as exc:
            print(f"Screen helper error: {exc}")
        finally:
            busy.release()

    print(f"Screen helper is listening. Hold {SCREEN_HOTKEY} and ask. Ctrl+C to quit.")
    with keyboard.GlobalHotKeys({SCREEN_HOTKEY: on_hotkey}) as listener:
        listener.join()


def run_text_mode():
    print("Screen helper (typing mode). Press Enter to look at your screen, or type 'exit'.")
    while True:
        try:
            question = input("Question: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if question.lower() in ("exit", "quit"):
            break
        if question:
            try:
                answer_about_screen(question)
            except Exception as exc:
                print(f"Screen helper error: {exc}")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--pointer":  # internal: the overlay process
        _, _, x, y, label, seconds = sys.argv[:6]
        draw_pointer(int(x), int(y), label, seconds)
        return
    parser = argparse.ArgumentParser(description="Jarvis screen helper: answers questions about your screen")
    parser.add_argument("--text", action="store_true", help="type questions instead of speaking")
    parser.add_argument("--once", metavar="QUESTION", help="answer one question and exit")
    args = parser.parse_args()
    if args.once:
        spoken, point = answer_about_screen(args.once)
        print("Point:", point)
    elif args.text:
        run_text_mode()
    else:
        run_hotkey_mode()


if __name__ == "__main__":
    main()
