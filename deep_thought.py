"""Deep Thought: a slower, more careful way for Jarvis's brains to answer.

Everyday questions keep the normal quick single-pass path. Deep Thought is
a MODE — turned on with deep_thought_mode, set per brain, or triggered by
asking a brain to "think deep" — and when it is on, the brain works through
a short structured pass before it answers:

  1. PLAN  — break the question into steps (no answering yet).
  2. DRAFT — write a draft answer that follows the plan.
  3. CHECK — re-read the draft hunting for mistakes, missed parts and
             unclear steps; answer "OK" or list the fixes needed.
  4. FINAL — if fixes were listed, one last pass applies them; if the
             check said OK, the draft stands as the answer.

Free and local by construction: every pass runs through the brains' own
existing chat transports (brain.chat / lilbear_brain.chat — Ollama, the
built-in model file, or the free online fallback those already use). No
new service, no API key, nothing that costs money. The cost is time and
computer effort — up to four model calls instead of one — which is exactly
why it is a mode and not the default.

Original implementation. Settings live in ~/.jarvis/deep_thought.json
(env override: JARVIS_DEEP_THOUGHT): a global on/off plus optional
per-brain overrides, so for example Lilbear can think deep by default
while Jarvis stays quick.
"""
import json
import os
import re
import threading
from pathlib import Path

_LOCK = threading.RLock()

TRIGGERS = (
    "think deep", "deep thought", "think hard", "think carefully",
    "think it through", "think step by step", "really think",
    "take your time and think", "use deep thought",
)

# --------------------------------------------------------------------- state

def state_path():
    override = (os.environ.get("JARVIS_DEEP_THOUGHT") or "").strip()
    if override:
        return override
    return str(Path.home() / ".jarvis" / "deep_thought.json")


def _load_state():
    try:
        with open(state_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {}


def _save_state(data):
    with _LOCK:
        path = state_path()
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)


def set_mode(on, brain_name=""):
    """Set Deep Thought on/off globally, or for one brain when named."""
    data = _load_state()
    if brain_name:
        brains = data.get("brains") or {}
        brains[str(brain_name).strip().lower()] = bool(on)
        data["brains"] = brains
    else:
        data["mode"] = "on" if on else "off"
    _save_state(data)
    return deep_enabled_for(brain_name) if brain_name else _global_enabled()


def _global_enabled():
    return str(_load_state().get("mode", "off")).strip().lower() == "on"


def deep_enabled_for(brain_name=""):
    """True when Deep Thought is on for a brain: its own setting wins,
    otherwise the global mode, otherwise off."""
    data = _load_state()
    if brain_name:
        brains = data.get("brains") or {}
        key = str(brain_name).strip().lower()
        if key in brains:
            return bool(brains[key])
    return str(data.get("mode", "off")).strip().lower() == "on"


# ------------------------------------------------------------------ triggers

_TRIGGER_RE = re.compile(
    r"^(?:hey\s+)?(?:jarvis|lilbear|lil\s*bear)?[,\s]*"
    r"(?:please\s+)?(?:" + "|".join(re.escape(t) for t in TRIGGERS) +
    r")\b[\s:,\-—–]*",
    re.IGNORECASE)


def wants_deep_thought(text):
    """True when the speaker explicitly asks a brain to think deep."""
    low = str(text or "").lower()
    return any(trigger in low for trigger in TRIGGERS)


def strip_trigger(text):
    """Remove a leading 'think deep'-style trigger, leaving the question."""
    cleaned = _TRIGGER_RE.sub("", str(text or "").strip(), count=1).strip()
    return cleaned or str(text or "").strip()


# -------------------------------------------------------------------- engine

def _say_text(raw):
    """Extract the spoken text from a brain reply (JSON envelope or plain)."""
    try:
        import brain
        parsed = brain.parse_reply(str(raw or ""))
        say = str(parsed.get("say") or "").strip()
        if say:
            return say
    except Exception:
        pass
    return str(raw or "").strip()


def _ask(chat_fn, system_text, user_text):
    messages = [{"role": "system", "content": system_text},
                {"role": "user", "content": user_text}]
    return _say_text(chat_fn(messages))


def deep_think(question, chat_fn, system_text):
    """Run the Deep Thought pass for one question through one brain.

    chat_fn is a brain transport (brain.chat or lilbear_brain.chat) and
    system_text that brain's system prompt, so the thinking happens in the
    brain's own voice, on its own engines. Returns a dict with every stage
    kept: plan, draft, check, answer, and how many model calls it took.
    Never raises: a stage that comes back empty simply passes its input
    forward, and the final answer falls back to the draft.
    """
    q = str(question or "").strip()
    stages = {"plan": "", "draft": "", "check": "", "answer": "", "calls": 0}
    if not q:
        stages["answer"] = "Ask me a question and I will think it through properly."
        return stages

    stages["plan"] = _ask(
        chat_fn, system_text,
        "Before answering, make a short plan. Break this question into the "
        "steps needed to answer it well. Reply with the plan only, as a "
        "short numbered list. Do not answer the question yet.\n\n"
        f"Question: {q}")
    stages["calls"] += 1

    stages["draft"] = _ask(
        chat_fn, system_text,
        "Here is a question and a plan for answering it. Follow the plan "
        "and write a clear draft answer.\n\n"
        f"Question: {q}\n\nPlan:\n{stages['plan'] or '(no plan — answer directly)'}")
    stages["calls"] += 1
    if not stages["draft"]:
        stages["answer"] = stages["draft"]
        return stages

    stages["check"] = _ask(
        chat_fn, system_text,
        "Here is a draft answer to a question. Check it carefully for "
        "mistakes: wrong facts, bad maths, missed parts of the question, "
        "unclear steps. If it is correct and complete, reply with exactly: "
        "OK. Otherwise reply with a short list of the fixes needed. Do not "
        "rewrite the answer.\n\n"
        f"Question: {q}\n\nDraft:\n{stages['draft']}")
    stages["calls"] += 1

    check = stages["check"].strip()
    if not check or check.rstrip(".!").strip().upper() == "OK":
        stages["answer"] = stages["draft"]
        return stages

    final = _ask(
        chat_fn, system_text,
        "Here is a draft answer and a list of fixes from a careful check. "
        "Write the final answer with every fix applied. Answer the question "
        "directly and clearly.\n\n"
        f"Question: {q}\n\nDraft:\n{stages['draft']}\n\nFixes to apply:\n{check}")
    stages["calls"] += 1
    stages["answer"] = final or stages["draft"]
    return stages


def _resolve_brain(brain_name=""):
    """(name, chat_fn, system_text) for 'jarvis', 'lilbear', or the active brain."""
    name = str(brain_name or "").strip().lower()
    if name in ("lilbear", "lil bear", "lil-bear", "bear", "studio", "second"):
        name = "lilbear"
    elif name in ("jarvis", "first", "main"):
        name = "jarvis"
    if not name:
        import lilbear_brain
        name = lilbear_brain.active_brain()
    if name == "lilbear":
        import lilbear_brain
        return "lilbear", lilbear_brain.chat, lilbear_brain.system_prompt()
    import brain
    return "jarvis", brain.chat, brain.system_prompt()


# --------------------------------------------------------------------- tools

def ask_deep(question="", brain=""):
    """Ask a brain a question in Deep Thought mode: it plans, drafts, checks its own work for mistakes, then answers. Slower and more careful than a normal ask — best for hard questions, plans, maths and decisions. Brain: 'jarvis', 'lilbear', or empty for the active brain."""
    q = strip_trigger(str(question or "").strip())
    if not q:
        return ("Deep Thought is ready. Ask me something worth thinking "
                "through — a hard question, a plan, a decision — and I will "
                "plan it, draft it, check my own work, then answer.")
    name, chat_fn, system_text = _resolve_brain(brain)
    result = deep_think(q, chat_fn, system_text)
    label = "Lilbear" if name == "lilbear" else "Jarvis"
    return f"{label} (deep thought): {result['answer']}"


def deep_thought_mode(mode="", brain=""):
    """Get or set Deep Thought mode: mode 'on', 'off', or empty to hear the current setting. Give a brain ('jarvis' or 'lilbear') to set it for that brain only; without one it sets the mode for every brain."""
    target = str(brain or "").strip().lower()
    if target in ("lilbear", "lil bear", "lil-bear", "bear", "studio", "second"):
        target = "lilbear"
    elif target in ("jarvis", "first", "main"):
        target = "jarvis"
    wanted = str(mode or "").strip().lower()
    if wanted in ("on", "true", "yes", "enable", "enabled"):
        set_mode(True, target)
    elif wanted in ("off", "false", "no", "disable", "disabled"):
        set_mode(False, target)
    elif wanted:
        return ("Deep Thought mode takes 'on' or 'off'. It is currently "
                + ("ON" if deep_enabled_for(target) else "OFF")
                + (f" for {target}." if target else "."))
    state = "ON" if deep_enabled_for(target) else "OFF"
    who = f" for {target}" if target else ""
    return (f"Deep Thought is {state}{who}. When it is on, a brain plans, "
            "drafts and checks its own answer before speaking — slower and "
            "more careful. Everyday questions stay on the quick path when "
            "it is off, and any question can still say 'think deep' to use "
            "it once.")


TOOLS = {
    "ask_deep": ask_deep,
    "deep_thought_mode": deep_thought_mode,
}
