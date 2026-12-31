"""Learning loop: suggest lessons from local usage traces — never apply silently.

Solo approved the top picks from the Jarvis brain research
(2026-12-30): OpenJarvis's learning loop — improve from local usage
traces — re-engineered here in original code (see
docs/BRAIN-LAYERS.md, layer 5: Learning), on top of the existing
learning memory (learning_memory.py).

The loop, honestly:

- **Traces.** agent.run_turn records what Solo asked (her words only,
  never the replies) in a local trace file, ~/.jarvis/traces.jsonl
  (env override: JARVIS_TRACES), capped and rotated. Local only —
  nothing leaves the machine, and learning_loop_clear wipes it.
- **Mining.** A pass over the traces looks for two shapes:
  1. Corrections Solo made in conversation ("don't call it that,
     call it this") that are not lessons yet — spotted by the
     learning memory's own conservative detector.
  2. Requests she repeats (the same ask three or more times) — a
     standing fact worth remembering so the brain meets her halfway.
- **Suggesting, never applying.** Mining only creates *pending
  suggestions* (~/.jarvis/learning_loop.json, env override:
  JARVIS_LEARNING_LOOP). Nothing enters the learning memory until a
  suggestion is applied — by Solo's word, through the
  learning_loop_apply tool — and applying goes through the learning
  memory's own functions, so a suggested lesson is stored exactly
  like a lesson taught directly, duplicates and all.
- Suggestions carry their scope (the persona who was active, or the
  shared scope), their reason ("asked 4 times in the traces"), and a
  status: pending / applied / dismissed. Dismissed suggestions are
  not re-suggested.

Free and local only. Original implementation.
"""
import json
import os
import re
import threading
from collections import Counter
from datetime import datetime
from pathlib import Path

import learning_memory
import memory_engine

_LOCK = threading.RLock()

_REPEAT_THRESHOLD = 3
_TRACE_CAP_BYTES = 1_000_000
_TRACE_KEEP_LINES = 1000


# --------------------------------------------------------------------- paths

def traces_path():
    override = (os.environ.get("JARVIS_TRACES") or "").strip()
    if override:
        return Path(override)
    return Path.home() / ".jarvis" / "traces.jsonl"


def state_path():
    override = (os.environ.get("JARVIS_LEARNING_LOOP") or "").strip()
    if override:
        return Path(override)
    return Path.home() / ".jarvis" / "learning_loop.json"


def _now():
    return datetime.now().replace(microsecond=0).isoformat(timespec="seconds")


# -------------------------------------------------------------------- traces

def record_turn(user_text, persona=""):
    """Record one thing Solo asked, for later mining. Never raises.

    Only her words are kept (never replies, never tool results), in a
    capped local file. The persona is resolved the same way the
    memory engine resolves it.
    """
    try:
        text = " ".join(str(user_text or "").split()).strip()
        if not text:
            return
        pid = str(persona or "").strip()
        if not pid:
            try:
                import personas
                pid = personas.active_persona_id()
            except Exception:
                pid = ""
        path = traces_path()
        with _LOCK:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"ts": _now(), "user": text,
                                    "persona": pid}) + "\n")
            try:
                if path.stat().st_size > _TRACE_CAP_BYTES:
                    lines = path.read_text(encoding="utf-8").splitlines()
                    path.write_text("\n".join(lines[-_TRACE_KEEP_LINES:]) + "\n",
                                    encoding="utf-8")
            except OSError:
                pass
    except Exception:
        pass


def collect_traces(limit=500):
    """The most recent recorded traces, oldest first."""
    try:
        lines = traces_path().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for line in lines[-limit:]:
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict) and item.get("user"):
            out.append(item)
    return out


def clear_traces():
    """Wipe the trace file. Returns how many traces were removed."""
    traces = collect_traces(limit=100000)
    try:
        traces_path().unlink()
    except OSError:
        pass
    return len(traces)


# --------------------------------------------------------------------- state

def _load_state():
    try:
        data = json.loads(state_path().read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("suggestions"), list):
            return data
    except (OSError, ValueError):
        pass
    return {"suggestions": []}


def _save_state(data):
    with _LOCK:
        path = state_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = str(path) + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            os.replace(tmp, path)
        except OSError:
            pass


def pending_suggestions():
    return [s for s in _load_state()["suggestions"]
            if s.get("status") == "pending"]


# -------------------------------------------------------------------- mining

def _normalize(text):
    return " ".join(re.split(r"[^a-z0-9]+", str(text or "").lower())).strip()


def _lesson_exists(wrong, right, scope):
    try:
        entries = learning_memory.recall("", partition=scope, limit=200)
    except Exception:
        return False
    for entry in entries:
        if entry.get("kind") != "lesson":
            continue
        if (str(entry.get("wrong") or "").strip().lower() == wrong.lower()
                and str(entry.get("right") or "").strip().lower() == right.lower()):
            return True
    return False


def _suggestion_key(kind, wrong, right, text, scope):
    return (kind, wrong.lower(), right.lower(), text.lower(), scope)


def mine_traces(traces, persona=""):
    """Mine traces for new pending suggestions. Returns the new ones.

    Nothing is applied to the learning memory here — this only
    suggests. Suggestions already pending, applied or dismissed are
    not created twice, and corrections that are already lessons are
    not suggested at all.
    """
    state = _load_state()
    known = {_suggestion_key(s.get("kind", ""), s.get("wrong", ""),
                             s.get("right", ""), s.get("text", ""),
                             s.get("scope", "shared"))
             for s in state["suggestions"]}
    next_id = max((int(str(s.get("id", "ll-0")).split("-")[-1])
                   for s in state["suggestions"]
                   if str(s.get("id", "")).startswith("ll-")), default=0) + 1
    created = []

    def add(kind, text, wrong, right, scope, reason):
        nonlocal next_id
        key = _suggestion_key(kind, wrong, right, text, scope)
        if key in known:
            return
        known.add(key)
        suggestion = {"id": "ll-%d" % next_id, "kind": kind, "text": text,
                      "wrong": wrong, "right": right, "scope": scope,
                      "reason": reason, "status": "pending",
                      "created": _now()}
        next_id += 1
        state["suggestions"].append(suggestion)
        created.append(suggestion)

    counts = Counter()
    originals = {}
    scopes = {}
    for trace in traces:
        user = " ".join(str(trace.get("user") or "").split()).strip()
        if not user:
            continue
        scope = memory_engine.scope_for(trace.get("persona") or persona)
        found = learning_memory.detect_correction(user)
        if found and (found["wrong"] or found["right"]):
            if not _lesson_exists(found["wrong"], found["right"], scope):
                add("lesson", "", found["wrong"], found["right"], scope,
                    "Solo corrected this in conversation and it is not a "
                    "lesson yet.")
            continue
        normalized = _normalize(user)
        if len(normalized) >= 10 and not normalized.startswith("remember"):
            counts[normalized] += 1
            originals.setdefault(normalized, user)
            scopes.setdefault(normalized, scope)
    for normalized, count in counts.items():
        if count >= _REPEAT_THRESHOLD:
            add("fact", "Solo asks this often: %s" % originals[normalized],
                "", "", scopes[normalized],
                "Asked %d times in the traces." % count)
    if created:
        _save_state(state)
    return created


def run_pass(persona=""):
    """Mine the recorded traces now. Returns the new suggestions."""
    return mine_traces(collect_traces(), persona=persona)


# ------------------------------------------------------------------ applying

def _find(state, suggestion_id):
    wanted = str(suggestion_id or "").strip().lower()
    for suggestion in state["suggestions"]:
        if str(suggestion.get("id", "")).lower() == wanted:
            return suggestion
    return None


def apply_suggestion(suggestion_id):
    """Apply one pending suggestion through the learning memory itself.

    Lessons go in via learn_correction and facts via remember, in the
    suggestion's scope — exactly as if Solo had taught them directly.
    Returns a plain report of what happened.
    """
    state = _load_state()
    suggestion = _find(state, suggestion_id)
    if suggestion is None:
        return "No suggestion with that id. Say learning_loop_status to see them."
    if suggestion.get("status") != "pending":
        return "Suggestion %s is already %s." % (suggestion["id"],
                                                 suggestion["status"])
    scope = suggestion.get("scope") or "shared"
    if suggestion.get("kind") == "lesson":
        entry = learning_memory.learn_correction(
            suggestion.get("wrong", ""), suggestion.get("right", ""),
            partition=scope, source="learning-loop")
        result = ("Lesson learned: %s" % entry["text"]) if entry else \
            "The learning memory stored nothing for that correction."
    else:
        entry = learning_memory.remember(
            suggestion.get("text", ""), kind="fact", partition=scope,
            source="learning-loop")
        result = ("Remembered: %s" % entry["text"]) if entry else \
            "The learning memory stored nothing for that suggestion."
    suggestion["status"] = "applied"
    suggestion["applied"] = _now()
    _save_state(state)
    return "%s (Suggestion %s, scope %s.)" % (result, suggestion["id"], scope)


def dismiss_suggestion(suggestion_id):
    """Dismiss one pending suggestion; it will not be suggested again."""
    state = _load_state()
    suggestion = _find(state, suggestion_id)
    if suggestion is None:
        return "No suggestion with that id."
    if suggestion.get("status") != "pending":
        return "Suggestion %s is already %s." % (suggestion["id"],
                                                 suggestion["status"])
    suggestion["status"] = "dismissed"
    _save_state(state)
    return "Dismissed suggestion %s — it will not come back." % suggestion["id"]


# --------------------------------------------------------------------- tools

def _describe(suggestion):
    if suggestion.get("kind") == "lesson":
        body = "lesson: it is '%s', not '%s'" % (suggestion.get("right", ""),
                                                 suggestion.get("wrong", ""))
    else:
        body = "fact: %s" % suggestion.get("text", "")
    return "- %s: %s (scope %s; %s)" % (suggestion.get("id"), body,
                                        suggestion.get("scope", "shared"),
                                        suggestion.get("reason", ""))


def learning_loop_status():
    """Report the learning loop: how many traces it holds and which lesson/fact suggestions are waiting for Solo's word. Suggestions are never applied silently."""
    pending = pending_suggestions()
    lines = ["Learning loop: %d trace(s) recorded locally in %s."
             % (len(collect_traces(limit=100000)), traces_path())]
    if not pending:
        lines.append("No suggestions are waiting. Run learning_loop_mine "
                     "after some conversation and I will look for lessons "
                     "and repeated asks.")
    else:
        lines.append("%d suggestion(s) waiting — nothing is learned until "
                     "you apply one:" % len(pending))
        lines.extend(_describe(s) for s in pending)
    return "\n".join(lines)


def learning_loop_mine():
    """Run a learning pass over the recorded conversation traces now: find corrections that are not lessons yet and requests Solo repeats, and queue them as suggestions. Nothing is applied — suggestions wait for learning_loop_apply."""
    created = run_pass()
    if not created:
        return ("The learning pass found nothing new: no untaught corrections "
                "and no request repeated %d or more times in %d trace(s)."
                % (_REPEAT_THRESHOLD, len(collect_traces(limit=100000))))
    return "New suggestion(s):\n" + "\n".join(_describe(s) for s in created)


def learning_loop_apply(suggestion=""):
    """Apply one learning-loop suggestion (by its id, like ll-1) into the learning memory, as a lesson or a fact in its scope. This is Solo's word that the suggestion is right."""
    if not str(suggestion or "").strip():
        return "Give the suggestion id to apply — learning_loop_status lists them."
    return apply_suggestion(suggestion)


def learning_loop_dismiss(suggestion=""):
    """Dismiss one learning-loop suggestion (by its id) so it is not suggested again."""
    if not str(suggestion or "").strip():
        return "Give the suggestion id to dismiss — learning_loop_status lists them."
    return dismiss_suggestion(suggestion)


def learning_loop_clear():
    """Wipe the learning loop's recorded conversation traces. Suggestions already made are kept; the learning memory itself is not touched."""
    removed = clear_traces()
    return "Cleared %d trace(s). The learning memory was not touched." % removed


TOOLS = {
    "learning_loop_status": learning_loop_status,
    "learning_loop_mine": learning_loop_mine,
    "learning_loop_apply": learning_loop_apply,
    "learning_loop_dismiss": learning_loop_dismiss,
    "learning_loop_clear": learning_loop_clear,
}
