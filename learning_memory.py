"""Learning memory: a long-term memory that learns, the way lilbear's works.

Solo asked (2026-12-29) for Jarvis to have a memory like lilbear's: one
that remembers Solo, her picks and her projects between sessions, and —
the part the classic assistant memory (assistant.py) does not do —
**learns from corrections**. When Solo corrects Jarvis ("don't call it
that, call it this", "no, not Tuesday — Wednesday"), the correction is
saved as a *lesson*, and lessons are fed back into the brain's prompt so
the same mistake is not made again.

Design:

- Everything is local files under ~/.jarvis/memory/ (env override:
  JARVIS_MEMORY_DIR). One JSON file per partition, written with indent
  so Solo can open and read them herself, plus a plain-text mirror
  (memory.txt) regenerated on every change.
- Entries have kinds: fact, preference, project, lesson. Lessons are
  corrections: what was wrong, what is right instead.
- Partitions: "shared" is the common memory every persona may see.
  A persona (personas.py) can also have a private partition named by
  its id ("ultron", "friday", ...). Facts about Solo default to shared;
  a persona's private partition is used when the persona is named, and
  is searched for that persona. This module stands alone: with no
  personas module present, everything simply lives in "shared".
- Recall is word-matching over the stored text — the same honest,
  explainable approach as the classic memory. There is no embedding
  model and no recall-by-meaning magic; the doc says so plainly.

Wiring (all in this branch):

- Tools: learn_remember / learn_recall / learn_forget / learn_correction
  / learning_memory_status, registered in tools.py like every module.
- Voice phrases: quick_commands routes "remember that ...", "what do
  you remember about ..." and "forget that ..." here first (falling
  back to the classic assistant memory if this module cannot load).
- Prompts: brain.system_prompt() and lilbear_brain.system_prompt()
  append memory_summary() — facts plus the lessons, labelled as rules
  to apply — so what Jarvis learns is in front of the model every turn.
- Corrections spoken mid-conversation: agent.run_turn calls
  note_user_message() on each user message; a clear correction is saved
  at once and a note about it is added to that very turn's system
  prompt, so it applies immediately, not just next session.

Free and local only: no API keys, no services, nothing leaves the
machine. Original implementation.
"""
import json
import os
import re
import threading
from datetime import datetime
from pathlib import Path

_LOCK = threading.RLock()

KINDS = ("fact", "preference", "project", "lesson")
SHARED = "shared"

_FACT_LIMIT = 30
_LESSON_LIMIT = 15


# ------------------------------------------------------------------- storage

def memory_dir():
    override = (os.environ.get("JARVIS_MEMORY_DIR") or "").strip()
    if override:
        return Path(override)
    return Path.home() / ".jarvis" / "memory"


def _partition_name(name):
    cleaned = re.sub(r"[^a-z0-9_-]+", "-", str(name or "").strip().lower()).strip("-")
    return cleaned or SHARED


def _partition_path(partition):
    return memory_dir() / (_partition_name(partition) + ".json")


def _load_partition(partition):
    name = _partition_name(partition)
    try:
        data = json.loads(_partition_path(name).read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("entries"), list):
            return data
    except (OSError, ValueError):
        pass
    return {"partition": name, "entries": []}


def _save_partition(partition, data):
    name = _partition_name(partition)
    with _LOCK:
        folder = memory_dir()
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (name + ".json")
        tmp = str(path) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)
        _write_text_mirror()


def _all_partitions():
    folder = memory_dir()
    try:
        return sorted(p.stem for p in folder.glob("*.json"))
    except OSError:
        return []


def _write_text_mirror():
    """A plain-text rendering of everything remembered, for Solo to open."""
    folder = memory_dir()
    lines = ["Jarvis's learning memory — everything below is stored on this "
             "computer only, in ~/.jarvis/memory/.",
             "Say 'forget that ...' to remove anything.", ""]
    for name in _all_partitions():
        data = _load_partition(name)
        lines.append("== %s ==" % ("Shared memory" if name == SHARED
                                   else "Private memory: %s" % name))
        if not data["entries"]:
            lines.append("(nothing yet)")
        for entry in data["entries"]:
            lines.append("- [%s] %s" % (entry.get("kind", "fact"), entry.get("text", "")))
        lines.append("")
    try:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "memory.txt").write_text("\n".join(lines), encoding="utf-8")
    except OSError:
        pass


def _next_id(entries):
    return max((int(e.get("id", 0)) for e in entries), default=0) + 1


def _now():
    return datetime.now().replace(microsecond=0).isoformat(timespec="seconds")


# ---------------------------------------------------------------------- core

def remember(text, kind="fact", partition=SHARED, source="voice"):
    """Store one entry. Returns the entry dict, or None for empty text.

    Duplicates (same text and kind in the same partition) are not stored
    twice; the existing entry is returned with entry["duplicate"] True.
    """
    text = " ".join(str(text or "").split()).strip()
    if not text:
        return None
    kind = str(kind or "fact").strip().lower()
    if kind not in KINDS:
        kind = "fact"
    name = _partition_name(partition)
    data = _load_partition(name)
    for entry in data["entries"]:
        if entry.get("text", "").lower() == text.lower() and entry.get("kind") == kind:
            dup = dict(entry)
            dup["duplicate"] = True
            return dup
    entry = {"id": _next_id(data["entries"]), "text": text, "kind": kind,
             "saved": _now(), "source": str(source or "voice")}
    data["entries"].append(entry)
    _save_partition(name, data)
    return entry


def _searched_partitions(persona=None, partition=None):
    """Which partitions a recall/forget looks in, in priority order."""
    if partition:
        return [_partition_name(partition)]
    names = []
    if persona:
        p = _partition_name(persona)
        if p != SHARED:
            names.append(p)
    names.append(SHARED)
    return names


def _matches(entry, query):
    q = str(query or "").strip().lower()
    if not q:
        return True
    words = [w for w in re.split(r"[^a-z0-9]+", q) if len(w) > 2]
    if not words:
        return q in entry.get("text", "").lower()
    text = entry.get("text", "").lower()
    return any(w in text for w in words)


def recall(query="", persona=None, partition=None, limit=40):
    """Entries matching query (empty query = everything searched).

    Searches the persona's private partition first (when a persona is
    named), then shared. Returns a list of entry dicts, each tagged with
    its "partition". Lessons matching the query come first.
    """
    hits = []
    for name in _searched_partitions(persona, partition):
        for entry in _load_partition(name)["entries"]:
            if _matches(entry, query):
                hit = dict(entry)
                hit["partition"] = name
                hits.append(hit)
    hits.sort(key=lambda e: (e.get("kind") != "lesson", e.get("id", 0)))
    return hits[:limit]


def forget(match, persona=None, partition=None):
    """Forget entries whose text contains match (or whose id equals it).

    Searches the same partitions recall() would. Returns how many
    entries were removed.
    """
    key = str(match or "").strip().lower()
    if not key:
        return 0
    removed = 0
    for name in _searched_partitions(persona, partition):
        data = _load_partition(name)
        keep = [e for e in data["entries"]
                if str(e.get("id")) != key and key not in e.get("text", "").lower()]
        if len(keep) != len(data["entries"]):
            removed += len(data["entries"]) - len(keep)
            data["entries"] = keep
            _save_partition(name, data)
    return removed


def learn_correction(wrong="", right="", partition=SHARED, source="correction"):
    """Save a correction as a lesson. Returns the entry, or None if empty."""
    wrong = " ".join(str(wrong or "").split()).strip()
    right = " ".join(str(right or "").split()).strip()
    if not wrong and not right:
        return None
    if wrong and right:
        text = "Correction: it is '%s', not '%s'." % (right, wrong)
    elif right:
        text = "Correction: %s." % right.rstrip(".")
    else:
        text = "Correction: do not say '%s'." % wrong
    name = _partition_name(partition)
    data = _load_partition(name)
    for entry in data["entries"]:
        if entry.get("kind") == "lesson" and entry.get("text", "").lower() == text.lower():
            dup = dict(entry)
            dup["duplicate"] = True
            return dup
    entry = {"id": _next_id(data["entries"]), "text": text, "kind": "lesson",
             "wrong": wrong, "right": right, "saved": _now(), "source": source}
    data["entries"].append(entry)
    _save_partition(name, data)
    return entry


def relevant_lessons(text, persona=None):
    """Lessons whose words overlap the given text — the ones to apply now."""
    return [e for e in recall(text, persona=persona) if e.get("kind") == "lesson"]


def memory_summary(persona=None, include_shared=True, limit=_FACT_LIMIT):
    """Prompt-ready summary: facts/preferences/projects, then the lessons.

    persona: include that persona's private partition (named by its id).
    include_shared: also include the shared partition. This is the exact
    call personas.system_prompt() makes on the personas branch.
    """
    names = []
    if persona:
        p = _partition_name(persona)
        if p != SHARED:
            names.append(p)
    if include_shared or not names:
        names.append(SHARED)
    facts, projects, lessons = [], [], []
    for name in names:
        for entry in _load_partition(name)["entries"]:
            kind = entry.get("kind")
            if kind == "lesson":
                lessons.append(entry["text"])
            elif kind == "project":
                projects.append(entry["text"])
            else:
                facts.append(entry["text"])
    sections = []
    if facts:
        sections.append("Facts and preferences:\n" +
                        "\n".join("- " + t for t in facts[-limit:]))
    if projects:
        sections.append("Solo's projects:\n" +
                        "\n".join("- " + t for t in projects[-limit:]))
    if lessons:
        sections.append("Lessons Solo taught you — always apply these:\n" +
                        "\n".join("- " + t for t in lessons[-_LESSON_LIMIT:]))
    # Memory engine (memory_engine.py): facts extracted from conversation,
    # per persona, under this memory. It comes last and says so: the
    # lessons above always win if anything disagrees.
    try:
        import memory_engine
        engine_text = memory_engine.recall_for_prompt(persona)
    except Exception:
        engine_text = ""
    if engine_text:
        sections.append("More Solo has mentioned (memory engine — the lessons "
                        "above always win if anything disagrees):\n" + engine_text)
    return "\n".join(sections)


def counts():
    """{partition: entry count} for every partition on disk."""
    return {name: len(_load_partition(name)["entries"])
            for name in _all_partitions()}


# ------------------------------------------------------- correction detection

_DONT_SAY = re.compile(
    r"don'?t (?:say|call it|call me|call them|call her|call him) "
    r"[\"']?(?P<wrong>.+?)[\"']?\s*[,;—–-]+\s*(?:say|call it|call me|it'?s|its) "
    r"[\"']?(?P<right>.+?)[\"']?[.! ]*$", re.IGNORECASE)
_NOT_X_Y = re.compile(
    r"^(?:no|nope)[,.! ]+(?:not|it'?s not) [\"']?(?P<wrong>.+?)[\"']?\s*"
    r"(?:[,;—–-]+|\bit'?s\b|\bi meant\b) [\"']?(?P<right>.+?)[\"']?[.! ]*$",
    re.IGNORECASE)
_NO_ITS = re.compile(
    r"^(?:no|nope)[,.! ]+(?:it'?s|its|that'?s|the name is) "
    r"[\"']?(?P<right>.+?)[\"']?[.! ]*$", re.IGNORECASE)
_MEANT = re.compile(
    r"^i meant [\"']?(?P<right>.+?)[\"']?[.! ]*$", re.IGNORECASE)
_ACTUALLY = re.compile(
    r"^actually[,.! ]+(?:it'?s |its |the name is )"
    r"[\"']?(?P<right>.+?)[\"']?[.! ]*$", re.IGNORECASE)
_CALLED = re.compile(
    r"(?:it'?s called|the name is) [\"']?(?P<right>.+?)[\"']?[.! ]*$",
    re.IGNORECASE)
_STOP = re.compile(
    r"^stop (?:saying|calling) [\"']?(?P<wrong>.+?)[\"']?[.! ]*$", re.IGNORECASE)


def detect_correction(text):
    """Spot a clear spoken correction. Returns {"wrong":..., "right":...} or None.

    Deliberately conservative: everyday sentences ("no problem", "I
    actually like it") do not match — a correction must be shaped like
    one. Long messages are not treated as corrections.
    """
    raw = " ".join(str(text or "").split()).strip()
    if not raw or len(raw) > 240:
        return None
    for pattern in (_DONT_SAY, _NOT_X_Y, _NO_ITS, _MEANT, _ACTUALLY, _STOP):
        m = pattern.match(raw)
        if m:
            groups = m.groupdict()
            return {"wrong": (groups.get("wrong") or "").strip(),
                    "right": (groups.get("right") or "").strip()}
    m = _CALLED.search(raw)
    if m and len(raw) < 120:
        return {"wrong": "", "right": m.group("right").strip()}
    return None


def note_user_message(text):
    """Save a spoken correction from a conversation turn, if there is one.

    Returns the saved lesson's text (so the caller can tell the brain to
    apply it right away), or None when the message is not a correction
    or the lesson was already known.
    """
    found = detect_correction(text)
    if not found:
        return None
    entry = learn_correction(found["wrong"], found["right"], source="conversation")
    if entry is None or entry.get("duplicate"):
        return None
    return entry["text"]


# ------------------------------------------------------------ spoken helpers

def _active_persona_id():
    try:
        import personas
        return personas.active_persona_id()
    except Exception:
        return ""


def _spoken_persona(persona=""):
    pid = str(persona or "").strip().lower()
    if pid:
        return pid
    active = _active_persona_id()
    return active if active and active != "jarvis" else ""


def remember_spoken(fact, kind="fact"):
    """The 'remember that ...' voice phrase, answered in plain words."""
    entry = remember(fact, kind=kind, partition=SHARED)
    if entry is None:
        return "Nothing to remember."
    if entry.get("duplicate"):
        return "I already remember: %s" % entry["text"]
    return "Remembered: %s" % entry["text"]


def recall_spoken(query="", persona=""):
    """The 'what do you remember about ...' voice phrase."""
    hits = recall(query, persona=_spoken_persona(persona) or None)
    if not hits:
        return ("I do not remember anything about that yet. "
                "Tell me with 'remember that ...'.")
    return "I remember:\n" + "\n".join("- %s" % e["text"] for e in hits)


def forget_spoken(match, persona=""):
    """The 'forget that ...' voice phrase."""
    removed = forget(match, persona=_spoken_persona(persona) or None)
    if not removed:
        return "Nothing matched, so I forgot nothing."
    return "Forgot %d memory item(s)." % removed


# --------------------------------------------------------------------- tools

def learn_remember(fact="", kind="fact", persona=""):
    """Save something in the learning memory — a fact, preference or project about Solo — so Jarvis remembers it in future chats and sessions. kind: 'fact', 'preference' or 'project'. Give a persona name to keep it in that persona's private memory instead of the shared memory."""
    entry = remember(fact, kind=kind,
                     partition=_partition_name(persona) if str(persona or "").strip() else SHARED)
    if entry is None:
        return "Nothing to remember."
    if entry.get("duplicate"):
        return "I already remember: %s" % entry["text"]
    return "Remembered: %s" % entry["text"]


def learn_recall(query="", persona=""):
    """Search the learning memory: what Jarvis has learned about Solo, her picks and her projects, including lessons from her corrections. Empty query lists what is stored. Give a persona name to include that persona's private memory."""
    return recall_spoken(query, persona)


def learn_forget(match="", persona=""):
    """Forget something from the learning memory. Give the words it contains, for example learn_forget('blue mug'). Give a persona name to also search that persona's private memory."""
    if not str(match or "").strip():
        return "Tell me what to forget — the words the memory contains."
    return forget_spoken(match, persona)


def _learn_correction_tool(wrong="", right="", persona=""):
    """Save a correction as a lesson Jarvis will apply from now on: what was wrong and what is right instead. Example: learn_correction('Tuesday', 'Wednesday') after Solo corrects a day. Give a persona name to keep the lesson in that persona's private memory."""
    entry = learn_correction(
        wrong, right,
        partition=_partition_name(persona) if str(persona or "").strip() else SHARED,
        source="tool")
    if entry is None:
        return "Tell me the correction: what was wrong, and what is right instead."
    if entry.get("duplicate"):
        return "I already learned that lesson: %s" % entry["text"]
    return "Lesson learned: %s" % entry["text"]


def learning_memory_status():
    """Report what the learning memory holds: how many facts, projects and lessons, in which partitions, and where the files live."""
    per = counts()
    if not per:
        return ("My learning memory is empty so far. It lives in %s — "
                "tell me 'remember that ...' and I will start learning."
                % memory_dir())
    lines = ["My learning memory lives in %s (plain JSON files, plus a "
             "memory.txt you can open):" % memory_dir()]
    for name, total in per.items():
        entries = _load_partition(name)["entries"]
        lessons = sum(1 for e in entries if e.get("kind") == "lesson")
        label = "shared" if name == SHARED else "private: %s" % name
        lines.append("- %s: %d item(s), %d of them lessons from corrections."
                     % (label, total, lessons))
    return "\n".join(lines)


TOOLS = {
    "learn_remember": learn_remember,
    "learn_recall": learn_recall,
    "learn_forget": learn_forget,
    "learn_correction": _learn_correction_tool,
    "learning_memory_status": learning_memory_status,
}
