"""Calling (item G): Jarvis calls her phone through the Jarvis Mobile app.

The call is app-to-app and free: PC Jarvis and Jarvis Mobile are connected
through the phone link (phone.py), and phone.phone_call() makes the phone
ring inside the Jarvis app with Jarvis speaking. There is NO carrier or
paid telephony service anywhere in this — if the phone app is not
connected, the call simply cannot be placed and that is reported honestly.

Two flows:
  * Call-on-finish: when a task completes, Jarvis can call the phone and
    speak the result. A settings toggle turns this on/off, a per-task
    "call me" choice overrides it, and by default only tasks that took a
    while (or were explicitly marked) trigger a call — tiny instant tasks
    never ring the phone unless she asked.
  * Call-in tasking: from Jarvis Mobile she calls the PC, speaks a task,
    the PC does it and calls back with the result (pc_call.py handles the
    incoming call; start_agent_task() here is the same runner with the
    finish-callback attached, also used by the mobile "task by call"
    button and the chat tools).

Safety: a call only ever SPEAKS and ASKS. Consequential actions (buying,
sending, deleting) still need her spoken yes on the call or her tap in the
app — nothing in this module performs them.
"""
import json
import os
import threading
import time
from pathlib import Path

_SETTINGS_FILE = Path(os.environ.get(
    "JARVIS_CALLING_SETTINGS",
    str(Path.home() / ".jarvis" / "calling.json")))
_lock = threading.Lock()
_history = []          # recent call records, newest last (in memory)
_MAX_HISTORY = 50
DEFAULT_MIN_SECONDS = 60   # tasks shorter than this do not ring by default


# ------------------------------------------------------------ settings

def _load_settings():
    try:
        data = json.loads(_SETTINGS_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def settings():
    data = _load_settings()
    return {
        "enabled": bool(data.get("enabled", True)),
        "min_seconds": int(data.get("min_seconds", DEFAULT_MIN_SECONDS)),
    }


def set_settings(enabled=None, min_seconds=None):
    data = _load_settings()
    if enabled is not None:
        data["enabled"] = bool(enabled)
    if min_seconds is not None:
        try:
            data["min_seconds"] = max(0, int(min_seconds))
        except (TypeError, ValueError):
            pass
    try:
        _SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        _SETTINGS_FILE.write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass
    return settings()


# ------------------------------------------------------------ records

def _record(kind, task, message, status):
    entry = {"kind": kind, "task": str(task or "")[:300],
             "message": str(message or "")[:1500], "status": status,
             "at": time.time()}
    with _lock:
        _history.append(entry)
        del _history[:-_MAX_HISTORY]
    return entry


def history():
    with _lock:
        return list(reversed(_history))


# ------------------------------------------------------------ the call itself

def place_call(message):
    """Ring her phone through Jarvis Mobile and speak `message`.

    Returns (ok, detail). Uses the fixed voice path on the phone side (the
    app speaks with its own voice) — the PC side only delivers the text.
    """
    try:
        import phone
    except Exception as exc:
        return False, f"phone link unavailable: {exc}"
    if not phone.online():
        return False, ("phone not connected — the Jarvis app on the phone "
                       "is not polling the PC right now")
    result = phone.phone_call(str(message)[:1500])
    if isinstance(result, str) and ("error" in result.lower()
                                    or "no phone" in result.lower()
                                    or "did not answer" in result.lower()):
        return False, result
    return True, result if isinstance(result, str) else "call placed"


def call_me_now(message):
    """Immediate call (the 'call my phone now' button / test call)."""
    ok, detail = place_call(message)
    _record("now", "", message, "called" if ok else f"failed: {detail}")
    return ok, detail


# ------------------------------------------------------------ call-on-finish

def should_call(duration_s=None, call_me=None):
    """Decide whether a finished task rings the phone. Returns (bool, why)."""
    cfg = settings()
    if call_me is False:
        return False, "you asked not to be called for this one"
    if not cfg["enabled"]:
        return False, "call-on-finish is turned off in settings"
    if call_me is True:
        return True, "you asked to be called when this finished"
    if duration_s is not None and duration_s >= cfg["min_seconds"]:
        return True, f"the task took {int(duration_s)} seconds"
    return False, "quick task — no call unless you ask for one"


def notify_task_done(task, result, duration_s=None, call_me=None, source="task"):
    """Record a finished task and call the phone if it qualifies.

    The call is placed on a background thread so the finisher never blocks.
    Returns the decision dict (also stored in history either way).
    """
    message = (f"Hi, it's Jarvis. Your task is finished. You asked: {task}. "
               f"Result: {result}")
    will, why = should_call(duration_s, call_me)
    if not will:
        _record("finish", task, message, f"no call ({why})")
        return {"will_call": False, "reason": why}
    entry = _record("finish", task, message, "calling")

    def deliver():
        ok, detail = place_call(message)
        entry["status"] = "called" if ok else f"failed: {detail}"

    threading.Thread(target=deliver, daemon=True).start()
    return {"will_call": True, "reason": why}


# ------------------------------------------------------------ task runners

def _run_agent_text(text):
    """Run one chat/agent turn and return what Jarvis would say."""
    from agent import run_turn
    events = []
    run_turn(str(text), [], lambda kind, value: events.append((kind, value)))
    said = [str(value) for kind, value in events if kind == "say"]
    reply = " ".join(said).strip()
    if not reply and events:
        reply = str(events[-1][1])
    return reply or "Done."


def start_agent_task(text, call_me=True, source="call-in"):
    """Run a spoken/typed task in the background; call back with the result.

    This is the call-in tasking flow: she asks from the phone while away,
    the PC does the work, and the finish-callback rings her phone with the
    outcome (or with the problem, if it failed).
    """
    started = time.time()

    def work():
        try:
            reply = _run_agent_text(text)
        except Exception as exc:
            reply = f"I could not finish that: {exc}"
        notify_task_done(text, reply, duration_s=time.time() - started,
                         call_me=call_me, source=source)

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    return thread


def watch_desktop_task(task_text, call_me=None):
    """Watch a running desktop_agent task; when it stops, apply call-on-finish."""
    started = time.time()

    def work():
        import desktop_agent
        # give the task a moment to actually start
        for _ in range(50):
            if desktop_agent.is_running():
                break
            time.sleep(0.2)
        while desktop_agent.is_running():
            time.sleep(1.0)
        tail = desktop_agent.task_log[-3:] if desktop_agent.task_log else []
        result = " ".join(str(x) for x in tail) or "The desktop task stopped."
        notify_task_done(task_text, result,
                         duration_s=time.time() - started, call_me=call_me,
                         source="desktop")

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    return thread


# ------------------------------------------------------------ chat tools

def tool_call_settings(enabled=None, min_seconds=None):
    """Calling settings: see or change whether Jarvis calls your phone when tasks finish, and how long a task must run before it rings (seconds). No arguments = just report the settings."""
    if enabled is None and min_seconds is None:
        cfg = settings()
        return (f"Call-on-finish is {'on' if cfg['enabled'] else 'off'}. "
                f"Tasks ring your phone when they take {cfg['min_seconds']} "
                "seconds or more, or whenever you say 'call me when it's done'. "
                "Calls are free, inside the Jarvis app on your phone.")
    cfg = set_settings(enabled=enabled, min_seconds=min_seconds)
    return f"Calling settings saved: call-on-finish {'on' if cfg['enabled'] else 'off'}, minimum {cfg['min_seconds']} seconds."


def tool_call_task(task):
    """Give Jarvis a task by 'call': Jarvis does it on the PC and calls your phone (in the Jarvis app) with the result when it's done."""
    start_agent_task(task, call_me=True, source="tool")
    return "On it. I'll call your phone in the Jarvis app with the result when it's done."


def tool_call_history():
    """Show the recent Jarvis phone calls and finished-task call decisions."""
    rows = history()
    if not rows:
        return "No calls yet."
    lines = []
    for row in rows[:10]:
        when = time.strftime("%H:%M", time.localtime(row["at"]))
        lines.append(f"{when} [{row['kind']}] {row['status']} — {row['message'][:120]}")
    return "\n".join(lines)


TOOLS = {
    "call_settings": tool_call_settings,
    "call_task": tool_call_task,
    "call_history": tool_call_history,
}
