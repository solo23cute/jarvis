"""Proactive suggestions, merged from Clicker — AI Buddy.

Looks at today's calendar events, upcoming reminders and open to-dos in Jarvis's
own assistant data and offers a short list of things Jarvis can take off your
plate right now. Suggestions can be accepted (you get the ready-made prompt to
run), dismissed, or adjusted with your own change. State is saved in Jarvis's
assistant data folder (or JARVIS_SUGGESTIONS). Nothing runs by itself: accepting
only hands you the prompt, it never starts work on its own.
"""
import hashlib
import json
import os
import threading
from datetime import datetime, timedelta

import assistant
from config import ASSISTANT_DIR

_LOCK = threading.RLock()
_LAST = []


def suggestions_path():
    override = (os.environ.get("JARVIS_SUGGESTIONS") or "").strip()
    if override:
        return override
    return str(ASSISTANT_DIR / "suggestions.json")


def _load():
    try:
        with open(suggestions_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            data.setdefault("dismissed", [])
            data.setdefault("accepted", [])
            return data
    except (OSError, ValueError):
        pass
    return {"dismissed": [], "accepted": []}


def _save(data):
    path = suggestions_path()
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


def _sid(kind, title):
    return "s" + hashlib.sha1((kind + "|" + title).encode("utf-8")).hexdigest()[:7]


def _item(kind, title, description, prompt, minutes=5):
    return {"id": _sid(kind, title), "kind": kind, "title": title, "description": description,
            "prompt": prompt, "minutes": minutes}


def generate(now=None, use_cache=False):
    """Build suggestions from today's events, reminders and to-dos."""
    global _LAST
    now = now or datetime.now()
    items = []
    try:
        events = assistant._load("calendar")
    except Exception:
        events = []
    for event in events:
        start = str(event.get("start", ""))
        try:
            when = datetime.fromisoformat(start)
            if when.date() != now.date() or when + timedelta(minutes=30) < now:
                continue
        except (TypeError, ValueError):
            continue
        title = "Get ready for %s" % event.get("title", "meeting")
        desc = "Today at %s%s" % (start[11:16] if len(start) >= 16 else start,
                                  (" — " + event["notes"]) if event.get("notes") else "")
        prompt = ("Help me get ready for my event '%s' at %s. List what I need to prepare and one short checklist."
                  % (event.get("title", ""), start))
        items.append(_item("event", title, desc, prompt, 5))
    try:
        reminders = assistant._load("reminders")
    except Exception:
        reminders = []
    upcoming = [r for r in reminders if str(r.get("due", "")) >= now.isoformat(timespec="seconds")]
    for reminder in sorted(upcoming, key=lambda r: r.get("due", ""))[:5]:
        if reminder.get("kind") == "timer":
            continue
        due = str(reminder.get("due", ""))
        title = "Handle: %s" % str(reminder.get("text", "reminder"))[:70]
        desc = "Due %s" % due.replace("T", " ")[:16]
        prompt = "Help me handle this reminder: %s (due %s). Give me the next steps." % (
            reminder.get("text", ""), due.replace("T", " ")[:16])
        items.append(_item("reminder", title, desc, prompt, 10))
    try:
        todos = [t for t in assistant._load("todos") if not t.get("done")]
    except Exception:
        todos = []
    if todos:
        first = str(todos[0].get("text", "to-do"))[:70]
        items.append(_item("todo", "Work on: %s" % first,
                           "%d open to-do%s, starting with '%s'." % (
                               len(todos), "" if len(todos) == 1 else "s", first),
                           "Help me work through my open to-dos, starting with '%s'. Give me the first small step."
                           % todos[0].get("text", ""), 10))
    items.append(_item("day", "Plan my day",
                       "A short plan from your schedule, reminders and to-dos.",
                       "Give me a short, clear plan for today using my schedule, reminders and to-dos. "
                       "Put the most important thing first.", 5))
    items.append(_item("briefing", "Daily briefing",
                       "Weather, plans, reminders and lists in one short read.",
                       "Give me my daily briefing.", 5))
    data = _load()
    dismissed = set(data.get("dismissed") or [])
    accepted = set(data.get("accepted") or [])
    adjusted = data.get("adjusted") or {}
    seen = set()
    out = []
    for item in items:
        if item["id"] in dismissed or item["id"] in seen:
            continue
        seen.add(item["id"])
        change = str(adjusted.get(item["id"]) or "").strip()
        if change:
            item["prompt"] = item["prompt"] + " Change: " + change[:300]
            item["description"] = change[:160]
            item["adjusted"] = True
        item["accepted"] = item["id"] in accepted
        out.append(item)
        if len(out) >= 6:
            break
    _LAST = out
    if not use_cache:
        data["last_generated"] = now.replace(microsecond=0).isoformat()
        _save(data)
    return out


def _find(sid):
    global _LAST
    if not _LAST:
        generate(use_cache=True)
    for item in _LAST:
        if item.get("id") == sid:
            return item
    return None


def accept(sid):
    item = _find(str(sid or "").strip())
    if not item:
        generate()
        item = _find(str(sid or "").strip())
    if not item:
        return None, "No suggestion has that id. Ask for suggestions first."
    data = _load()
    if item["id"] not in (data.get("accepted") or []):
        data.setdefault("accepted", []).append(item["id"])
        _save(data)
    return item, "Suggestion '%s' is ready.\nPrompt: %s" % (item["title"], item["prompt"])


def dismiss(sid):
    item = _find(str(sid or "").strip())
    if not item:
        generate()
        item = _find(str(sid or "").strip())
    if not item:
        return None
    data = _load()
    if item["id"] not in data.setdefault("dismissed", []):
        data["dismissed"].append(item["id"])
        _save(data)
    return item


def adjust(sid, change):
    item = _find(str(sid or "").strip())
    if not item:
        generate()
        item = _find(str(sid or "").strip())
    if not item:
        return None
    change = " ".join(str(change or "").split())
    if change:
        data = _load()
        data.setdefault("adjusted", {})[item["id"]] = change[:300]
        _save(data)
        item["prompt"] = item["prompt"] + " Change: " + change[:300]
        item["description"] = change[:160]
        item["adjusted"] = True
    return item


def format_suggestions(items=None, limit=5):
    items = generate(use_cache=True) if items is None else items
    items = [item for item in items if not item.get("accepted")]
    if not items:
        return "No suggestions right now. All done, or dismissed. Say suggestions again later."
    lines = ["Suggestions (say do <id>, adjust <id> <change>, or nah <id>):"]
    for item in items[:limit]:
        lines.append("- %s [%s] %s (%d min): %s" % (
            item["title"], item["id"], item["description"], item.get("minutes", 5), item.get("prompt", "")[:180]))
    return "\n".join(lines)


def execute_suggestions(args):
    action = str(args.get("action") or "list").strip().lower()
    if action in ("list", "show", "suggest", "morning"):
        return format_suggestions(generate(), limit=args.get("limit", 5))
    if action in ("do", "accept", "run", "start"):
        item, message = accept(args.get("id", ""))
        return message
    if action in ("dismiss", "nah", "no", "skip"):
        item = dismiss(args.get("id", ""))
        return ("Dismissed suggestion: %s" % item["title"]) if item else "No suggestion has that id."
    if action in ("adjust", "change", "edit"):
        item = adjust(args.get("id", ""), args.get("change", "") or args.get("text", ""))
        return ("Adjusted suggestion '%s': %s\nNew prompt: %s" % (item["title"], item.get("description", ""), item["prompt"])) if item else "No suggestion has that id."
    if action in ("reset", "clear"):
        data = _load()
        data["dismissed"] = []
        data["accepted"] = []
        data["adjusted"] = {}
        _save(data)
        return "Reset all dismissed, accepted and adjusted suggestions."
    return "Unknown suggestions action. Use list, do, dismiss, adjust or reset."


def suggestions(action="list", id="", change="", limit=5):
    """Proactive suggestions from your day. action: list, do (id), dismiss (id), adjust (id+change), reset."""
    return execute_suggestions({"action": action, "id": id, "change": change, "limit": limit})


TOOLS = {
    "suggestions": suggestions,
}
