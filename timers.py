"""Timers and Pomodoro, merged from Clicker — AI Buddy.

A timer is a reminder with kind "timer" in Jarvis's normal reminder store, so it
fires through the same due-reminder announcer as every other reminder — no second
scheduler to keep running. Say or type: timer start 10 minutes, pomodoro,
timer list, timer cancel <id>.
"""
import re
from datetime import datetime, timedelta

import assistant


class _ReminderStore:
    """The small store shape Clicker's timers expect, over assistant.py's reminders."""

    def add_reminder(self, text, due_iso, repeat="none", kind="timer"):
        reminders = assistant._load("reminders")
        item = {"id": assistant._next_id(reminders), "text": str(text).strip(), "due": due_iso,
                "created": assistant._now().isoformat(timespec="seconds"),
                "notified": False, "pc_spoken": False, "repeat": repeat, "kind": kind}
        reminders.append(item)
        assistant._save("reminders", reminders)
        return item

    def list_reminders(self):
        return assistant._load("reminders")

    def get_reminder(self, rid):
        for item in assistant._load("reminders"):
            if str(item.get("id")) == str(rid):
                return item
        return None

    def delete_reminder(self, rid):
        reminders = assistant._load("reminders")
        keep = [r for r in reminders if str(r.get("id")) != str(rid)]
        if len(keep) != len(reminders):
            assistant._save("reminders", keep)


_STORE = _ReminderStore()


def _parse_duration(text):
    raw = str(text or "").strip().lower()
    if not raw:
        return 0
    parts = re.findall(r"(\d+(?:\.\d+)?)\s*(hours?|hrs?|h|minutes?|mins?|m|seconds?|secs?|s)\b", raw)
    if not parts:
        match = re.fullmatch(r"\d+(?:\.\d+)?", raw)
        if match:
            return int(float(raw) * 60)
        return 0
    seconds = 0.0
    for amount, unit in parts:
        value = float(amount)
        if unit.startswith("h"):
            seconds += value * 3600
        elif unit.startswith("m"):
            seconds += value * 60
        else:
            seconds += value
    return int(round(seconds))


def format_duration(seconds):
    seconds = max(0, int(round(float(seconds or 0))))
    if seconds < 60:
        return "%d second%s" % (seconds, "" if seconds == 1 else "s")
    if seconds < 3600:
        minutes, sec = divmod(seconds, 60)
        return "%d minute%s%s" % (minutes, "" if minutes == 1 else "s", (" %d seconds" % sec) if sec else "")
    hours, rest = divmod(seconds, 3600)
    minutes = rest // 60
    return "%d hour%s%s" % (hours, "" if hours == 1 else "s", (" %d minutes" % minutes) if minutes else "")


def start(store=None, minutes=0, seconds=0, label="", duration="", pomodoro=False):
    store = store or _STORE
    try:
        minutes = float(minutes or 0)
        seconds = float(seconds or 0)
    except (TypeError, ValueError):
        raise ValueError("Timer length must be a number.")
    total = minutes * 60 + seconds
    if duration:
        total += _parse_duration(duration)
    if pomodoro and total <= 0:
        total = 25 * 60
    if total <= 0:
        raise ValueError("Tell me how long the timer should run, like 10 minutes.")
    if total > 7 * 24 * 3600:
        raise ValueError("Timers can be up to 7 days long.")
    total = int(round(total))
    name = " ".join(str(label or "").split())[:120]
    if not name:
        name = "Pomodoro" if pomodoro else "Timer"
    due = (datetime.now() + timedelta(seconds=total)).replace(microsecond=0)
    entry = store.add_reminder(name, due.isoformat(), repeat="none", kind="timer")
    return entry, total


def list_timers(store=None):
    store = store or _STORE
    return [item for item in store.list_reminders() if item.get("kind") == "timer"]


def cancel(rid, store=None):
    store = store or _STORE
    rid = str(rid or "").strip()
    entry = store.get_reminder(rid)
    if not entry:
        return None
    if entry.get("kind") != "timer":
        return None
    store.delete_reminder(rid)
    return entry


def describe_timers(items=None):
    items = list_timers() if items is None else items
    if not items:
        return "No active timers. Say 'set a timer for 10 minutes' to start one."
    lines = ["Active timers (%d):" % len(items)]
    now = datetime.now()
    for item in items:
        try:
            due = datetime.fromisoformat(item.get("due", ""))
            left = max(0, int((due - now).total_seconds()))
            when = "ends in " + format_duration(left)
        except (TypeError, ValueError):
            when = "due " + str(item.get("due", ""))
        lines.append("- %s [%s]: %s" % (item.get("text", "Timer"), item.get("id", ""), when))
    return "\n".join(lines)


def execute_timer(args, store=None):
    action = str(args.get("action") or "start").strip().lower()
    if action in ("start", "set", "add", "pomodoro", "focus"):
        entry, total = start(
            store=store,
            minutes=args.get("minutes", 0),
            seconds=args.get("seconds", 0),
            label=args.get("label", ""),
            duration=args.get("duration", ""),
            pomodoro=(action in ("pomodoro", "focus")),
        )
        return "Timer %s (%s) is set for %s. I will alert you when it ends." % (
            entry["id"], entry.get("text", "Timer"), format_duration(total))
    if action in ("list", "status", "all"):
        return describe_timers(list_timers(store))
    if action in ("cancel", "stop", "delete", "remove"):
        rid = str(args.get("id") or "").strip()
        if not rid:
            return "Give the timer id from the timer list to cancel it."
        removed = cancel(rid, store)
        return ("Canceled timer %s (%s)." % (removed["id"], removed.get("text", "Timer"))) if removed else "No timer has that id."
    return "Unknown timer action. Use start, list or cancel."


def timer(action="start", minutes=0, seconds=0, label="", duration="", id=""):
    """Run a timer or Pomodoro. action: start, pomodoro, list or cancel (cancel needs id from list)."""
    try:
        return execute_timer({"action": action, "minutes": minutes, "seconds": seconds,
                              "label": label, "duration": duration, "id": id})
    except ValueError as exc:
        return str(exc)


TOOLS = {
    "timer": timer,
}
