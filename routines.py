"""Voice routines: "Jarvis, every Tuesday at five, check my stream schedule."

Solo sets a routine by voice, Jarvis saves it and runs it on schedule. A
routine is a day pattern + a time + an action sentence, stored as JSON in
the assistant data folder (or JARVIS_ROUTINES). main.py starts the
scheduler thread next to the reminder watcher; each tick, due routines
fire through the normal request handler, so a routine can do anything a
spoken request can do.

Safety, same as everywhere else in Jarvis: a routine whose action touches
buying, paying, deleting, logging in or passwords NEVER runs on its own.
When it comes due it stops and asks first (by voice on this PC). If nobody
approves, it is skipped for that slot and the skip is announced — it does
not quietly run later.

Time words: "at five", "at 5:30 pm", "at 17:00" all work. With no am/pm,
"morning" means AM and "evening"/"night" means PM; a bare hour like "at
five" is read as PM (5:00 PM), and the confirmation always says the time
back in words so Solo can delete and re-add it if it heard wrong.
"""
import json
import os
import re
import threading
import time
import uuid
from datetime import datetime, timedelta

from config import ASSISTANT_DIR

_LOCK = threading.RLock()

WEEKDAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
            "friday": 4, "saturday": 5, "sunday": 6}
DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
                "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}

_TIME_RE = re.compile(
    r"\bat\s+(?:(\d{1,2})(?::(\d{2}))?|(one|two|three|four|five|six|seven|eight|"
    r"nine|ten|eleven|twelve))\s*(am|pm)?\b", re.I)

_RISKY_RE = re.compile(
    r"\b(buy|pay|purchase|checkout|delete|remove|erase|order|password|log\s?in|sign\s?in)\b"
    r"|send money|transfer money", re.I)


def classify_action(action):
    """'ask_first' when a routine action touches money, deleting or logins."""
    return "ask_first" if _RISKY_RE.search(str(action or "")) else "auto"


def routines_path():
    override = (os.environ.get("JARVIS_ROUTINES") or "").strip()
    if override:
        return override
    return str(ASSISTANT_DIR / "routines.json")


def _now():
    return datetime.now().replace(microsecond=0).isoformat()


def _load():
    try:
        with open(routines_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("routines"), list):
            return data
    except (OSError, ValueError):
        pass
    return {"routines": []}


def _save(data):
    path = routines_path()
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


def _parse_days(text):
    low = " " + str(text or "").lower() + " "
    if "weekday" in low:
        return [0, 1, 2, 3, 4]
    if "weekend" in low:
        return [5, 6]
    days = sorted({num for name, num in WEEKDAYS.items()
                   if re.search(r"\b%ss?\b" % name, low)})
    if days:
        return days
    return [0, 1, 2, 3, 4, 5, 6]  # every day / daily / every morning / no day named


def _resolve_hour(hour, meridiem, text):
    if meridiem == "am":
        return hour % 12
    if meridiem == "pm":
        return hour % 12 + 12
    if hour > 12:
        return hour  # spoken 24-hour time, like "at 17"
    low = str(text or "").lower()
    if "morning" in low:
        return hour % 12
    if "evening" in low or "night" in low:
        return hour % 12 + 12
    if hour == 12:
        return 12
    return hour + 12  # bare "at five" means 5 PM; the confirmation says it back


def parse_routine(text):
    """Parse "every Tuesday at five, check the schedule" into a routine dict.

    Returns {"days": [...], "hour": int, "minute": int, "action": str}.
    Raises ValueError with a plain-words message when it cannot be read.
    """
    raw = " ".join(str(text or "").split())
    if not raw:
        raise ValueError("Tell me the routine, like 'every Tuesday at five, check my stream schedule'.")
    match = _TIME_RE.search(raw)
    if not match:
        raise ValueError("I need a time in the routine, like 'at five' or 'at 7:30 pm'.")
    if match.group(1) is not None:
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
    else:
        hour = NUMBER_WORDS[match.group(3).lower()]
        minute = 0
    meridiem = (match.group(4) or "").lower()
    hour = _resolve_hour(hour, meridiem, raw)
    if hour > 23 or minute > 59:
        raise ValueError("That time does not look right. Try 'at 5 pm' or 'at 17:30'.")
    days = _parse_days(raw)
    start = None
    every = re.search(r"\bevery\b", raw, re.I)
    if every:
        start = every.start()
    else:
        named = re.search(r"\b(daily|weekdays?|weekends?|mondays?|tuesdays?|wednesdays?|"
                          r"thursdays?|fridays?|saturdays?|sundays?)\b", raw, re.I)
        if named:
            start = named.start()
    if start is None:
        start = match.start()
    action = (raw[:start] + " " + raw[match.end():]).strip(" ,.")
    action = re.sub(r"^(please\s+)?(remind me to|remind me)\s+", "", action, flags=re.I)
    action = " ".join(action.split())[:300]
    if not action:
        raise ValueError("Tell me what the routine should do, like 'check my stream schedule'.")
    return {"days": days, "hour": hour, "minute": minute, "action": action}


def describe_schedule(routine):
    hour = int(routine.get("hour", 0))
    minute = int(routine.get("minute", 0))
    when = "%d:%02d %s" % ((hour + 11) % 12 + 1, minute, "AM" if hour < 12 else "PM")
    days = routine.get("days") or [0, 1, 2, 3, 4, 5, 6]
    if days == [0, 1, 2, 3, 4, 5, 6]:
        label = "every day"
    elif days == [0, 1, 2, 3, 4]:
        label = "every weekday"
    elif days == [5, 6]:
        label = "every weekend"
    else:
        label = "every " + " and ".join(DAY_NAMES[d] for d in days)
    return "%s at %s" % (label, when)


def next_run(routine, after):
    """The first scheduled datetime strictly after `after`, or None."""
    days = routine.get("days") or [0, 1, 2, 3, 4, 5, 6]
    hour, minute = int(routine.get("hour", 0)), int(routine.get("minute", 0))
    for offset in range(0, 8):
        day = (after + timedelta(days=offset)).date()
        if day.weekday() in days:
            candidate = datetime(day.year, day.month, day.day, hour, minute)
            if candidate > after:
                return candidate
    return None


def is_due(routine, now):
    last = routine.get("last_run") or routine.get("created") or ""
    try:
        since = datetime.fromisoformat(last)
    except ValueError:
        since = datetime.min
    nxt = next_run(routine, since)
    return nxt is not None and nxt <= now


def add_routine(text):
    parsed = parse_routine(text)
    with _LOCK:
        data = _load()
        routine = {"id": "r" + uuid.uuid4().hex[:7],
                   "days": parsed["days"], "hour": parsed["hour"],
                   "minute": parsed["minute"], "action": parsed["action"],
                   "created": _now(), "last_run": "", "last_status": ""}
        data["routines"].append(routine)
        if len(data["routines"]) > 100:
            data["routines"] = data["routines"][-100:]
        _save(data)
        return dict(routine)


def list_routines():
    with _LOCK:
        return [dict(routine) for routine in _load()["routines"]]


def _find(data, query):
    target = str(query or "").strip().lower()
    if not target:
        return None
    for routine in data["routines"]:
        if routine.get("id", "").lower() == target:
            return routine
    for routine in data["routines"]:
        if target in routine.get("action", "").lower():
            return routine
    return None


def delete_routine(query):
    with _LOCK:
        data = _load()
        routine = _find(data, query)
        if not routine:
            return None
        data["routines"] = [r for r in data["routines"] if r is not routine]
        _save(data)
        return dict(routine)


def describe_routines(items=None):
    items = list_routines() if items is None else items
    if not items:
        return ("No routines yet. Set one by saying, for example, "
                "'every Tuesday at five, check my stream schedule'.")
    lines = ["Routines (%d):" % len(items)]
    for routine in items:
        note = " (asks first: money/delete/login)" if classify_action(routine["action"]) == "ask_first" else ""
        lines.append("- [%s] %s: %s%s" % (routine.get("id", ""), describe_schedule(routine),
                                          routine.get("action", ""), note))
    return "\n".join(lines)


def _speak(text):
    try:
        import voice
        voice.speak(text)
    except Exception:
        print("Jarvis: " + text)


def _default_run(text):
    """Run a routine action as a normal Jarvis request, speaking the replies."""
    import voice
    from agent import run_turn

    def emit(kind, value):
        if kind == "say":
            voice.speak(value)

    run_turn(text, [], emit)


def _fire(routine, say, run_command):
    say("Running your %s routine: %s" % (describe_schedule(routine), routine["action"]))
    if run_command is None:
        return "announced_only"
    try:
        run_command(routine["action"])
        return "ran"
    except Exception as exc:
        say("That routine hit a problem: %s" % exc)
        return "error"


def run_due(now=None, say=None, run_command=None, confirm=None):
    """Fire every routine that is due. Returns the ids that came due.

    Ask-first routines only run when confirm(question) returns True; with
    no confirm available they are announced and skipped for that slot.
    """
    now = now or datetime.now()
    say = say or _speak
    fired = []
    with _LOCK:
        data = _load()
        changed = False
        for routine in data["routines"]:
            if not is_due(routine, now):
                continue
            schedule = describe_schedule(routine)
            if classify_action(routine.get("action", "")) == "ask_first":
                approved = False
                if confirm is not None:
                    approved = bool(confirm(
                        "Your %s routine wants to: %s. That touches buying, paying, "
                        "deleting or logging in, so I need your yes first. Run it?"
                        % (schedule, routine["action"])))
                if approved:
                    routine["last_status"] = _fire(routine, say, run_command)
                else:
                    say("Your %s routine (%s) needs your approval first, so I "
                        "skipped it this time." % (schedule, routine["action"]))
                    routine["last_status"] = "skipped_needs_approval"
            else:
                routine["last_status"] = _fire(routine, say, run_command)
            routine["last_run"] = now.isoformat(timespec="seconds")
            changed = True
            fired.append(routine["id"])
        if changed:
            _save(data)
    return fired


_SCHEDULER = {"thread": None}


def start_scheduler(say=None, run_command=None, confirm=None, interval=None):
    """Start the routine scheduler thread. Returns False if already running."""
    if _SCHEDULER["thread"] is not None and _SCHEDULER["thread"].is_alive():
        return False
    if interval is None:
        try:
            from config import REMINDER_CHECK_SECONDS
            interval = max(5, REMINDER_CHECK_SECONDS)
        except Exception:
            interval = 30
    say = say or _speak
    if run_command is None:
        run_command = _default_run

    def loop():
        while True:
            try:
                run_due(say=say, run_command=run_command, confirm=confirm)
            except Exception:
                pass  # a bad tick never kills the scheduler
            time.sleep(interval)

    thread = threading.Thread(target=loop, daemon=True)
    thread.start()
    _SCHEDULER["thread"] = thread
    return True


def scheduler_running():
    return _SCHEDULER["thread"] is not None and _SCHEDULER["thread"].is_alive()


def execute_routine(args):
    action = str(args.get("action") or "add").strip().lower()
    try:
        if action in ("add", "create", "set", "new"):
            routine = add_routine(args.get("text", ""))
            note = (" Heads up: that action touches buying, paying, deleting or logging "
                    "in, so this routine will always ask you first when it comes due."
                    if classify_action(routine["action"]) == "ask_first" else "")
            return "Routine %s set: %s — %s.%s" % (
                routine["id"], describe_schedule(routine), routine["action"], note)
        if action in ("list", "all"):
            return describe_routines()
        if action in ("delete", "remove", "cancel"):
            query = str(args.get("id") or args.get("text") or "").strip()
            if not query:
                return "Give the routine id from the routine list to delete it."
            removed = delete_routine(query)
            return ("Deleted routine %s (%s)." % (removed["id"], removed["action"])) if removed \
                else "No routine matches that."
        if action in ("status",):
            return ("The routine scheduler is %s. %s" % (
                "running" if scheduler_running() else "not running in this process",
                describe_routines()))
    except ValueError as exc:
        return str(exc)
    return "Unknown routine action. Use add, list, delete or status."


def routine(action="add", text="", id=""):
    """Voice routines that run on a schedule. action: add (text like 'every Tuesday at five, check my stream schedule'), list, delete (id from list), status."""
    return execute_routine({"action": action, "text": text, "id": id})


TOOLS = {
    "routine": routine,
}
