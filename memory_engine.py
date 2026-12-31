"""Memory engine: per-persona memories that extract, store and recall.

Solo approved the top picks from the Jarvis brain research
(2026-12-30): the Mem0 pattern — watch conversations, extract the
facts worth keeping, store them, recall them by meaning, scoped per
agent — re-engineered here in original code, under the existing
learning memory (learning_memory.py).

How it fits the house:

- The learning memory stays in charge. It holds Solo's corrections as
  **lessons**, and lessons always win: a fact the engine extracted is
  dropped from prompt recall (and never stored in the first place)
  when a lesson says that wording was corrected away. The engine is
  the wide net; the learning memory is the authority.
- Scopes mirror the learning memory's partitions: one scope per
  persona (named by its id), plus the shared "household" scope every
  persona may see — the same sharing the learning memory already
  does. A persona's facts are never recalled for another persona;
  shared facts are recalled for everyone. The default Jarvis persona
  uses the shared scope, like the learning memory treats it.
- Storage is local files only: ~/.jarvis/memory/engine/<scope>.json
  (the same folder the learning memory uses, in an engine subfolder
  so the two never mix), written indented so Solo can open and read
  them. No service, no account, nothing leaves the machine.
- Extraction is small, honest rules over what Solo says — relations
  ("my daughter is ..."), likes and dislikes, where she lives, what
  she is working on, "remember that ...". No model is asked to guess:
  a sentence either matches a pattern or nothing is stored.
- Recall is by meaning in the small, explainable sense: content-word
  overlap with light stemming and a short synonym table. There is no
  embedding model and no vector database; the doc says so plainly.

Wiring (all in this branch):

- agent.run_turn calls note_conversation() on each user message
  (guarded — a memory problem never breaks a turn), beside the
  learning memory's correction hook.
- learning_memory.memory_summary() appends recall_for_prompt() after
  its facts and lessons, labelled so the brain knows the lessons win.
- Tools: memory_engine_status / memory_engine_recall /
  memory_engine_extract / memory_engine_forget, registered in
  tools.py like every module.

Free and local only. Original implementation.
"""
import json
import os
import re
import threading
from datetime import datetime
from pathlib import Path

import learning_memory

_LOCK = threading.RLock()

SHARED = learning_memory.SHARED
KINDS = ("fact", "preference", "project")

_PROMPT_LIMIT = 8


# ------------------------------------------------------------------- storage

def engine_dir():
    """Where the engine's scope files live (a subfolder of the memory dir)."""
    return learning_memory.memory_dir() / "engine"


def scope_for(persona=""):
    """The storage scope for a persona: its partition, or shared.

    The default Jarvis persona and an unnamed caller use the shared
    household scope — the same choice the learning memory makes.
    """
    name = learning_memory._partition_name(persona)
    if name in ("", "jarvis"):
        return SHARED
    return name


def _scope_path(scope):
    return engine_dir() / (learning_memory._partition_name(scope) + ".json")


def _load_scope(scope):
    name = learning_memory._partition_name(scope)
    try:
        data = json.loads(_scope_path(name).read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("entries"), list):
            return data
    except (OSError, ValueError):
        pass
    return {"scope": name, "entries": []}


def _save_scope(scope, data):
    name = learning_memory._partition_name(scope)
    with _LOCK:
        folder = engine_dir()
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (name + ".json")
        tmp = str(path) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)


def _all_scopes():
    try:
        return sorted(p.stem for p in engine_dir().glob("*.json"))
    except OSError:
        return []


def _next_id(entries):
    return max((int(e.get("id", 0)) for e in entries), default=0) + 1


def _now():
    return datetime.now().replace(microsecond=0).isoformat(timespec="seconds")


def _searched_scopes(persona=""):
    """Scopes a recall looks in, persona first, then shared."""
    names = []
    own = scope_for(persona)
    if own != SHARED:
        names.append(own)
    names.append(SHARED)
    return names


# ---------------------------------------------------------------- extraction

_RELATION = re.compile(
    r"\bmy (daughter|son|wife|husband|mother|mom|father|dad|brother|sister|"
    r"friend|dog|cat|aunt|uncle|grandma|grandmother|grandpa|grandfather) "
    r"is (?:called )?(.+)$", re.IGNORECASE)
_POSSESSIVE = re.compile(r"\bmy ([a-z][a-z ]{1,28}?) is (.+)$", re.IGNORECASE)
_LIVE = re.compile(r"\bi live in (.+)$", re.IGNORECASE)
_LIKE = re.compile(r"\bi (?:really )?(like|love|prefer|enjoy) (.+)$", re.IGNORECASE)
_DISLIKE = re.compile(r"\bi (?:don'?t|do not) (?:really )?(like|want) (.+)$",
                      re.IGNORECASE)
_HATE = re.compile(r"\bi hate (.+)$", re.IGNORECASE)
_PROJECT = re.compile(r"\bi(?:'m| am) (working on|building|making|writing) (.+)$",
                      re.IGNORECASE)
_REMEMBER = re.compile(r"^remember (?:that )?(.+)$", re.IGNORECASE)

_LIKE_VERBS = {"like": "likes", "love": "loves", "prefer": "prefers",
               "enjoy": "enjoys"}


def _clean_value(value):
    text = " ".join(str(value or "").split()).strip().rstrip(".! ")
    if len(text) < 2 or len(text) > 120 or "?" in text or "http" in text:
        return ""
    return text


def _sentence_facts(sentence):
    """(kind, text) pairs one sentence yields — usually zero or one."""
    text = " ".join(str(sentence or "").split()).strip()
    if not text or "?" in text:
        return []
    m = _REMEMBER.match(text)
    if m:
        value = _clean_value(m.group(1))
        return [("fact", value[0].upper() + value[1:] + ".")] if value else []
    m = _RELATION.search(text)
    if m:
        value = _clean_value(m.group(2))
        return [("fact", "Solo's %s is %s." % (m.group(1).lower(), value))] if value else []
    m = _LIVE.search(text)
    if m:
        value = _clean_value(m.group(1))
        return [("fact", "Solo lives in %s." % value)] if value else []
    m = _DISLIKE.search(text)
    if m:
        value = _clean_value(m.group(2))
        return [("preference", "Solo does not %s %s." % (m.group(1).lower(), value))] if value else []
    m = _HATE.search(text)
    if m:
        value = _clean_value(m.group(1))
        return [("preference", "Solo hates %s." % value)] if value else []
    m = _LIKE.search(text)
    if m:
        value = _clean_value(m.group(2))
        verb = _LIKE_VERBS.get(m.group(1).lower(), "likes")
        return [("preference", "Solo %s %s." % (verb, value))] if value else []
    m = _PROJECT.search(text)
    if m:
        value = _clean_value(m.group(2))
        return [("project", "Solo is %s %s." % (m.group(1).lower(), value))] if value else []
    m = _POSSESSIVE.search(text)
    if m:
        value = _clean_value(m.group(2))
        return [("fact", "Solo's %s is %s." % (m.group(1).strip().lower(), value))] if value else []
    return []


def extract_facts(text):
    """Durable facts in a message, as (kind, statement) pairs.

    Conservative by design: questions store nothing, unmatched
    sentences store nothing, and each statement is a plain sentence
    about Solo that she can read back in the scope file.
    """
    out = []
    for sentence in re.split(r"[.!?]+", str(text or "")):
        out.extend(_sentence_facts(sentence))
    return out


# ------------------------------------------------------- corrections win here

def _lessons(persona=""):
    try:
        return [e for e in learning_memory.recall("", persona=persona or None,
                                                  limit=200)
                if e.get("kind") == "lesson"]
    except Exception:
        return []


def corrected_away(text, persona=""):
    """True when a lesson says this wording was corrected away.

    A lesson carries the wrong wording and the right one: a fact that
    still uses the wrong wording (and not the right one) is stale and
    must not be stored or surfaced — the correction wins.
    """
    low = str(text or "").lower()
    for lesson in _lessons(persona):
        wrong = str(lesson.get("wrong") or "").strip().lower()
        right = str(lesson.get("right") or "").strip().lower()
        if wrong and wrong in low and (not right or right not in low):
            return True
    return False


# ---------------------------------------------------------------------- core

def store(text, kind="fact", scope=SHARED, source="conversation"):
    """Store one statement in a scope. Returns the entry, or None.

    Duplicates (same statement, same scope) return the existing entry
    with entry["duplicate"] True instead of storing twice.
    """
    text = " ".join(str(text or "").split()).strip()
    if not text:
        return None
    kind = str(kind or "fact").strip().lower()
    if kind not in KINDS:
        kind = "fact"
    name = learning_memory._partition_name(scope)
    data = _load_scope(name)
    for entry in data["entries"]:
        if entry.get("text", "").lower() == text.lower():
            dup = dict(entry)
            dup["duplicate"] = True
            return dup
    entry = {"id": _next_id(data["entries"]), "text": text, "kind": kind,
             "saved": _now(), "source": str(source or "conversation")}
    data["entries"].append(entry)
    _save_scope(name, data)
    return entry


def extract_and_store(text, persona=""):
    """Extract a message's facts and store them in the persona's scope.

    Facts a lesson has corrected away are skipped — corrections win
    at the door, not just at recall. Returns the entries stored
    (duplicates included, flagged).
    """
    scope = scope_for(persona)
    stored = []
    for kind, statement in extract_facts(text):
        if corrected_away(statement, persona):
            continue
        entry = store(statement, kind=kind, scope=scope, source="conversation")
        if entry is not None:
            stored.append(entry)
    return stored


def note_conversation(user_text, persona=""):
    """The conversation hook: learn the durable facts in one message.

    Called by agent.run_turn beside the learning memory's correction
    hook. With no persona named, the active persona (if any) owns the
    facts; the default Jarvis persona writes to the shared scope.
    Never raises.
    """
    try:
        pid = str(persona or "").strip()
        if not pid:
            try:
                import personas
                pid = personas.active_persona_id()
            except Exception:
                pid = ""
        return extract_and_store(user_text, persona=pid)
    except Exception:
        return []


# -------------------------------------------------------------------- recall

_STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "is", "are",
    "was", "were", "solo", "solos", "my", "her", "his", "their", "what",
    "do", "does", "you", "know", "about", "tell", "me", "it", "that",
    "this", "with", "for", "from", "has", "have", "had", "been",
}
_SYNONYMS = {
    "kid": ("daughter", "son", "child"),
    "child": ("daughter", "son"),
    "children": ("daughter", "son"),
    "movie": ("film",),
    "film": ("movie",),
    "puppy": ("dog",),
    "dog": ("puppy",),
    "twitch": ("stream", "streamer"),
    "stream": ("twitch",),
    "streamer": ("twitch", "stream"),
    "games": ("game",),
    "game": ("games",),
}


def _tokens(text):
    words = re.split(r"[^a-z0-9à-ÿ]+", str(text or "").lower())
    out = set()
    for word in words:
        if len(word) < 3 or word in _STOPWORDS:
            continue
        if len(word) > 4 and word.endswith("s"):
            word = word[:-1]
        out.add(word)
    return out


def _expanded_tokens(text):
    tokens = _tokens(text)
    out = set(tokens)
    for token in tokens:
        out.update(_SYNONYMS.get(token, ()))
    return out


def recall(query="", persona="", limit=10):
    """Facts matching a query, best first, across the searched scopes.

    Matching is content-word overlap (with light stemming and a small
    synonym table) — recall by meaning in the small, explainable
    sense. The persona's own scope is searched first, then shared;
    another persona's scope is never searched. An empty query returns
    the most recent facts. Each hit is tagged with its "scope" and a
    "score" (how many of the query's content words matched).
    """
    wanted = _expanded_tokens(query)
    scored = []
    for name in _searched_scopes(persona):
        for entry in _load_scope(name)["entries"]:
            hit = dict(entry)
            hit["scope"] = name
            if not wanted:
                hit["score"] = 0
                hit["_density"] = 0.0
                scored.append(hit)
                continue
            entry_tokens = _tokens(entry.get("text", ""))
            matched = len(wanted & entry_tokens)
            if matched:
                hit["score"] = matched
                # Density breaks ties: a short, focused fact ("Solo's
                # daughter is Fénix") beats a longer one that merely
                # mentions the word ("Solo's daughter loves drawing").
                hit["_density"] = matched / max(1, len(entry_tokens))
                scored.append(hit)
    if wanted:
        scored.sort(key=lambda e: (-e["score"], -e["_density"],
                                   -int(e.get("id", 0))))
    else:
        scored.sort(key=lambda e: -int(e.get("id", 0)))
    for hit in scored:
        hit.pop("_density", None)
    return scored[:limit]


def recall_for_prompt(persona="", limit=_PROMPT_LIMIT):
    """Prompt-ready block of the most recent engine facts for a persona.

    Facts a lesson has corrected away are left out — the learning
    memory's lessons, which the prompt shows first, always win.
    """
    lines = []
    seen = set()
    for name in _searched_scopes(persona):
        entries = _load_scope(name)["entries"]
        for entry in reversed(entries):
            text = entry.get("text", "")
            if not text or text.lower() in seen:
                continue
            if corrected_away(text, persona):
                continue
            seen.add(text.lower())
            lines.append("- " + text)
            if len(lines) >= limit:
                return "\n".join(lines)
    return "\n".join(lines)


def forget(match, persona=""):
    """Forget engine facts containing match, in the searched scopes."""
    key = str(match or "").strip().lower()
    if not key:
        return 0
    removed = 0
    for name in _searched_scopes(persona):
        data = _load_scope(name)
        keep = [e for e in data["entries"]
                if key not in e.get("text", "").lower()]
        if len(keep) != len(data["entries"]):
            removed += len(data["entries"]) - len(keep)
            data["entries"] = keep
            _save_scope(name, data)
    return removed


def counts():
    """{scope: entry count} for every engine scope on disk."""
    return {name: len(_load_scope(name)["entries"]) for name in _all_scopes()}


# --------------------------------------------------------------------- tools

def memory_engine_status():
    """Report the memory engine: how many extracted facts it holds, in which per-persona scopes, and where the files live. The learning memory's lessons stay in charge — this engine is the wide net under it."""
    per = counts()
    if not per:
        return ("My memory engine has not picked up any facts yet. It listens "
                "to what Solo says, keeps durable facts per persona under %s, "
                "and the learning memory's lessons always win over it."
                % engine_dir())
    lines = ["Memory engine facts live in %s (plain JSON, one file per scope):"
             % engine_dir()]
    for name, total in per.items():
        label = "shared (household)" if name == SHARED else "private: %s" % name
        lines.append("- %s: %d fact(s)." % (label, total))
    lines.append("The learning memory's lessons from corrections always win "
                 "over anything the engine extracted.")
    return "\n".join(lines)


def memory_engine_recall(query="", persona=""):
    """Search the memory engine's extracted facts by meaning — what Jarvis picked up from conversation, per persona. Give a persona name to search that persona's private scope plus the shared one."""
    hits = recall(query, persona=persona)
    if not hits:
        return ("The memory engine has nothing about that yet. It learns "
                "facts from what Solo says in conversation.")
    return "Memory engine remembers:\n" + "\n".join(
        "- %s" % e["text"] for e in hits)


def memory_engine_extract(text="", persona=""):
    """Run the memory engine over a message right now: extract its durable facts (relations, likes, where Solo lives, her projects) and store them in the named persona's scope, or the shared scope. Facts a correction already ruled out are skipped."""
    stored = [e for e in extract_and_store(text, persona=persona)
              if not e.get("duplicate")]
    if not stored:
        return ("Nothing durable to store in that — either no fact pattern "
                "matched, it was already known, or a lesson from a "
                "correction rules it out.")
    return "Stored %d fact(s): %s" % (
        len(stored), "; ".join(e["text"] for e in stored))


def memory_engine_forget(match="", persona=""):
    """Forget facts the memory engine extracted. Give the words the fact contains. Give a persona name to also search that persona's private scope."""
    if not str(match or "").strip():
        return "Tell me what to forget — the words the fact contains."
    removed = forget(match, persona=persona)
    if not removed:
        return "Nothing matched, so the memory engine forgot nothing."
    return "Memory engine forgot %d fact(s)." % removed


TOOLS = {
    "memory_engine_status": memory_engine_status,
    "memory_engine_recall": memory_engine_recall,
    "memory_engine_extract": memory_engine_extract,
    "memory_engine_forget": memory_engine_forget,
}
