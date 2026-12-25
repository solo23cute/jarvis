"""Bigger drawings for the cursor buddy: sketches, step markers and picture cards.

The buddy in gui.py could already circle one spot and point an arrow at it.
This module is the drawing kit behind the HeyClicky-style extras: it builds
small drawing commands (circle, arrow, freehand sketch stroke, numbered step
marker, picture card) and shows them all at once in one transparent overlay
window, in the buddy's red-and-black style (#ff2a2a on dark).

Commands are plain dicts, so they are easy to build, test and reuse:

    {"kind": "circle", "x": 100, "y": 200, "radius": 26, "label": "Save"}
    {"kind": "arrow", "x1": 40, "y1": 40, "x2": 100, "y2": 200}
    {"kind": "sketch", "points": [[10, 10], [30, 25], [60, 20]], "color": "#ff2a2a"}
    {"kind": "marker", "x": 100, "y": 200, "number": 2, "label": "Then click OK"}
    {"kind": "card", "x": 100, "y": 200, "title": "Step 2", "lines": ["Click OK"], "icon": "🐻"}

Showing a drawing runs the overlay as its own process (the same trick
jarvis_vision.py uses for its pointer), so tkinter gets a main thread and the
caller never blocks. Coordinates are real screen pixels, the same kind the
vision model and the OCR finder work in.
"""
import json
import subprocess
import sys
from pathlib import Path

RED = "#ff2a2a"        # buddy red, as used by gui.py's annotate overlay
DARK = "#120202"       # buddy near-black red
CARD_BG = "#1a0505"    # picture card background
WHITE = "#ffffff"
GOLD = "#ffb02e"

_KINDS = ("circle", "arrow", "sketch", "marker", "card")


def _point(value, name):
    try:
        return int(round(float(value)))
    except (TypeError, ValueError):
        raise ValueError("Drawing %s must be a number." % name)


def circle_at(x, y, label="", radius=26):
    """A red circle around one spot, with an optional short label."""
    radius = max(8, min(120, _point(radius, "radius")))
    return {"kind": "circle", "x": _point(x, "x"), "y": _point(y, "y"),
            "radius": radius, "label": " ".join(str(label or "").split())[:40]}


def arrow_between(x1, y1, x2, y2):
    """A red arrow from one spot to another."""
    return {"kind": "arrow", "x1": _point(x1, "x1"), "y1": _point(y1, "y1"),
            "x2": _point(x2, "x2"), "y2": _point(y2, "y2")}


def sketch_stroke(points, color=RED):
    """A freehand stroke through a list of [x, y] points (at least two)."""
    cleaned = []
    for pair in points or []:
        try:
            px, py = pair
        except (TypeError, ValueError):
            raise ValueError("Sketch points must be [x, y] pairs.")
        cleaned.append([_point(px, "x"), _point(py, "y")])
    if len(cleaned) < 2:
        raise ValueError("A sketch stroke needs at least two points.")
    return {"kind": "sketch", "points": cleaned[:200], "color": str(color or RED)}


def parse_points(text):
    """Read "x,y; x,y; ..." text into [[x, y], ...] for the buddy_draw tool."""
    points = []
    for chunk in str(text or "").replace("\n", ";").split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        parts = chunk.split(",")
        if len(parts) != 2:
            raise ValueError("Sketch points look like '100,200; 150,240'.")
        points.append([_point(parts[0], "x"), _point(parts[1], "y")])
    return points


def step_marker(x, y, number=1, label=""):
    """A numbered disc marking one step of a walkthrough."""
    try:
        number = int(number)
    except (TypeError, ValueError):
        raise ValueError("A step marker number must be a whole number.")
    number = max(1, min(99, number))
    return {"kind": "marker", "x": _point(x, "x"), "y": _point(y, "y"),
            "number": number, "label": " ".join(str(label or "").split())[:60]}


def picture_card(x, y, title="", lines=(), icon="🐻"):
    """A small card pinned near a spot: a title, a few short lines, one icon."""
    cleaned = [" ".join(str(line).split())[:60] for line in (lines or []) if str(line).strip()]
    return {"kind": "card", "x": _point(x, "x"), "y": _point(y, "y"),
            "title": " ".join(str(title or "").split())[:40],
            "lines": cleaned[:4], "icon": str(icon or "🐻")[:4]}


def normalize_commands(commands):
    """Check a list of drawing commands and return a cleaned copy."""
    cleaned = []
    for command in commands or []:
        if not isinstance(command, dict):
            raise ValueError("Each drawing command must be a dict.")
        kind = str(command.get("kind") or "").strip().lower()
        if kind not in _KINDS:
            raise ValueError("Unknown drawing kind %r. Use circle, arrow, sketch, marker or card." % kind)
        if kind == "circle":
            cleaned.append(circle_at(command.get("x", 0), command.get("y", 0),
                                     command.get("label", ""), command.get("radius", 26)))
        elif kind == "arrow":
            cleaned.append(arrow_between(command.get("x1", 0), command.get("y1", 0),
                                         command.get("x2", 0), command.get("y2", 0)))
        elif kind == "sketch":
            cleaned.append(sketch_stroke(command.get("points") or [], command.get("color", RED)))
        elif kind == "marker":
            cleaned.append(step_marker(command.get("x", 0), command.get("y", 0),
                                       command.get("number", 1), command.get("label", "")))
        else:
            cleaned.append(picture_card(command.get("x", 0), command.get("y", 0),
                                        command.get("title", ""), command.get("lines") or (),
                                        command.get("icon", "🐻")))
    return cleaned


def show_drawing(commands, seconds=6):
    """Show drawing commands in the overlay process. Returns a short status line.

    Inside the frozen Jarvis.exe there is no spare entry point for this
    overlay, so a lone circle or marker falls back to jarvis_vision's pointer
    and anything bigger reports that it needs the source version for now.
    """
    cleaned = normalize_commands(commands)
    if not cleaned:
        return "Nothing to draw."
    try:
        seconds = max(1, min(60, float(seconds)))
    except (TypeError, ValueError):
        seconds = 6
    if getattr(sys, "frozen", False):
        for command in cleaned:
            if command["kind"] in ("circle", "marker"):
                import jarvis_vision
                jarvis_vision.show_pointer(command["x"], command["y"],
                                           command.get("label", ""), seconds=seconds)
                return "Pointed at %s on screen." % (command.get("label") or "the spot")
        return ("Drawings like that need Jarvis running from source for now; "
                "the built Jarvis.exe can only point with a plain circle.")
    payload = json.dumps(cleaned)
    cmd = [sys.executable, str(Path(__file__).resolve()), "--draw", payload, str(seconds)]
    subprocess.Popen(cmd)
    return "Drew %d mark%s on screen." % (len(cleaned), "" if len(cleaned) == 1 else "s")


def draw_overlay(commands, seconds):
    """Runs in the overlay process: draw every command, then close."""
    import platform
    import tkinter as tk
    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    width, height = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry(f"{width}x{height}+0+0")
    background = "magenta"
    system = platform.system()
    try:
        if system == "Windows":
            root.attributes("-transparentcolor", background)
        elif system == "Darwin":
            root.attributes("-transparent", True)
            background = "systemTransparent"
    except tk.TclError:
        background = DARK  # no transparency support: a plain dark window still works
    root.configure(bg=background)
    canvas = tk.Canvas(root, width=width, height=height, bg=background, highlightthickness=0)
    canvas.pack()
    for command in commands:
        kind = command["kind"]
        if kind == "circle":
            x, y, r = command["x"], command["y"], command["radius"]
            canvas.create_oval(x - r, y - r, x + r, y + r, outline=RED, width=5)
            canvas.create_oval(x - 5, y - 5, x + 5, y + 5, fill=RED, outline="")
            if command.get("label"):
                canvas.create_text(x + r + 10, y, text=command["label"], anchor="w",
                                   fill=WHITE, font=("Helvetica", 16, "bold"))
        elif kind == "arrow":
            canvas.create_line(command["x1"], command["y1"], command["x2"], command["y2"],
                               fill=RED, width=6, arrow="last")
        elif kind == "sketch":
            flat = [value for pair in command["points"] for value in pair]
            canvas.create_line(*flat, fill=command.get("color") or RED, width=5,
                               smooth=True, capstyle="round", joinstyle="round")
        elif kind == "marker":
            x, y = command["x"], command["y"]
            canvas.create_oval(x - 18, y - 18, x + 18, y + 18, fill=DARK, outline=RED, width=4)
            canvas.create_text(x, y, text=str(command["number"]), fill=WHITE,
                               font=("Helvetica", 16, "bold"))
            if command.get("label"):
                canvas.create_text(x + 26, y, text=command["label"], anchor="w",
                                   fill=WHITE, font=("Helvetica", 14, "bold"))
        elif kind == "card":
            x, y = command["x"], command["y"]
            lines = command.get("lines") or []
            card_w = 300
            card_h = 54 + 22 * len(lines)
            x0 = max(4, min(x, width - card_w - 4))
            y0 = max(4, min(y, height - card_h - 4))
            canvas.create_rectangle(x0, y0, x0 + card_w, y0 + card_h,
                                    fill=CARD_BG, outline=RED, width=3)
            canvas.create_text(x0 + 14, y0 + 24, text=command.get("icon") or "🐻",
                               anchor="w", fill=RED, font=("Segoe UI Emoji", 16))
            canvas.create_text(x0 + 52, y0 + 24, text=command.get("title") or "Jarvis",
                               anchor="w", fill=WHITE, font=("Helvetica", 14, "bold"))
            for i, line in enumerate(lines):
                canvas.create_text(x0 + 52, y0 + 52 + 22 * i, text=line, anchor="w",
                                   fill=WHITE, font=("Helvetica", 12))
    root.after(int(float(seconds) * 1000), root.destroy)
    root.mainloop()


def execute_draw(args):
    action = str(args.get("action") or "circle").strip().lower()
    seconds = args.get("seconds", 6)
    try:
        if action == "circle":
            return show_drawing([circle_at(args.get("x", 0), args.get("y", 0),
                                           args.get("label", ""), args.get("radius", 26))], seconds)
        if action == "arrow":
            return show_drawing([arrow_between(args.get("x", 0), args.get("y", 0),
                                               args.get("x2", 0), args.get("y2", 0))], seconds)
        if action == "sketch":
            return show_drawing([sketch_stroke(parse_points(args.get("points", "")),
                                               args.get("color", RED))], seconds)
        if action == "marker":
            return show_drawing([step_marker(args.get("x", 0), args.get("y", 0),
                                             args.get("number", 1), args.get("label", ""))], seconds)
        if action == "card":
            raw_lines = args.get("lines", "")
            lines = raw_lines if isinstance(raw_lines, (list, tuple)) else [
                part for part in str(raw_lines).split("|") if part.strip()]
            return show_drawing([picture_card(args.get("x", 0), args.get("y", 0),
                                              args.get("title", ""), lines,
                                              args.get("icon", "🐻"))], seconds)
    except ValueError as exc:
        return str(exc)
    return "Unknown buddy_draw action. Use circle, arrow, sketch, marker or card."


def buddy_draw(action="circle", x=0, y=0, x2=0, y2=0, label="", points="", number=1,
               title="", lines="", icon="🐻", seconds=6):
    """Draw on screen with the cursor buddy. action: circle (x,y,label), arrow (x,y to x2,y2), sketch (points "x,y; x,y"), marker (x,y,number,label), card (x,y,title,lines split by |)."""
    return execute_draw({"action": action, "x": x, "y": y, "x2": x2, "y2": y2,
                         "label": label, "points": points, "number": number,
                         "title": title, "lines": lines, "icon": icon, "seconds": seconds})


TOOLS = {
    "buddy_draw": buddy_draw,
}


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[1] == "--draw":  # internal: the overlay process
        draw_overlay(normalize_commands(json.loads(sys.argv[2])), float(sys.argv[3]))
