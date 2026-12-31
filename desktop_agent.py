"""Jarvis desktop agent: talk to Jarvis and have it work on your computer, step by step.

How it works, in a loop:
  1. Look at the screen (a screenshot the local vision model can read).
  2. Decide the next single action: click, double-click, right-click, type, press keys, scroll, wait,
     ask you something, or finish.
  3. Ask you first before anything risky (sending, deleting, submitting, paying, closing unsaved work).
  4. Do the action with pyautogui (free, cross-platform), then look again.

Safety built in:
  - Move the mouse yourself and Jarvis pauses. Say "continue" or "stop" to go on.
  - Press Esc at any time to stop.
  - Slam the mouse into a screen corner (pyautogui failsafe) to stop immediately.
  - Use --dry-run first: Jarvis prints what it would do and never touches the mouse or keyboard.
  - Action modes (merged from Clicker): drive, guide (explain only), dry_run (plan only),
    background (background thread). Set one with the agent_mode tool, --mode, or JARVIS_AGENT_MODE;
    the action speed (deliberate/balanced/fast) works the same way.

Run:
    python desktop_agent.py "open notes and write a shopping list"
    python desktop_agent.py --dry-run "click the search box"
    python desktop_agent.py --text             (type the task instead of speaking it)

Mac: allow Screen Recording and Accessibility for your terminal in System Settings > Privacy & Security.
Local models are slower than cloud ones, so each step can take several seconds.
"""
import argparse
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request

from config import OLLAMA_URL, VISION_MODEL

MAX_STEPS = int(os.environ.get("JARVIS_AGENT_STEPS", "25"))
STEP_DELAY = float(os.environ.get("JARVIS_AGENT_DELAY", "1.5"))

# ------------------------------------------------------- action modes (from Clicker)
# drive      - normal: Jarvis moves the real mouse and keyboard.
# guide      - explains each step and never clicks or types; you do it yourself.
# dry_run    - plans each step and reports it; never acts (same as --dry-run).
# background - runs on a background thread (start_background) so the phone and
#              console stay free; risky steps still need approval on this PC.
MODES = ("drive", "wingman", "guide", "dry_run", "background")
MODE_LABELS = {
    "drive": "Drive (real mouse and keyboard)",
    "wingman": "Wingman (voice-led screen co-pilot; risky actions require spoken approval)",
    "guide": "Guide (explain only, never clicks or types)",
    "dry_run": "Dry-run (plan only, no actions)",
    "background": "Background (runs on a background thread)",
}
SPEED_DELAYS = {"deliberate": 3.0, "balanced": STEP_DELAY, "fast": 0.5}
SPEED_LABELS = {"deliberate": "Deliberate (slower, easy to follow)", "balanced": "Balanced", "fast": "Fast"}


def normalize_mode(value):
    raw = str(value or "drive").strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {"dryrun": "dry_run", "dry": "dry_run", "plan": "dry_run", "bg": "background",
               "normal": "drive", "act": "drive", "explain": "guide", "no_act": "guide",
               "wing_man": "wingman", "co_pilot": "wingman"}
    raw = aliases.get(raw, raw)
    return raw if raw in MODES else "drive"


def _settings_path():
    from config import ASSISTANT_DIR
    return ASSISTANT_DIR / "agent_settings.json"


def _load_settings():
    try:
        data = json.loads(_settings_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_settings(data):
    try:
        path = _settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError:
        pass


def current_mode():
    """The saved action mode (env JARVIS_AGENT_MODE wins for one run)."""
    env = os.environ.get("JARVIS_AGENT_MODE", "").strip()
    if env:
        return normalize_mode(env)
    return normalize_mode(_load_settings().get("action_mode", "drive"))


def set_mode(mode):
    """Save the action mode. Returns the normalized mode."""
    mode = normalize_mode(mode)
    data = _load_settings()
    data["action_mode"] = mode
    _save_settings(data)
    return mode


def current_speed():
    env = os.environ.get("JARVIS_AGENT_SPEED", "").strip().lower()
    if env in SPEED_DELAYS:
        return env
    saved = str(_load_settings().get("action_speed", "balanced")).strip().lower()
    return saved if saved in SPEED_DELAYS else "balanced"


def set_speed(speed):
    """Save the action speed (deliberate, balanced or fast). Returns the speed name."""
    raw = str(speed or "").strip().lower()
    if raw not in SPEED_DELAYS:
        raise ValueError("Use deliberate, balanced or fast for the action speed.")
    data = _load_settings()
    data["action_speed"] = raw
    _save_settings(data)
    return raw


def step_delay():
    """Seconds to wait between actions at the current speed."""
    return SPEED_DELAYS[current_speed()]
TAKEOVER_TOLERANCE = 60  # pixels the mouse can drift before Jarvis thinks you took over
ACTIONS = {"click", "double_click", "right_click", "type", "key", "scroll", "wait", "done", "ask"}
COORD_ACTIONS = {"click", "double_click", "right_click"}
RISKY_WORDS = ("send", "delete", "remove", "submit", "pay", "buy", "purchase", "format", "erase", "close without saving")

AGENT_PROMPT = """You are Jarvis, controlling this computer for the user one action at a time.
The screenshot you see is {width}x{height} pixels. Coordinates x and y must match that image.

Task: {task}
Steps so far:
{history}

Reply with ONE JSON object and nothing else:
{{"say": "short spoken update", "action": "click|double_click|right_click|type|key|scroll|wait|done|ask",
  "x": 0, "y": 0, "text": "", "keys": "", "amount": 0, "risky": false}}

Rules:
- Use click to press buttons, links and menu items, with x and y at the centre of the target.
- Use type only after you have clicked a text field. Put the text in "text".
- Use key for shortcuts such as "ctrl+s" or "enter" in "keys". Use scroll with a positive or negative "amount".
- Set "risky": true before sending a message, submitting a form, paying, deleting, or closing unsaved work.
- Use wait if the screen is still loading. Use ask with "say" to ask the user a question.
- Use done when the task is finished. Say what you did in "say".
"""


class StopRequested(Exception):
    pass


stop_event = threading.Event()


def start_escape_listener():
    """Press Esc anywhere to stop. Needs pynput (free). Without it, use Ctrl+C."""
    try:
        from pynput import keyboard
    except ImportError:
        return None

    def on_press(key):
        if key == keyboard.Key.esc:
            stop_event.set()

    listener = keyboard.Listener(on_press=on_press)
    listener.daemon = True
    listener.start()
    return listener


def capture(max_width=1280):
    """Screenshot the main screen. Returns (image, scale) so model coordinates can be mapped back."""
    from PIL import ImageGrab
    img = ImageGrab.grab().convert("RGB")
    scale = min(1.0, max_width / img.width)
    if scale < 1.0:
        img = img.resize((int(img.width * scale), int(img.height * scale)))
    return img, scale


def ask_model(task, history, img):
    """Ask the local vision model for the next action. Returns the raw reply text."""
    import base64
    import io
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    prompt = AGENT_PROMPT.format(width=img.width, height=img.height, task=task,
                                 history="\n".join(history[-12:]) or "none yet")
    payload = {
        "model": VISION_MODEL,
        "stream": False,
        "format": "json",
        "messages": [{"role": "user", "content": prompt,
                      "images": [base64.b64encode(buf.getvalue()).decode("ascii")]}],
        "options": {"temperature": 0.1},
    }
    req = urllib.request.Request(f"{OLLAMA_URL}/api/chat", data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, ConnectionError) as exc:
        raise RuntimeError(f"The local vision model is not running. Run: ollama pull {VISION_MODEL}") from exc
    return data.get("message", {}).get("content", "")


def parse_action(raw):
    """Read the model's JSON reply and check it. Raises ValueError if the action is unusable."""
    match = re.search(r"\{.*\}", raw, re.S)
    if not match:
        raise ValueError("no JSON in the reply")
    action = json.loads(match.group(0))
    name = str(action.get("action", "")).lower()
    if name not in ACTIONS:
        raise ValueError(f"unknown action {name!r}")
    action["action"] = name
    action["say"] = str(action.get("say", ""))
    action["risky"] = bool(action.get("risky", False))
    if name in COORD_ACTIONS:
        action["x"], action["y"] = int(action["x"]), int(action["y"])
    if name == "type" and not action.get("text"):
        raise ValueError("type needs text")
    if name == "key" and not action.get("keys"):
        raise ValueError("key needs keys")
    if name == "scroll":
        action["amount"] = int(action.get("amount", 0))
    return action


def looks_risky(action):
    """True if the action should be confirmed first, by the model's flag or by the words it types or says."""
    if action["risky"]:
        return True
    words = (action.get("text", "") + " " + action.get("say", "")).lower()
    return action["action"] in ("type", "key") and any(word in words for word in RISKY_WORDS)


def describe(action):
    name = action["action"]
    if name in COORD_ACTIONS:
        return f"{name.replace('_', ' ')} at {action['x']}, {action['y']}"
    if name == "type":
        return f"type \"{action['text'][:60]}\""
    if name == "key":
        return f"press {action['keys']}"
    if name == "scroll":
        return f"scroll {action['amount']}"
    return name


def current_position():
    import pyautogui
    pos = pyautogui.position()
    return (pos.x, pos.y)


def execute(action, scale, dry_run=False):
    """Carry out one action. Coordinates are converted from the screenshot to real screen pixels."""
    name = action["action"]
    if dry_run:
        print(f"  [dry run] would {describe(action)}")
        return None
    import pyautogui
    if name in COORD_ACTIONS:
        x, y = round(action["x"] / scale), round(action["y"] / scale)
        pyautogui.moveTo(x, y, duration=0.25)
        if name == "click":
            pyautogui.click(x, y)
        elif name == "double_click":
            pyautogui.doubleClick(x, y)
        else:
            pyautogui.rightClick(x, y)
        return (x, y)
    if name == "type":
        pyautogui.write(action["text"], interval=0.02)
    elif name == "key":
        pyautogui.hotkey(*[k.strip() for k in action["keys"].split("+")])
    elif name == "scroll":
        pyautogui.scroll(action["amount"])
    elif name == "wait":
        time.sleep(2)
    return None


approver_input = None  # set while a background task runs: returns the reply text for questions/approvals


def hear_or_type(text_mode):
    if approver_input is not None:
        return approver_input()
    if text_mode:
        return input("You: ").strip().lower()
    import voice
    return voice.listen(timeout=10, phrase_limit=8).lower()


def confirm(question, say, text_mode):
    """Ask for explicit one-time approval; voice mode uses Jarvis's microphone."""
    from voice_approval import ask_voice_approval
    if text_mode:
        say(f"{question} Type 'yes, proceed' to approve this action, or 'no' to cancel.")
        answer = hear_or_type(True)
        from voice_approval import is_approval
        return is_approval(answer)
    import voice
    return ask_voice_approval(question, say, lambda **kwargs: voice.listen(**kwargs))


def run_task(task, say, text_mode=False, dry_run=False, mode=None):
    """Work through a task one action at a time. say(text) speaks or prints Jarvis's updates.

    mode is one of MODES (merged from Clicker); dry_run=True forces dry_run mode.
    In guide and dry_run modes nothing is ever clicked or typed.
    """
    effective = normalize_mode(mode) if mode else ("dry_run" if dry_run else current_mode())
    plan_only = effective in ("guide", "dry_run")
    if effective == "wingman":
        say("Wingman mode is on. I will inspect the screen, explain my next steps, and ask you aloud before risky actions. Press Escape or move your mouse to take control.")
    if effective == "guide":
        say("Guide mode is on. I'll explain each step and point, but I won't click or type — you do it.")
    history = []
    expected = None
    for step in range(1, MAX_STEPS + 1):
        if stop_event.is_set():
            raise StopRequested()
        if expected is not None and not plan_only:
            pos = current_position()
            if abs(pos[0] - expected[0]) > TAKEOVER_TOLERANCE or abs(pos[1] - expected[1]) > TAKEOVER_TOLERANCE:
                say("I see you moved the mouse, so I've paused. Say continue when you're ready, or stop.")
                reply = hear_or_type(text_mode)
                if "stop" in reply:
                    raise StopRequested()
                expected = None
                history.append("User took over the mouse, then said continue.")
        img, scale = capture()
        try:
            raw = ask_model(task, history, img)
            action = parse_action(raw)
        except RuntimeError as exc:
            say(str(exc))
            return
        except (ValueError, KeyError, TypeError) as exc:
            history.append(f"Step {step}: reply was not a valid action ({exc}). Try again.")
            continue
        if action["say"]:
            say(action["say"])
        if action["action"] == "done":
            say("Done.")
            return
        if action["action"] == "ask":
            history.append(f"Asked the user: {action['say']}. Their answer: {hear_or_type(text_mode)}")
            continue
        if action["action"] == "wait":
            execute(action, scale, plan_only)
            history.append(f"Step {step}: waited for the screen to load.")
            continue
        if plan_only:
            if effective == "guide":
                say(f"Step {step}: {describe(action)} — that's yours to do.")
            else:
                print(f"  [dry run] would {describe(action)}")
            history.append(f"Step {step}: ({effective}) planned {describe(action)}.")
            continue
        if looks_risky(action):
            question = f"I'm about to {describe(action)}. Should I go ahead?"
            if not confirm(question, say, text_mode):
                history.append(f"Step {step}: user declined {describe(action)}. Do something else or finish.")
                say("Okay, I won't do that.")
                continue
        expected = execute(action, scale, dry_run)
        history.append(f"Step {step}: {describe(action)}.")
        time.sleep(step_delay())
    say("I've reached my step limit, so I'm stopping here. Tell me how to continue.")


# ---------------------------------------------------------------- background tasks (phone and service)

_task_lock = threading.Lock()
task_log = []  # recent updates, shown in the phone app


def _log(text):
    task_log.append(text)
    del task_log[:-200]


def _console_or_decline():
    """Approvals for background tasks happen on this PC's console. With nobody there, risky steps are declined."""
    if sys.stdin is not None and sys.stdin.isatty():
        return input("Approve on this PC? (yes/no): ").strip().lower()
    return ""


def is_running():
    return _task_lock.locked()


def stop_background():
    stop_event.set()


def start_background(task, dry_run=False):
    """Run a task on a background thread. Returns False if a task is already running."""
    global approver_input
    if not _task_lock.acquire(blocking=False):
        return False
    stop_event.clear()
    approver_input = _console_or_decline

    def worker():
        global approver_input
        try:
            _log(f"Task started: {task}")
            run_task(task, _log, text_mode=True, dry_run=dry_run)
        except StopRequested:
            _log("Stopped.")
        except Exception as exc:  # report to the phone instead of crashing the server
            _log(f"Error: {exc}")
        finally:
            approver_input = None
            _log("Task finished.")
            _task_lock.release()

    threading.Thread(target=worker, daemon=True).start()
    return True


def agent_mode(action="status", mode="", speed=""):
    """Desktop agent action mode and speed. action: status, set_mode (mode: drive/guide/dry_run/background), set_speed (speed: deliberate/balanced/fast)."""
    if action in ("set_mode", "mode"):
        chosen = set_mode(mode)
        return f"Action mode set to {chosen}: {MODE_LABELS[chosen]}. It applies to the desktop agent's next task."
    if action in ("set_speed", "speed"):
        try:
            chosen = set_speed(speed)
        except ValueError as exc:
            return str(exc)
        return f"Action speed set to {chosen}: {SPEED_LABELS[chosen]}."
    return (f"Action mode: {current_mode()} ({MODE_LABELS[current_mode()]}). "
            f"Action speed: {current_speed()} ({SPEED_LABELS[current_speed()]}). "
            "Modes: " + "; ".join(f"{name} = {label}" for name, label in MODE_LABELS.items()))


TOOLS = {
    "agent_mode": agent_mode,
}


def main():
    parser = argparse.ArgumentParser(description="Jarvis desktop agent")
    parser.add_argument("task", nargs="?", help="what you want done on the computer")
    parser.add_argument("--text", action="store_true", help="type replies instead of speaking")
    parser.add_argument("--dry-run", action="store_true", help="show actions without moving the mouse or typing")
    parser.add_argument("--mode", choices=MODES, help="action mode for this run (default: your saved mode)")
    parser.add_argument("--speed", choices=tuple(SPEED_DELAYS), help="action speed for this run")
    args = parser.parse_args()
    if args.speed:
        os.environ["JARVIS_AGENT_SPEED"] = args.speed

    if args.text or args.dry_run:
        say = print
        text_mode = True
    else:
        import voice
        say = voice.speak
        text_mode = False
    task = args.task or (input("What should I do? ").strip() if text_mode else voice.listen(timeout=15, phrase_limit=20))
    if not task:
        print("No task given.")
        return
    start_escape_listener()
    print("Press Esc at any time to stop. Slam the mouse into a corner for an emergency stop.")
    try:
        run_task(task, say, text_mode=text_mode, dry_run=args.dry_run, mode=args.mode)
    except StopRequested:
        say("Stopped.")
    except KeyboardInterrupt:
        say("Stopped.")


if __name__ == "__main__":
    sys.exit(main())
