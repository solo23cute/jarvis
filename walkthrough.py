"""Guided walkthroughs: "Jarvis, walk me through it."

Solo asks how to do something out loud. Jarvis breaks it into steps, speaks
ONE step at a time (slowly, like the read-my-screen voice), and draws the
cursor buddy's circle and numbered marker on that step's target. The next
step only starts when Solo does the step — a click or a clear screen change
is taken as "done" — or when Solo says "next". "Go back", "repeat" and
"stop" work at any time (the brain passes them to this tool).

Where the step came from: steps the brain already knows can be passed in
directly (one per line, "instruction :: target words"). Otherwise the local
vision model is asked for a plan while looking at the screen. If neither
works, the walkthrough falls back to a single step — the task itself — with
voice-only advance, and says so.

Honest limits, on purpose:
  - Finding a step's target uses the same OCR the buddy's Teach mode uses
    (pytesseract). Without OCR installed, or when the words are not on
    screen, there is no marker and Solo just says "next".
  - "Done" detection is best-effort: a mouse click, or the screen changing
    in a visible way. Clocks and blinking cursors are ignored by comparing
    only a small downscaled picture and needing a real change. When
    detection is not possible it quietly becomes voice-only.
  - Banking and payment screens are never walked through, the same rule as
    read-my-screen: if the task or the screen mentions a bank or a payment,
    the walkthrough stops and explains.
"""
import re
import threading
import time

import buddy_draw

MAX_STEPS = 12
DRAW_SECONDS = 8            # how long each step's marker stays up before a redraw
DETECT_SECONDS = 120        # click/screen detection window per step
STEP_TIMEOUT = 600          # after this long a step gives up and the walkthrough stops
CHANGE_FRACTION = 0.02      # fraction of the small screen picture that must change

BLOCKED_WORDS = ("bank", "paypal", "venmo", "cash app", "cashapp", "zelle",
                 "credit card", "debit card", "payment", "billing", "wire transfer")

PLAN_QUESTION = (
    "The user wants a step-by-step walkthrough for this task: {task}\n"
    "Look at the screen and reply with the steps, one per line, in exactly this form:\n"
    "STEP: <short spoken instruction> | TARGET: <the exact words on screen to click, or none>\n"
    "Give at most 6 steps. Keep each instruction short enough to say out loud."
)


def blocked_context(*texts):
    """Return the banking/payment word found in the texts, or "" when clean."""
    blob = " ".join(str(text or "") for text in texts).lower()
    for word in BLOCKED_WORDS:
        if word in blob:
            return word
    return ""


_STEP_PREFIX = re.compile(r"^\s*(?:step\s*\d*\s*[:.\-]?|\d+\s*[.)]|[-*])\s*", re.I)


def parse_steps(text):
    """Read walkthrough steps out of plain text.

    Accepted shapes, one step per line:
        STEP: Click the File menu | TARGET: File menu
        Click Save :: Save
        Click Save            (no target: voice-only advance)
    """
    steps = []
    for raw in str(text or "").splitlines():
        line = raw.strip()
        if not line or line.startswith("["):
            continue
        line = _STEP_PREFIX.sub("", line).strip()
        if line.lower().startswith("step:"):
            line = line[5:].strip()
        if not line:
            continue
        target = ""
        say = line
        target_match = re.search(r"\bTARGET\b\s*:\s*(.*)$", line, flags=re.I)
        if target_match:
            say = line[:target_match.start()].rstrip(" |:")
            target = target_match.group(1).strip()
        elif "::" in line:
            say, target = (part.strip() for part in line.split("::", 1))
        elif "|" in line:
            say, target = (part.strip() for part in line.split("|", 1))
        if target.lower() in ("none", "no", "-"):
            target = ""
        if say:
            steps.append({"say": say[:200], "target": target[:40]})
        if len(steps) >= MAX_STEPS:
            break
    return steps


class Walkthrough:
    """The step state machine. Pure logic: no screen, no voice, easy to test."""

    def __init__(self, task, steps):
        self.task = " ".join(str(task or "").split())
        self.steps = [dict(step) for step in (steps or [])]
        self.index = 0
        self.status = "active" if self.steps else "done"

    def current(self):
        if self.status != "active" or self.index >= len(self.steps):
            return None
        return self.steps[self.index]

    def spoken_step(self):
        step = self.current()
        if not step:
            return ""
        return "Step %d of %d. %s" % (self.index + 1, len(self.steps), step["say"])

    def progress_text(self):
        if not self.steps:
            return "No walkthrough steps."
        return "Walkthrough '%s': step %d of %d (%s). %s" % (
            self.task, min(self.index + 1, len(self.steps)), len(self.steps),
            self.status, (self.current() or {}).get("say", ""))

    def advance(self):
        """Move to the next step. Returns False when the walkthrough finished."""
        if self.status != "active":
            return False
        self.index += 1
        if self.index >= len(self.steps):
            self.status = "done"
            return False
        return True

    def back(self):
        if self.status == "active" and self.index > 0:
            self.index -= 1
        return self.current()

    def repeat(self):
        return self.current()

    def stop(self):
        self.status = "stopped"
        return self.status


def plan_steps(task):
    """Ask the local vision model for steps while it looks at the screen.

    Returns [] when the model is unavailable or its reply has no usable
    steps; the caller falls back to a single voice-only step.
    """
    try:
        import jarvis_vision
        img, _scale = jarvis_vision.capture_screen()
        reply = jarvis_vision.ask_screen(PLAN_QUESTION.format(task=task), img)
    except Exception:
        return []
    steps = parse_steps(reply)
    if steps:
        return steps
    try:
        spoken, point = jarvis_vision.parse_point(reply)
    except Exception:
        return []
    if point:
        return [{"say": spoken or task, "target": point.get("label", "")}]
    return []


def screen_text():
    """OCR the whole screen if pytesseract is installed; else ""."""
    try:
        import pytesseract
        from PIL import ImageGrab
        return pytesseract.image_to_string(ImageGrab.grab())
    except Exception:
        return ""


def find_on_screen(label):
    """OCR-locate words on screen. Returns (cx, cy, left, top, w, h) or None.

    The same approach as the buddy's Teach mode in gui.py: a screenshot is
    taken only when a step needs pointing at.
    """
    try:
        import pytesseract
        from PIL import ImageGrab
        img = ImageGrab.grab()
        data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
        wanted = str(label or "").lower().strip()
        if not wanted:
            return None
        for i, word in enumerate(data.get("text", [])):
            if wanted in str(word).lower():
                return (data["left"][i] + data["width"][i] // 2,
                        data["top"][i] + data["height"][i] // 2,
                        data["left"][i], data["top"][i],
                        data["width"][i], data["height"][i])
    except Exception:
        return None
    return None


def screen_fingerprint():
    """A tiny grayscale picture of the screen as bytes, or None without PIL."""
    try:
        from PIL import ImageGrab
        return ImageGrab.grab().convert("L").resize((64, 36)).tobytes()
    except Exception:
        return None


def fingerprint_change(before, after):
    """Fraction of bytes that differ between two fingerprints (0.0 to 1.0)."""
    if before is None or after is None or len(before) != len(after) or not before:
        return 0.0
    diff = sum(1 for a, b in zip(before, after) if abs(a - b) > 24)
    return diff / len(before)


def _speak(text):
    try:
        import voice
        voice.speak(text)
    except Exception:
        print("Jarvis: " + text)


_LOCK = threading.RLock()
_SESSION = {"walkthrough": None, "command": "", "active": False, "clicked": None}


def _set_command(command):
    with _LOCK:
        _SESSION["command"] = command


def _take_command():
    with _LOCK:
        command = _SESSION["command"]
        _SESSION["command"] = ""
        return command


def _start_click_listener(session):
    """Set session['clicked'] on any mouse click, if pynput is available."""
    try:
        from pynput import mouse
    except Exception:
        return None

    def on_click(_x, _y, _button, pressed):
        if pressed:
            session["clicked"].set()

    try:
        listener = mouse.Listener(on_click=on_click)
        listener.daemon = True
        listener.start()
        return listener
    except Exception:
        return None


def _wait_for_advance(session):
    """Wait for Solo to finish a step. Returns next/back/repeat/stop."""
    deadline = time.time() + STEP_TIMEOUT
    detect_until = time.time() + DETECT_SECONDS
    grace_end = time.time() + 1.5
    base = screen_fingerprint()
    last_draw = time.time()
    while time.time() < deadline:
        if not session["active"]:
            return "stop"
        command = _take_command()
        if command:
            return command
        if session["clicked"].is_set():
            session["clicked"].clear()
            return "next"
        now = time.time()
        if now < detect_until and now > grace_end and base is not None:
            current = screen_fingerprint()
            if current is not None and fingerprint_change(base, current) > CHANGE_FRACTION:
                return "next"
        commands = session.get("draw")
        if commands and now - last_draw > DRAW_SECONDS - 1:
            try:
                buddy_draw.show_drawing(commands, seconds=DRAW_SECONDS)
            except Exception:
                pass
            last_draw = now
        time.sleep(0.4)
    return "stop"


def _run(session):
    wt = session["walkthrough"]
    say = session["say"]
    listener = _start_click_listener(session)
    try:
        while wt.status == "active":
            step = wt.current()
            if step is None:
                break
            blocked = blocked_context(screen_text())
            if blocked:
                say("I have to stop the walkthrough here, Solo. This looks like a "
                    "banking or payment screen (%s), and I never walk through those." % blocked)
                wt.stop()
                break
            say(wt.spoken_step())
            session["draw"] = None
            if step.get("target"):
                box = find_on_screen(step["target"])
                if box:
                    radius = max(box[4], box[5]) // 2 + 18
                    commands = [buddy_draw.step_marker(box[0], box[1], wt.index + 1, step["target"]),
                                buddy_draw.circle_at(box[0], box[1], radius=radius)]
                    session["draw"] = commands
                    try:
                        buddy_draw.show_drawing(commands, seconds=DRAW_SECONDS)
                    except Exception:
                        pass
                else:
                    say("I could not find \"%s\" on the screen, so just say next "
                        "when you are ready." % step["target"])
            command = _wait_for_advance(session)
            if command == "stop":
                wt.stop()
                say("Walkthrough stopped.")
                break
            if command == "back":
                wt.back()
                continue
            if command == "repeat":
                continue
            if not wt.advance():
                say("That's the last step. Walkthrough finished, Solo. Well done.")
                break
    finally:
        if listener is not None:
            try:
                listener.stop()
            except Exception:
                pass
        session["active"] = False
        session["draw"] = None


def start_walkthrough(task, steps_text="", say=None):
    """Start a walkthrough in a background thread. Returns a status line."""
    task = " ".join(str(task or "").split())[:200]
    if not task:
        return "Tell me what to walk you through, like 'walk me through changing my OBS bitrate'."
    blocked = blocked_context(task)
    if blocked:
        return ("I can't walk through that, Solo. It mentions %s, and banking and "
                "payment things are never walked through." % blocked)
    with _LOCK:
        if _SESSION["active"]:
            return "A walkthrough is already running. Say 'stop the walkthrough' first."
    steps = parse_steps(steps_text) if steps_text else plan_steps(task)
    planned = bool(steps)
    if not steps:
        steps = [{"say": task, "target": ""}]
    session = {"walkthrough": Walkthrough(task, steps), "say": say or _speak,
               "active": True, "clicked": threading.Event(), "draw": None}
    with _LOCK:
        _SESSION["walkthrough"] = session["walkthrough"]
        _SESSION["command"] = ""
        _SESSION["active"] = True
        _SESSION["clicked"] = session["clicked"]
    threading.Thread(target=_run, args=(session,), daemon=True).start()
    if planned:
        return ("Starting your walkthrough for '%s': %d steps. I will say one step "
                "at a time and point at it. Say next, back, repeat or stop whenever "
                "you like." % (task, len(steps)))
    return ("Starting your walkthrough for '%s'. I could not plan the steps from "
            "the screen, so this is one voice-guided step: say next when you are "
            "done, or stop to end it." % task)


def execute_walkthrough(args):
    action = str(args.get("action") or "start").strip().lower()
    if action in ("start", "begin"):
        return start_walkthrough(args.get("task", ""), args.get("steps", ""))
    if action in ("next", "back", "repeat", "stop"):
        with _LOCK:
            active = _SESSION["active"]
        if not active:
            return "No walkthrough is running right now."
        _set_command(action)
        return {"next": "Okay, next step.", "back": "Okay, back one step.",
                "repeat": "Okay, I will say that step again.",
                "stop": "Stopping the walkthrough."}[action]
    if action in ("status", "where"):
        wt = _SESSION.get("walkthrough")
        if not wt:
            return "No walkthrough has run yet."
        return wt.progress_text()
    return "Unknown walkthrough action. Use start, next, back, repeat, stop or status."


def walkthrough(action="start", task="", steps=""):
    """Guided walkthrough. action: start (task, optional steps one per line 'instruction :: target words'), next, back, repeat, stop, status."""
    return execute_walkthrough({"action": action, "task": task, "steps": steps})


TOOLS = {
    "walkthrough": walkthrough,
}
