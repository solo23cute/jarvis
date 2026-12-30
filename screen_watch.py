"""Live screen watch: Jarvis looks at Solo's screen — only when asked.

Two ways in, both started by Solo, both stoppable by Solo:

  - screen_look: one look, right now. "Jarvis, what's on my screen?"
    He grabs one screenshot, describes it with the local vision model
    Jarvis already uses (jarvis_vision + Ollama on this same PC), and
    answers. Nothing is saved.
  - screen_watch_start / screen_watch_stop / screen_watch_status: a
    watch session. "Watch my screen and tell me when the download
    finishes." Jarvis checks the screen every little while, and the
    moment the thing Solo named shows up, he says so out loud and the
    watch ends. Solo can stop it any time.

Privacy is the design, not a footnote:

  - Jarvis NEVER looks on his own. A look happens only when Solo asks
    for one, or inside a watch session Solo explicitly started.
  - Everything stays on this PC. Screenshots go to the local vision
    model on this machine and nowhere else — no cloud, no uploads.
  - Screenshots are held in memory only and thrown away after each
    check. The one exception: screen_look(keep=True), when Solo asks to
    keep the picture; then it is saved to the usual screenshot folder.
  - A watch session announces itself out loud when it starts and when
    it stops, and screen_watch_status always says plainly whether
    Jarvis is watching. The session state is also mirrored to
    ~/.jarvis/screen_watch.json so the state is never a secret.

Original implementation. Capture and description reuse the repo's own
jarvis_vision.py (PR #33's computer_use stack sits on the same pieces).
Free and local only: no keys, no services, nothing paid.

Honest limits are in docs/SCREEN-WATCH.md — the short version: the
local vision model is a small one, so descriptions are "what's roughly
on screen", not a perfect read; and this build was tested with fake
frames in this VM, which has no real display. The first real test is on
Solo's PC, together.
"""
import json
import os
import threading
import time
from pathlib import Path

_LOCK = threading.RLock()

DEFAULT_INTERVAL = 20
MIN_INTERVAL = 5
MAX_INTERVAL = 300
MAX_CONSECUTIVE_ERRORS = 3

# Test seams: the test suite replaces these with fakes. In real runs they
# stay None and the repo's own jarvis_vision / voice modules are used.
capture_screen = None   # () -> (image, scale)
describe_screen = None  # (question, image) -> raw reply text
speak_text = None       # (text) -> None


# ------------------------------------------------------------------- plumbing

def _capture():
    if capture_screen is not None:
        return capture_screen()
    import jarvis_vision
    return jarvis_vision.capture_screen()


def _describe(question, image):
    if describe_screen is not None:
        return describe_screen(question, image)
    import jarvis_vision
    return jarvis_vision.ask_screen(question, image)


def _spoken_part(raw_reply):
    """Strip jarvis_vision's [POINT:...] tag, keeping the spoken text."""
    try:
        import jarvis_vision
        spoken, _point = jarvis_vision.parse_point(raw_reply or "")
        return spoken
    except Exception:
        return (raw_reply or "").strip()


def _speak(text):
    """Say something out loud if a voice is available; never fail over it."""
    try:
        if speak_text is not None:
            speak_text(text)
            return
        import voice
        voice.speak(text)
    except Exception:
        pass


# ------------------------------------------------------------- state / record

def state_path():
    override = (os.environ.get("JARVIS_SCREEN_WATCH") or "").strip()
    if override:
        return override
    return str(Path.home() / ".jarvis" / "screen_watch.json")


def _write_state(watching, condition="", alert=""):
    """Mirror the watch state to disk: the always-checkable record."""
    data = {"watching": bool(watching), "condition": condition,
            "alert": alert, "updated_at": time.time()}
    try:
        path = state_path()
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)
    except OSError:
        pass  # the record is a courtesy; the session itself still works


_session = {
    "running": False,
    "condition": "",
    "started_at": 0.0,
    "interval": DEFAULT_INTERVAL,
    "checks": 0,
    "last_reply": "",
    "alert": "",
    "error": "",
    "thread": None,
    "stop": None,
}


def _reset_session():
    _session.update({"running": False, "condition": "", "started_at": 0.0,
                     "interval": DEFAULT_INTERVAL, "checks": 0,
                     "last_reply": "", "alert": "", "error": "",
                     "thread": None, "stop": threading.Event()})


_reset_session()


# ------------------------------------------------------------------ one look

LOOK_PROMPT = ("Describe what is on this screen in two or three short, "
               "plain sentences: what program is open, what it is "
               "showing, and anything that looks important or wrong.")


def screen_look(question="", keep=False):
    """Look at the screen once, right now, and describe it. keep=True saves the screenshot."""
    prompt = str(question or "").strip() or LOOK_PROMPT
    try:
        image, _scale = _capture()
    except Exception as exc:
        return ("I couldn't grab the screen just now (%s). On this PC that "
                "usually means there is no display I can see, or screen "
                "capture is not allowed yet." % exc.__class__.__name__)
    try:
        reply = _describe(prompt, image)
    except Exception as exc:
        return ("I got the screenshot, but the local vision model did not "
                "answer (%s). It lives in Ollama on this PC — it may not "
                "be running." % exc.__class__.__name__)
    answer = _spoken_part(reply) or "The vision model did not describe anything."
    if keep:
        try:
            from config import SCREENSHOT_DIR
            folder = Path(SCREENSHOT_DIR)
            folder.mkdir(parents=True, exist_ok=True)
            name = "screen-%s.png" % time.strftime("%Y%m%d-%H%M%S")
            image.save(str(folder / name))
            answer += " I saved that screenshot to %s." % (folder / name)
        except Exception:
            answer += " I could not save the screenshot, though."
    return answer


# -------------------------------------------------------------- watch session

def _judge_prompt(condition):
    return ("You are checking a screenshot for one thing only. "
            "Has this happened on the screen: %s? "
            "Answer with YES or NO as the very first word, then one "
            "short sentence saying what you see." % condition)


def _watch_loop():
    errors = 0
    while not _session["stop"].is_set():
        try:
            image, _scale = _capture()
            reply = _spoken_part(_describe(
                _judge_prompt(_session["condition"]), image))
            errors = 0
        except Exception as exc:
            errors += 1
            reply = ""
            if errors >= MAX_CONSECUTIVE_ERRORS:
                with _LOCK:
                    _session["error"] = (
                        "the watch kept failing (%s)" % exc.__class__.__name__)
                break
        with _LOCK:
            _session["checks"] += 1
            if reply:
                _session["last_reply"] = reply
        if reply and reply.strip().upper().startswith("YES"):
            with _LOCK:
                _session["alert"] = reply
            _speak("Screen watch: %s" % reply)
            break
        _session["stop"].wait(_session["interval"])
    with _LOCK:
        _session["running"] = False
        alert = _session["alert"]
        condition = _session["condition"]
    _write_state(False, condition, alert)


def screen_watch_start(condition="", interval_seconds=DEFAULT_INTERVAL):
    """Start watching the screen for one named thing. Jarvis speaks up the moment it appears."""
    what = str(condition or "").strip()
    if not what:
        return ("Tell me what to watch for — one thing, like \"the "
                "download is finished\" or \"an error pops up\".")
    try:
        interval = int(interval_seconds)
    except (TypeError, ValueError):
        interval = DEFAULT_INTERVAL
    interval = max(MIN_INTERVAL, min(MAX_INTERVAL, interval))
    with _LOCK:
        if _session["running"]:
            return ("I'm already watching your screen for \"%s\". Stop "
                    "that watch first if you want a different one." %
                    _session["condition"])
        _reset_session()
        _session.update({"running": True, "condition": what,
                         "started_at": time.time(), "interval": interval})
        thread = threading.Thread(target=_watch_loop, daemon=True,
                                  name="jarvis-screen-watch")
        _session["thread"] = thread
    _write_state(True, what)
    thread.start()
    _speak("I'm watching your screen now, for: %s. Say \"stop watching\" "
           "any time to end it." % what)
    return ("Watching your screen for \"%s\" — checking every %d seconds. "
            "I'll speak up the moment I see it, and you can stop me any "
            "time with screen_watch_stop." % (what, interval))


def screen_watch_stop():
    """Stop the current screen watch, if one is running."""
    with _LOCK:
        if not _session["running"] and not _session["alert"]:
            return "I'm not watching your screen right now."
        condition = _session["condition"]
        checks = _session["checks"]
        alert = _session["alert"]
        was_running = _session["running"]
        if _session["stop"] is not None:
            _session["stop"].set()
    _write_state(False, condition, alert)
    if was_running:
        _speak("Stopped watching your screen.")
    if alert:
        return ("Stopped the watch for \"%s\" after %d checks. It did "
                "happen: %s" % (condition, checks, alert))
    return ("Stopped the watch for \"%s\" after %d checks. It had not "
            "happened yet." % (condition, checks))


def screen_watch_status():
    """Report plainly whether Jarvis is watching the screen, and for what."""
    with _LOCK:
        running = _session["running"]
        condition = _session["condition"]
        started = _session["started_at"]
        checks = _session["checks"]
        last = _session["last_reply"]
        alert = _session["alert"]
        error = _session["error"]
        interval = _session["interval"]
    if running:
        minutes = max(0.0, (time.time() - started) / 60.0)
        parts = ["Yes — I'm watching your screen for \"%s\" (started "
                 "%.0f minutes ago, %d checks so far, one every %d "
                 "seconds)." % (condition, minutes, checks, interval)]
        if last:
            parts.append("Last check: %s" % last)
        return " ".join(parts)
    if alert:
        return ("Not watching now. The last watch, for \"%s\", did see "
                "it: %s" % (condition, alert))
    if error:
        return ("Not watching now. The last watch, for \"%s\", stopped "
                "because %s." % (condition, error))
    if condition:
        return ("Not watching now. The last watch was for \"%s\" and "
                "ended without it happening." % condition)
    return "Not watching. Jarvis only looks at your screen when you ask."


TOOLS = {
    "screen_look": screen_look,
    "screen_watch_start": screen_watch_start,
    "screen_watch_stop": screen_watch_stop,
    "screen_watch_status": screen_watch_status,
}
