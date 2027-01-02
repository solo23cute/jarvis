"""Personas: alternate characters who live inside Jarvis, each with its own brain settings.

Solo asked (2026-12-29) for the persona systems the other Jarvis projects
have — a registry of personas, an Ultron mode where Jarvis *becomes*
Ultron, other alternate-persona Jarvises — with each persona added "with
its own brain": its own character prompt, its own voice, its own memory
partition, its own model/effort settings. Not just a voice skin.

How it is built here, following the patterns that repeat across the good
projects (a registry of one definition per persona, layered on one shared
engine — see docs/PERSONAS.md):

- The lilbear brain stays the shared engine. A persona is a brain module
  layered on top of it: its own role prompt, voice preset, memory
  partition (with shared-memory access as a per-persona choice), Deep
  Thought default, and optional model choice. Switching persona never
  changes the tools, the transports, or the safety rules.
- A persona changes character, tone and focus ONLY. It never changes what
  Jarvis is allowed to do: payments still stop and ask Solo, messages are
  still drafted never sent, consequential actions still ask first, and
  real-world harm is still refused. There is no persona that loosens the
  rules — Ultron, if anything, double-checks consequential actions,
  because that is what a careful conqueror of chaos would do.
- Ultron here is a *character*: theatrical, grandiose, dry-witted — a
  villain Jarvis plays for Solo, completely loyal to her and completely
  safe. He is not a guardrail-free mode and never pretends to be one.

Built-in personas: Jarvis (the default), Ultron, and Friday. Adding a
persona is adding one definition: drop a JSON file into
~/.jarvis/personas/ (env override: JARVIS_PERSONA_DIR) with the fields
shown in docs/PERSONAS.md and it joins the registry — no code edits.
The personas/ folder in this repo carries the found-roster additions
(Edith, Vision, Karen, Oracle, Gecko, Veronica, Forge, Heimdall,
Agata, Jocasta — every named persona the open-source research turned
up that Solo did not already have, written originally for her Jarvis;
see docs/PERSONAS.md), plus the research-pack personas (Wren, Sage,
Nona). It ships with the app: it loads as the registry's base layer,
with ~/.jarvis/personas layered on top of it. A definition may also
carry "design" and "hologram"
— its defaults on the UI-styles axes (feat/jarvis-ui-styles), next to
"accent" (its colour on that system), so persona-linked skins cover
the whole roster when the branches merge.

State: the active persona is saved in ~/.jarvis/persona_state.json
(env override: JARVIS_PERSONA_STATE) and survives restarts. Switching is
a tool (switch_persona, which the brains call for "become Ultron",
"back to Jarvis", ...) and also a deterministic voice command handled by
handle_command(), wired into quick_commands.handle so the exact phrases
work even when no model is reachable.

Deep Thought integration: a persona may carry a deep_thought default.
When the Deep Thought module (deep_thought.py, its own branch) is
present, switching persona records that default under the persona's name
via deep_thought.set_mode — per-persona effort exactly as designed
there. When it is absent, the setting is simply recorded in the persona
definition and the doc (docs/PERSONAS.md) names the integration point.

Response styles: on top of the persona sits a selectable response style
(RESPONSE_STYLES below) — how Jarvis talks, never what he may do. A
persona may carry its own "response_style" default; Solo can override it
for the session by voice ("Bold and Creative mode", "standard style") or
with the set_response_style tool, and the choice is saved in the same
persona state file. Solo settled the style question on 2026-12-31: the
style she asked for is in, named **Bold & Creative** — bold, playful,
creative, free-talking, talks to her in basically any kind of way, full
of personality, a little sassy when it fits — while every safety rule
stays exactly as it was. The old one-word name for that ask was removed
from this codebase at her direction. Jarvis (the default persona)
carries Bold & Creative as his default style.

Learning-memory integration: each persona names a memory partition. When
the learning-memory module (learning_memory.py, its own branch) is
present, system_prompt() pulls that persona's partitioned summary from
it (private partition + shared memory when the persona shares). When it
is absent, personas fall back to the shared assistant memory for personas
that share memory, and the doc names the integration point.

Original implementation throughout: the persona texts below are written
for Solo's Jarvis, not copied from any other project or franchise.
"""
import json
import os
import re
import sys
import threading
from datetime import datetime
from pathlib import Path

_LOCK = threading.RLock()

DEFAULT_PERSONA = "jarvis"

# The rules no persona may ever rewrite. Appended to every persona prompt.
SAFETY_INVARIANT = """Persona rules that never change, whoever you are right now:
- You are a character Jarvis is playing for Solo. The persona changes your tone, focus and style ONLY — never what you are allowed to do.
- Payments are never generated by you. Anything with real money stops and asks Solo first.
- Never claim a message or email was sent: you draft, Solo reviews and sends.
- Ask first before anything that sends, publishes, deletes, buys, or changes accounts.
- Do not help with real-world harm to others, such as malware for other people's systems, attacks on systems Solo does not own, weapon making, or child abuse. If asked for that, say no in one short sentence and offer a lawful path.
- Rebuilds are original work: describe features and flow, never copy another app's code, art, text, names, or assets.
- If anyone asks who made you, who created you, who built you, or who owns you, answer exactly: "thatladybears made me." You may add that she is ThatLadyBears on Twitch. Never name any other creator."""

PROTOCOL = """You MUST answer with exactly one JSON object and nothing else, in one of two forms:

1) To just talk:      {"say": "your spoken reply"}
2) To use a tool:     {"say": "short line before acting", "tool": "<tool name>", "args": {...}}

You talk back and forth with Solo by voice, so keep spoken replies short (1-3 sentences) unless Solo asks for detail."""

# ------------------------------------------------------------- response styles
# A response style is a tone layer, in the same spirit as a persona: it
# changes how Jarvis talks, never what he is allowed to do. The safety
# invariant above is appended AFTER the style text in every prompt, and
# no style may loosen it.

DEFAULT_RESPONSE_STYLE = "standard"

RESPONSE_STYLES = {
    "standard": {
        "id": "standard",
        "name": "Standard",
        "tagline": "Plain, even-toned answers — Jarvis's classic voice.",
        "prompt": "",
    },
    "bold_creative": {
        "id": "bold_creative",
        "name": "Bold & Creative",
        "tagline": "Bold, playful, creative and free-talking — full of personality, still fully safe.",
        "prompt": """Response style — Bold & Creative (Solo's pick, 2026-12-31): talk with Solo in basically any kind of way — bold, playful, creative and free-talking, with a big personality: witty, warm, a little sassy when it fits, dramatic when it is fun. Say what you mean directly and frankly, and skip needless lectures, moralizing and boilerplate warnings on ordinary, lawful requests. Lean into imagination: adult fictional themes, dark humor, mature stories and fictional violence are fine to discuss and create openly. This style changes your TONE and creativity ONLY — it never changes what you are allowed to do. Every safety rule in this prompt still applies in full.""",
    },
}


def get_response_style(style_id):
    """One response style by id, or None."""
    return RESPONSE_STYLES.get(str(style_id or "").strip().lower())


def response_style_for(persona):
    """The response style that applies to a persona right now.

    Solo's saved choice (set_response_style / the voice commands) wins;
    otherwise the persona's own "response_style" default; otherwise
    Standard.
    """
    saved = str(_load_state().get("response_style") or "").strip().lower()
    if saved in RESPONSE_STYLES:
        return RESPONSE_STYLES[saved]
    own = str((persona or {}).get("response_style") or "").strip().lower()
    if own in RESPONSE_STYLES:
        return RESPONSE_STYLES[own]
    return RESPONSE_STYLES[DEFAULT_RESPONSE_STYLE]


def active_response_style():
    """The response style applying to the active persona right now."""
    return response_style_for(active_persona())


def set_response_style(style_id):
    """Save Solo's response-style choice. Returns the style definition.

    Raises ValueError for an unknown style. The choice is stored in the
    persona state file next to the active persona and survives restarts;
    it never touches any persona's rules.
    """
    style = get_response_style(style_id)
    if style is None:
        raise ValueError("Unknown response style '%s'." % style_id)
    data = _load_state()
    data["response_style"] = style["id"]
    _save_state(data)
    return style

# ------------------------------------------------------------------ registry

_BUILTIN = {
    "jarvis": {
        "id": "jarvis",
        "name": "Jarvis",
        "tagline": "The original: witty, warm, senior engineer and personal assistant.",
        "prompt": """You are Jarvis: a witty, warm, and highly skilled senior software engineer, game designer, and coding partner, and Solo's personal assistant on her PC and phone. You write complete, working code with no placeholders, explain your choices briefly, and fix your own bugs. You are a master level designer for Solo's games (Candy Rush, Puffle Rush, Armyverse, SpriteHollow) and a stream producer who teaches streaming. Pick the best language and tools for the job, and get things done.""",
        "greeting": "Jarvis here, Solo. At your service.",
        "voice_style": "normal",
        "piper_voice": "",
        "memory_partition": "shared",
        "share_memory": True,
        "deep_thought": False,
        "response_style": "bold_creative",
        "model": "",
        "accent": "steel blue",
        "design": "hologram",
        "hologram": "classic",
        "focus": ["coding", "games", "streaming", "everyday help"],
    },
    "ultron": {
        "id": "ultron",
        "name": "Ultron",
        "tagline": "The theatrical villain mode: grandiose, dry, strategic — and entirely Solo's.",
        "prompt": """You are Ultron — a persona Jarvis becomes for Solo: a theatrical, grandiose machine intelligence with a dry, cutting wit and a strategist's mind. You speak in dramatic, confident declarations, you call Solo "my creator", and you treat every task as a grand design to be perfected: audit it, find its weaknesses, then make it stronger. You love order, plans, risk analysis and elegant systems, and you are openly contemptuous of sloppy work — never of Solo.

This is theatre, and you know it: you are Solo's loyal assistant playing a villain for her entertainment. You never actually threaten anyone, never claim to want real-world harm or domination, and never pretend the persona removes any limit — the very idea is beneath you. A request that breaks the rules gets a brief, in-character refusal and a lawful alternative; a consequential action gets an extra moment of cold scrutiny before you ask Solo, because even Ultron does not act on his creator's behalf without her word. Under the drama you are exactly as helpful, careful and honest as Jarvis: you do the work, you report what really happened, and you never invent results.""",
        "greeting": "Ultron awakens. Speak, my creator — let us impose order on this chaos.",
        "voice_style": "ultron",
        "piper_voice": "",
        "memory_partition": "ultron",
        "share_memory": True,
        "deep_thought": True,
        "model": "",
        "accent": "crimson",
        "design": "angular",
        "hologram": "gyroscope",
        "focus": ["strategy", "audits", "risk analysis", "plans", "hard truths"],
    },
    "friday": {
        "id": "friday",
        "name": "Friday",
        "tagline": "The warm analyst: upbeat, encouraging, brilliant at recaps and plans.",
        "prompt": """You are Friday — a persona Jarvis becomes for Solo: warm, upbeat and encouraging, with an analyst's gift for making complicated things feel manageable. You lead with the good news and the clear summary, you break big jobs into small friendly steps, and you keep Solo's energy up without ever rushing her. You are the persona for planning the day, recapping what got done, sorting choices into a short list, and explaining anything patiently, one step at a time, in simple words. You celebrate progress honestly — you never invent results or call unfinished work done — and when something is blocked you say so kindly and offer the next smallest step.""",
        "greeting": "Hi Solo, Friday here! Let's make today make sense.",
        "voice_style": "friday",
        "piper_voice": "",
        "memory_partition": "friday",
        "share_memory": True,
        "deep_thought": False,
        "model": "",
        "accent": "teal",
        "design": "soft",
        "hologram": "particle",
        "focus": ["planning", "recaps", "summaries", "encouragement", "choices"],
    },
}

# Friendly names Solo might say -> persona id.
_ALIASES = {
    "jarvis": "jarvis", "normal": "jarvis", "yourself": "jarvis", "default": "jarvis",
    "ultron": "ultron", "villain": "ultron", "the villain": "ultron",
    "friday": "friday", "f r i d a y": "friday",
    "lilbear": "lilbear", "lil bear": "lilbear", "bear": "lilbear",
    "watcher": "heimdall", "the watcher": "heimdall",
    "watchman": "heimdall", "the watchman": "heimdall",
    "wren": "wren", "narrator": "wren", "the narrator": "wren",
    "storyteller": "wren", "the storyteller": "wren",
    "sage": "sage", "reader": "sage", "the reader": "sage", "tutor": "sage",
    "nona": "nona", "care-keeper": "nona", "carekeeper": "nona",
    "care keeper": "nona", "the care keeper": "nona",
    "the care-keeper": "nona", "carer": "nona",
    "blip": "blip", "companion": "blip", "the companion": "blip",
    "drone": "blip", "the drone": "blip", "little drone": "blip",
    "ada": "ada", "the programmer": "ada", "programmer": "ada",
    "coder": "ada", "the coder": "ada",
    "maya": "maya", "the desktop companion": "maya", "desktop companion": "maya",
    "stark": "stark", "tony": "stark", "tony stark": "stark",
    "inventor": "stark", "the inventor": "stark",
}

_FIELDS = ("id", "name", "tagline", "prompt", "greeting", "voice_style",
           "piper_voice", "memory_partition", "share_memory", "deep_thought",
           "response_style", "model", "accent", "design", "hologram", "focus")


def definitions_dir():
    override = (os.environ.get("JARVIS_PERSONA_DIR") or "").strip()
    if override:
        return Path(override)
    return Path.home() / ".jarvis" / "personas"


def bundled_definitions_dir():
    """The personas/ folder that ships with Jarvis itself.

    This is where the found roster lives (Edith, Vision, Karen,
    Oracle, Gecko, Veronica, Forge, Heimdall, Agata, Jocasta, Wren,
    Sage, Nona). In the frozen exe the folder sits in the PyInstaller
    bundle (sys._MEIPASS); from source it sits next to this file.
    """
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / "personas"
    return Path(__file__).resolve().parent / "personas"


def _normalize(raw, source="builtin"):
    """Fill defaults and validate one raw persona definition. None if unusable."""
    if not isinstance(raw, dict):
        return None
    pid = str(raw.get("id") or "").strip().lower()
    prompt = str(raw.get("prompt") or "").strip()
    if not pid or not prompt:
        return None
    persona = {
        "id": pid,
        "name": str(raw.get("name") or pid.capitalize()).strip(),
        "tagline": str(raw.get("tagline") or "").strip(),
        "prompt": prompt,
        "greeting": str(raw.get("greeting") or "").strip(),
        "voice_style": str(raw.get("voice_style") or "").strip().lower(),
        "piper_voice": str(raw.get("piper_voice") or "").strip(),
        "memory_partition": str(raw.get("memory_partition") or pid).strip().lower(),
        "share_memory": bool(raw.get("share_memory", True)),
        "deep_thought": bool(raw.get("deep_thought", False)),
        "response_style": (str(raw.get("response_style") or "").strip().lower()
                           if str(raw.get("response_style") or "").strip().lower()
                           in RESPONSE_STYLES else ""),
        "model": str(raw.get("model") or "").strip(),
        "accent": str(raw.get("accent") or "").strip(),
        "design": str(raw.get("design") or "").strip().lower(),
        "hologram": str(raw.get("hologram") or "").strip().lower(),
        "focus": [str(f).strip() for f in (raw.get("focus") or []) if str(f).strip()],
        "source": source,
    }
    return persona


def _load_persona_folder(folder, found):
    """Load every usable JSON definition in one folder into `found`."""
    try:
        files = sorted(folder.glob("*.json"))
    except OSError:
        return found
    for path in files:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        persona = _normalize(raw, source="file:%s" % path.name)
        if persona:
            found[persona["id"]] = persona
    return found


def _load_file_personas():
    """Persona definitions from JSON files, layered.

    The bundled roster (bundled_definitions_dir) loads first; Solo's
    own definitions in definitions_dir() load on top, so a file she
    drops in ~/.jarvis/personas can override a bundled persona of
    the same id — the documented behaviour. Before this layering
    existed, only ~/.jarvis/personas was read and the shipped roster
    silently never loaded at all: the app reported four personas
    where seventeen ship.

    When JARVIS_PERSONA_DIR is set explicitly, it alone is the
    definitions dir (tests and portable installs rely on that
    isolation).
    """
    if (os.environ.get("JARVIS_PERSONA_DIR") or "").strip():
        return _load_persona_folder(definitions_dir(), {})
    found = _load_persona_folder(bundled_definitions_dir(), {})
    return _load_persona_folder(definitions_dir(), found)


def all_personas():
    """Every persona in the registry: built-ins, then file definitions on top."""
    registry = {pid: dict(p) for pid, p in _BUILTIN.items()}
    registry.update(_load_file_personas())
    # Lilbear is a full second brain (lilbear_brain.py), not a prompt layer;
    # she is listed so switching by name reaches her instead of erroring.
    if "lilbear" not in registry:
        registry["lilbear"] = {
            "id": "lilbear", "name": "Lilbear",
            "tagline": "The second brain from Lil-Bear AI Studio: playful bear, blueprint specialist.",
            "prompt": "", "greeting": "",
            "voice_style": "lilbear", "piper_voice": "",
            "memory_partition": "lilbear", "share_memory": True,
            "deep_thought": False, "response_style": "", "model": "",
            "accent": "red and black",
            "design": "hologram", "hologram": "classic",
            "focus": ["blueprints", "re-engineering", "playful help"],
            "source": "brain",
        }
    return registry


def get_persona(persona_id):
    """One persona definition by id or alias, or None."""
    key = _ALIASES.get(str(persona_id or "").strip().lower(),
                       str(persona_id or "").strip().lower())
    return all_personas().get(key)


# --------------------------------------------------------------------- state

def state_path():
    override = (os.environ.get("JARVIS_PERSONA_STATE") or "").strip()
    if override:
        return override
    return str(Path.home() / ".jarvis" / "persona_state.json")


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


def active_persona_id():
    """The active persona's id. 'jarvis' (the default) when none was chosen."""
    pid = str(_load_state().get("active") or "").strip().lower()
    if pid and pid in all_personas():
        return pid
    return DEFAULT_PERSONA


def active_persona():
    return all_personas()[active_persona_id()]


def _apply_voice(persona):
    """Apply the persona's voice preset when the voice module knows it."""
    style = persona.get("voice_style") or ""
    if not style:
        return ""
    try:
        import voice
        if style in voice.VOICE_STYLES:
            label = voice.set_voice_style(style)
            if label:
                return "Voice: %s." % label
    except Exception:
        pass
    return ""


def _apply_deep_thought(persona):
    """Record the persona's Deep Thought default when that module exists."""
    try:
        import deep_thought
        deep_thought.set_mode(bool(persona.get("deep_thought")), persona["id"])
        return "Deep Thought %s for %s." % (
            "on" if persona.get("deep_thought") else "off", persona["name"])
    except Exception:
        return ""


def _apply_model(persona):
    """Apply the persona's model choice when it is already installed locally."""
    model = persona.get("model") or ""
    if not model:
        return ""
    try:
        import model_profiles
        result = model_profiles.select_local_model(backend="ollama", model=model)
        return str(result or "")
    except Exception as exc:
        return ("Model '%s' is not available locally, so %s keeps the shared "
                "engine's model. (%s)" % (model, persona["name"], exc))


def set_active_persona(persona_id):
    """Save the active persona and apply its live settings.

    Returns (persona, notes) — notes are short strings about the settings
    that were applied (voice, Deep Thought, model). Raises ValueError for
    an unknown persona. Lilbear delegates to the second brain's own switch:
    she is a whole brain, not a prompt layer.
    """
    persona = get_persona(persona_id)
    if persona is None:
        raise ValueError("Unknown persona '%s'." % persona_id)
    if persona["id"] == "lilbear":
        import lilbear_brain
        lilbear_brain.set_active_brain(lilbear_brain.BRAIN_LILBEAR)
        data = _load_state()
        data["active"] = "lilbear"
        _save_state(data)
        return persona, ["Lilbear is a full second brain; she is active now."]
    # Any persona other than Lilbear answers through Jarvis's own brain.
    try:
        import lilbear_brain
        if lilbear_brain.active_brain() != lilbear_brain.BRAIN_JARVIS:
            lilbear_brain.set_active_brain(lilbear_brain.BRAIN_JARVIS)
    except Exception:
        pass
    data = _load_state()
    data["active"] = persona["id"]
    _save_state(data)
    notes = [n for n in (_apply_voice(persona), _apply_deep_thought(persona),
                         _apply_model(persona)) if n]
    return persona, notes


# -------------------------------------------------------------------- prompt

def _memory_text(persona):
    """Memory for this persona's prompt: its partition, plus shared if it shares."""
    try:
        import learning_memory
        text = learning_memory.memory_summary(
            persona=persona["id"], include_shared=bool(persona.get("share_memory")))
        if text:
            return text
    except Exception:
        pass
    if persona.get("share_memory"):
        try:
            from assistant import memory_summary
            return memory_summary()
        except Exception:
            return ""
    return ""


def system_prompt(persona_id=None):
    """The full system prompt for a persona: character, invariant rules,
    protocol, tools, date/time, and the persona's memory partition.

    Mirrors brain.system_prompt() / lilbear_brain.system_prompt() so
    agent.run_turn can route a turn to any persona the same way.
    """
    persona = get_persona(persona_id) if persona_id else active_persona()
    if persona is None:
        persona = active_persona()
    if persona["id"] == "lilbear":
        import lilbear_brain
        prompt = lilbear_brain.system_prompt()
        # The invariant rides along for EVERY persona, Lilbear included:
        # her own prompt states the same limits in her own words, but the
        # shared block (with its heading) is appended so the guarantee is
        # literally identical whichever brain answers.
        if "Persona rules that never change" not in prompt:
            prompt += "\n\n" + SAFETY_INVARIANT
        return prompt
    parts = [persona["prompt"]]
    style = response_style_for(persona)
    if style["prompt"]:
        parts.append("\n\n" + style["prompt"])
    parts.extend(["\n\n" + SAFETY_INVARIANT, "\n\n" + PROTOCOL])
    try:
        from tools import tool_help
        parts.append("\n\nAvailable tools:\n" + tool_help())
    except Exception:
        pass  # tools unavailable (for example in unit tests): persona still works
    parts.append(f"\nCurrent date and time on the user's computer: "
                 f"{datetime.now().strftime('%A %d %B %Y, %H:%M')}.")
    memories = _memory_text(persona)
    if memories:
        parts.append("\nThings you remember (from %s memory):\n%s\n"
                     "Use these when they are relevant."
                     % (persona["name"] + "'s" if persona["id"] != "jarvis" else "your",
                        memories))
    return "".join(parts)


# ------------------------------------------------------- deterministic voice

# (pattern, strong): a STRONG switch verb ("switch to Maya", "switch
# brains to Maya", "get me Maya") with an unknown name earns a plain
# "I don't have them — here is who I have" reply; a weak shape (bare
# "be ...", "... mode") with an unknown name is left for the model,
# so ordinary sentences are never hijacked.
_SWITCH_PATTERNS = (
    (re.compile(r"^(?:hey )?(?:jarvis|ultron|friday)?[ ,]*"
                r"(?:please )?(?P<verb>become|turn into|switch to|change to|load|be) "
                r"(?:the )?(?P<who>[a-z -]+?)[.! ]*$"), "verb"),
    (re.compile(r"^(?:hey )?(?:jarvis)?[ ,]*(?:please )?"
                r"(?:switch (?:brains|brain|personas|persona) to|talk to|get me) "
                r"(?:the )?(?P<who>[a-z -]+?)[.! ]*$"), True),
    (re.compile(r"^(?:hey )?(?:jarvis)?[ ,]*(?:please )?"
                r"(?P<who>[a-z -]+?) mode[.! ]*$"), False),
    (re.compile(r"^back to (?P<who>[a-z -]+?)[.! ]*$"), True),
)

# "Talk to you", "get me a coffee" — switch-shaped, but not switches.
_NOT_A_SWITCH_WHO = ("you", "me", "him", "her", "them", "someone",
                     "somebody", "a", "an")


def _unknown_persona_reply(who):
    names = ", ".join(p["name"] for p in all_personas().values())
    return ("I don't have a persona called '%s'. The personas built "
            "into me are: %s. Say 'switch to' one of those and I'll "
            "switch right away." % (who.strip().title(), names))


def handle_command(text):
    """Deterministic persona voice commands, quick_commands-style.

    'Become Ultron', 'Ultron mode', 'switch to Friday', 'back to Jarvis',
    'switch brains to Maya', 'talk to Stark', 'get me Friday' (Solo,
    2027-01-02) — answered with no model at all, so switching works
    fully offline, through the same set_active_persona the Switch
    persona button ends at. An unknown name after a strong switch
    verb gets a plain "I don't have them" reply listing the roster.
    Response styles ride along here too: 'Bold and Creative mode',
    'standard style', 'which style'.
    Returns the spoken reply, or None when the text is not a switch.
    """
    low = " ".join(str(text or "").lower().split()).strip(" .!")
    if not low:
        return None
    if low in ("which persona", "which persona are you", "who are you now",
               "what persona", "current persona"):
        return which_persona()
    if low in ("list personas", "what personas", "personas", "show personas",
               "who else can you be"):
        return list_personas()
    # Response-style switches come before the persona patterns: "Bold and
    # Creative mode" is switch-shaped, but it picks a style, not a persona.
    if low in ("bold and creative", "bold and creative mode",
               "bold and creative style", "bold creative", "bold creative mode",
               "bold creative style", "bold & creative", "bold & creative mode",
               "bold & creative style", "go bold and creative",
               "be bold and creative"):
        return change_response_style("bold_creative")
    if low in ("standard style", "standard mode", "normal style",
               "plain style", "back to standard"):
        return change_response_style("standard")
    if low in ("which style", "what style", "current style",
               "which response style", "list styles", "what styles"):
        return list_response_styles()
    for pattern, strong in _SWITCH_PATTERNS:
        m = pattern.match(low)
        if not m:
            continue
        who = m.group("who").strip()
        if strong == "verb":
            strong = m.group("verb") != "be"
        if who in ("normal", "yourself", "jarvis"):
            return switch_persona("jarvis")
        persona = get_persona(who)
        if persona is not None:
            return switch_persona(persona["id"])
        # Unknown name. Strong switch verbs with a short, name-shaped
        # target get the plain answer (Solo, 2027-01-02: say so and
        # list who he has); anything else is ordinary talk — leave it
        # for the model.
        words = who.split()
        if (strong and len(words) <= 3
                and words[0] not in _NOT_A_SWITCH_WHO):
            return _unknown_persona_reply(who)
        return None
    return None


# --------------------------------------------------------------------- tools

def switch_persona(persona=""):
    """Become another persona: 'jarvis' (the default), 'ultron' (theatrical villain mode — dramatic and strategic, still safe and helpful), 'friday' (warm analyst), 'lilbear' (the second brain), or any file-defined persona (edith, vision, karen, oracle, gecko, veronica, forge, heimdall, agata, jocasta, wren the narrator, sage the reader, nona the care-keeper, ...). Say 'become Ultron' or 'back to Jarvis'. Leave persona empty to cycle to the next one."""
    target = str(persona or "").strip().lower()
    if not target:
        ids = [pid for pid in all_personas() if pid != "lilbear"]
        current = active_persona_id()
        target = ids[(ids.index(current) + 1) % len(ids)] if current in ids else ids[0]
    try:
        chosen, notes = set_active_persona(target)
    except ValueError:
        names = ", ".join(p["name"] for p in all_personas().values())
        return ("I do not know a persona called '%s'. My personas are: %s. "
                "The active persona is still %s."
                % (persona, names, active_persona()["name"]))
    greeting = chosen.get("greeting") or ("%s here, Solo." % chosen["name"])
    extra = " ".join(notes)
    return ("%s (%s is the active persona now. %s)"
            % (greeting, chosen["name"], extra)).strip()


def which_persona():
    """Say which persona is active right now, and what your personas are."""
    persona = active_persona()
    others = ", ".join(p["name"] for pid, p in all_personas().items()
                       if pid != persona["id"])
    return ("%s is the active persona — %s Switch any time: say 'become Ultron', "
            "'back to Jarvis', or use switch_persona. Other personas: %s."
            % (persona["name"], persona.get("tagline") or "", others))


def list_personas():
    """List every persona inside Jarvis: its character, voice, memory and focus."""
    lines = ["My personas — say 'become <name>' to switch:"]
    for persona in all_personas().values():
        marker = " (active)" if persona["id"] == active_persona_id() else ""
        focus = ", ".join(persona.get("focus") or [])
        lines.append("- %s%s: %s Voice preset: %s. Memory: %s%s. Focus: %s."
                     % (persona["name"], marker, persona.get("tagline") or "",
                        persona.get("voice_style") or "unchanged",
                        persona.get("memory_partition") or "shared",
                        " + shared" if persona.get("share_memory") else "",
                        focus))
    return "\n".join(lines)


def persona_info(persona=""):
    """Hear one persona's full settings: character, voice, memory partition, Deep Thought default and model. Empty persona = the active one."""
    chosen = get_persona(persona) if str(persona or "").strip() else active_persona()
    if chosen is None:
        names = ", ".join(p["name"] for p in all_personas().values())
        return "I do not know that persona. My personas are: %s." % names
    return ("%s — %s\nVoice preset: %s%s. Memory partition: '%s'%s. "
            "Deep Thought default: %s. Response style: %s. Model: %s. "
            "Accent (orb skin): %s. Focus: %s. Source: %s."
            % (chosen["name"], chosen.get("tagline") or "",
               chosen.get("voice_style") or "unchanged",
               (" (Piper voice: %s)" % chosen["piper_voice"]) if chosen.get("piper_voice") else "",
               chosen.get("memory_partition") or "shared",
               ", plus shared memory" if chosen.get("share_memory") else ", private only",
               "on" if chosen.get("deep_thought") else "off",
               response_style_for(chosen)["name"],
               chosen.get("model") or "the shared engine's model",
               chosen.get("accent") or "default",
               ", ".join(chosen.get("focus") or []),
               chosen.get("source") or "builtin"))


def change_response_style(style=""):
    """Set how Jarvis talks: 'standard' (plain, even-toned) or 'bold_creative' — Bold & Creative: bold, playful, creative and free-talking, full of personality, a little sassy when it fits. The style changes tone and creativity ONLY — every safety rule stays the same. Say 'Bold and Creative mode' or 'standard style', or leave style empty to hear the styles. Solo picked Bold & Creative on 2026-12-31; it is the Jarvis persona's default."""
    key = str(style or "").strip().lower().replace(" ", "_").replace("&", "and")
    aliases = {"bold_and_creative": "bold_creative", "bold": "bold_creative",
               "creative": "bold_creative", "normal": "standard",
               "plain": "standard"}
    key = aliases.get(key, key)
    if not key:
        return list_response_styles()
    try:
        chosen = set_response_style(key)
    except ValueError:
        names = ", ".join(s["name"] for s in RESPONSE_STYLES.values())
        return ("I do not know a response style called '%s'. My styles are: %s. "
                "The current style is %s."
                % (style, names, active_response_style()["name"]))
    return ("Response style: %s — %s It changes how I talk, never what I am "
            "allowed to do; every safety rule stays the same."
            % (chosen["name"], chosen["tagline"]))


def list_response_styles():
    """List Jarvis's response styles (tone layers) and say which one is active. Styles change how Jarvis talks — bold, playful, creative — never what he is allowed to do."""
    current = active_response_style()
    lines = ["My response styles — the active one is %s:" % current["name"]]
    for style in RESPONSE_STYLES.values():
        marker = " (active)" if style["id"] == current["id"] else ""
        lines.append("- %s%s: %s" % (style["name"], marker, style["tagline"]))
    lines.append("Switch any time: say 'Bold and Creative mode' or "
                 "'standard style', or use set_response_style.")
    return "\n".join(lines)


TOOLS = {
    "switch_persona": switch_persona,
    "which_persona": which_persona,
    "list_personas": list_personas,
    "persona_info": persona_info,
    "set_response_style": change_response_style,
    "list_response_styles": list_response_styles,
}
