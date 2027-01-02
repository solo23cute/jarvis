"""Voice delivery: voices that can act — an emotion dial per persona.

From Solo's Jarvis-others research (2026-12-30, top-5 #2; approved
2026-12-31): the Chatterbox / Zonos pattern — a persona's voice is not
just a preset, it is a *performance*. Each persona gains delivery
settings on top of its voice style (voice.py VOICE_STYLES):

- an **intensity dial** (0 = calm and flat, 1 = fully dramatic),
- a **default emotion** (calm, warm, bright, cheerful, dry, gentle,
  serious, dramatic),
- **speaking rate** and **pitch** scales of its own,

and lines may carry small **performed beats** — [sigh], [laugh],
[whisper] ... [/whisper] — which are parsed here, at the speech
boundary, so no persona prompt or caller has to know how the current
engine performs them.

How a beat/dial is performed depends on the engine that is actually
installed, and this module is honest about the difference:

- An expressive engine (Chatterbox, MIT, ~0.5B — the research pick)
  would receive the emotion, the intensity and the beat tags as
  performance instructions. It is **not installed in this build's
  environment** (pip is restricted here), so `expressive_engine()`
  returns None and nothing pretends otherwise.
- The standard engines Jarvis already has (Piper, edge-tts, pyttsx3)
  receive the same plan translated into what they can do: pitch and
  rate changes per segment, a slower/softer delivery inside a
  [whisper] span, and a short pause where a [sigh] or [laugh] lands.
  The words are identical either way; only the acting differs.

Settings persist per persona in ~/.jarvis/voice_delivery.json (env
override: JARVIS_VOICE_DELIVERY), in the same shape as the other
~/.jarvis settings files. Defaults below give every persona a
sensible performance out of the box; Solo's saved choices win.

Free and local only. Original implementation — the researched
projects supplied the pattern (a dial, an emotion, performed tags),
never code.
"""
import json
import os
import re
import threading
from pathlib import Path

_LOCK = threading.RLock()

# Emotion -> (pitch factor, rate factor) at FULL intensity. The dial
# blends between neutral (1.0, 1.0) and these, so intensity 0 always
# sounds like the plain voice style, whatever the emotion says.
EMOTIONS = {
    "calm": (0.99, 0.94),
    "warm": (1.02, 0.97),
    "bright": (1.06, 1.04),
    "cheerful": (1.08, 1.07),
    "dry": (0.96, 0.98),
    "gentle": (1.01, 0.92),
    "serious": (0.95, 0.95),
    "dramatic": (1.04, 1.02),
}

BEATS = ("sigh", "laugh", "whisper")

# Per-persona defaults: the performance each persona walks in with.
# intensity is the dial (0..1); rate/pitch are Solo-facing scales
# (1.0 = the voice style's own pitch/rate).
DEFAULT_DELIVERY = {
    "jarvis": {"emotion": "warm", "intensity": 0.4, "rate": 1.0, "pitch": 1.0},
    "ultron": {"emotion": "dry", "intensity": 0.7, "rate": 1.0, "pitch": 1.0},
    "friday": {"emotion": "cheerful", "intensity": 0.5, "rate": 1.0, "pitch": 1.0},
    "wren": {"emotion": "warm", "intensity": 0.5, "rate": 1.0, "pitch": 1.0},
    "sage": {"emotion": "calm", "intensity": 0.3, "rate": 1.0, "pitch": 1.0},
    "nona": {"emotion": "gentle", "intensity": 0.5, "rate": 1.0, "pitch": 1.0},
    "blip": {"emotion": "cheerful", "intensity": 0.6, "rate": 1.05, "pitch": 1.05},
    "ada": {"emotion": "serious", "intensity": 0.4, "rate": 1.0, "pitch": 1.0},
    "maya": {"emotion": "warm", "intensity": 0.5, "rate": 0.98, "pitch": 1.02},
    # Stark (2027-01-01, Solo's ask): dry wit is his home emotion, a
    # little larger than life and a touch quick.
    "stark": {"emotion": "dry", "intensity": 0.6, "rate": 1.05, "pitch": 1.0},
    "hitachi": {"emotion": "calm", "intensity": 0.4, "rate": 0.98, "pitch": 1.0},
    "sasuke": {"emotion": "serious", "intensity": 0.45, "rate": 1.0, "pitch": 0.97},
    # The rest of the roster (2027-01-01 completion): every persona gets
    # its own performance out of the box, as this module promises —
    # before this, these eleven silently fell back to NEUTRAL.
    "lilbear": {"emotion": "cheerful", "intensity": 0.6, "rate": 1.03, "pitch": 1.05},
    "jocasta": {"emotion": "calm", "intensity": 0.3, "rate": 1.0, "pitch": 1.0},
    "edith": {"emotion": "serious", "intensity": 0.4, "rate": 1.0, "pitch": 1.0},
    "vision": {"emotion": "calm", "intensity": 0.35, "rate": 1.0, "pitch": 1.0},
    "karen": {"emotion": "bright", "intensity": 0.5, "rate": 1.05, "pitch": 1.0},
    "oracle": {"emotion": "calm", "intensity": 0.4, "rate": 1.0, "pitch": 1.0},
    "gecko": {"emotion": "serious", "intensity": 0.4, "rate": 1.0, "pitch": 1.0},
    "veronica": {"emotion": "cheerful", "intensity": 0.6, "rate": 1.03, "pitch": 1.03},
    "forge": {"emotion": "dry", "intensity": 0.4, "rate": 1.0, "pitch": 1.0},
    "heimdall": {"emotion": "serious", "intensity": 0.5, "rate": 0.95, "pitch": 1.0},
    "agata": {"emotion": "warm", "intensity": 0.5, "rate": 0.98, "pitch": 1.02},
}
NEUTRAL = {"emotion": "warm", "intensity": 0.4, "rate": 1.0, "pitch": 1.0}

_RATE_RANGE = (0.5, 1.5)
_PITCH_RANGE = (0.5, 1.5)


# ------------------------------------------------------------------ settings

def settings_path():
    override = (os.environ.get("JARVIS_VOICE_DELIVERY") or "").strip()
    if override:
        return Path(override)
    return Path.home() / ".jarvis" / "voice_delivery.json"


def _load_settings():
    try:
        data = json.loads(settings_path().read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {}


def _save_settings(data):
    with _LOCK:
        path = settings_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = str(path) + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            os.replace(tmp, path)
        except OSError:
            pass


def _clamp(value, low, high):
    return max(low, min(high, value))


def _clean_entry(raw):
    """One saved delivery entry, validated; only good fields survive."""
    if not isinstance(raw, dict):
        return {}
    out = {}
    emotion = str(raw.get("emotion") or "").strip().lower()
    if emotion in EMOTIONS:
        out["emotion"] = emotion
    for key, low, high in (("intensity", 0.0, 1.0),
                           ("rate", _RATE_RANGE[0], _RATE_RANGE[1]),
                           ("pitch", _PITCH_RANGE[0], _PITCH_RANGE[1])):
        try:
            out[key] = _clamp(float(raw.get(key)), low, high)
        except (TypeError, ValueError):
            pass
    return out


def get_delivery(persona_id=""):
    """The full delivery settings for a persona: defaults + Solo's saved."""
    pid = str(persona_id or "").strip().lower()
    merged = dict(DEFAULT_DELIVERY.get(pid, NEUTRAL))
    saved = _load_settings().get("personas")
    if isinstance(saved, dict):
        merged.update(_clean_entry(saved.get(pid)))
    return merged


def set_delivery(persona_id, intensity=None, emotion=None, rate=None, pitch=None):
    """Save delivery settings for one persona. Returns the merged result.

    Raises ValueError on an unknown emotion or an out-of-range number,
    so a tool caller hears exactly what was wrong.
    """
    pid = str(persona_id or "").strip().lower()
    if not pid:
        raise ValueError("Name the persona to set delivery for.")
    entry = {}
    if emotion is not None and str(emotion).strip():
        emotion = str(emotion).strip().lower()
        if emotion not in EMOTIONS:
            raise ValueError("Unknown emotion '%s'. Emotions are: %s."
                             % (emotion, ", ".join(sorted(EMOTIONS))))
        entry["emotion"] = emotion
    for key, value, low, high in (("intensity", intensity, 0.0, 1.0),
                                  ("rate", rate, _RATE_RANGE[0], _RATE_RANGE[1]),
                                  ("pitch", pitch, _PITCH_RANGE[0], _PITCH_RANGE[1])):
        if value is None or (isinstance(value, str) and not value.strip()):
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise ValueError("%s must be a number." % key.capitalize())
        if not (low <= number <= high):
            raise ValueError("%s must be between %s and %s."
                             % (key.capitalize(), low, high))
        entry[key] = number
    if not entry:
        raise ValueError("Nothing to change: give an intensity, an emotion, "
                         "a rate or a pitch.")
    data = _load_settings()
    personas = data.get("personas") if isinstance(data.get("personas"), dict) else {}
    current = _clean_entry(personas.get(pid))
    current.update(entry)
    personas[pid] = current
    data["personas"] = personas
    _save_settings(data)
    return get_delivery(pid)


# ------------------------------------------------------------- performed beats

_TAG_RE = re.compile(r"\[\s*(/?)\s*(sigh|laugh|whisper)\s*\]", re.IGNORECASE)


def parse_beats(text):
    """Split a line into performed segments: [{beat, text}, ...].

    A beat tag colours the words that follow it until the next tag;
    [/whisper] (any closing tag) returns to plain delivery. [sigh] and
    [laugh] also stand as their own tiny segments when they sit alone,
    so the speech boundary can give them a pause. Unknown [tags] are
    left in the text untouched — only the three known beats are ours.
    """
    text = str(text or "")
    segments = []
    beat = None
    pos = 0
    for match in _TAG_RE.finditer(text):
        chunk = text[pos:match.start()]
        if chunk.strip():
            segments.append({"beat": beat, "text": chunk})
        elif chunk and segments and beat in ("sigh", "laugh"):
            segments.append({"beat": beat, "text": ""})
        closing, name = match.group(1), match.group(2).lower()
        if closing:
            beat = None
        elif name in ("sigh", "laugh"):
            segments.append({"beat": name, "text": ""})
            beat = None
        else:
            beat = name
        pos = match.end()
    tail = text[pos:]
    if tail.strip() or (tail and beat):
        segments.append({"beat": beat, "text": tail})
    if not segments:
        segments.append({"beat": None, "text": text})
    # Tidy: strip each segment's text, drop empties that carry no beat.
    out = []
    for seg in segments:
        seg = {"beat": seg["beat"], "text": seg["text"].strip()}
        if seg["text"] or seg["beat"] in ("sigh", "laugh"):
            out.append(seg)
    return out or [{"beat": None, "text": text.strip()}]


def plain_text(text):
    """The line with every known beat tag removed (what a flat engine reads)."""
    return " ".join(_TAG_RE.sub(" ", str(text or "")).split())


def has_beats(text):
    return bool(_TAG_RE.search(str(text or "")))


# ------------------------------------------------------------------ the plan

def expressive_engine():
    """The installed expressive TTS engine's name, or None.

    Chatterbox is the research pick (MIT). When it is importable, the
    plan can hand it the raw tags + emotion; until then the standard
    engines get the translated plan and this returns None — the
    report and the status tool both say so plainly.
    """
    try:
        import importlib.util
        if importlib.util.find_spec("chatterbox") is not None:
            return "chatterbox"
    except Exception:
        pass
    return None


def effective(persona_id, base_pitch, base_rate):
    """(pitch, rate) for a plain line: style values performed as the persona."""
    delivery = get_delivery(persona_id)
    emo_pitch, emo_rate = EMOTIONS[delivery["emotion"]]
    blend = delivery["intensity"]
    pitch = base_pitch * (1.0 + (emo_pitch - 1.0) * blend) * delivery["pitch"]
    rate = base_rate * (1.0 + (emo_rate - 1.0) * blend) * delivery["rate"]
    return pitch, rate


def plan(text, persona_id="", base_pitch=1.0, base_rate=185):
    """The delivery plan for one spoken line: a list of segments, each
    {text, pitch, rate, pause_ms} ready for voice.speak to perform.

    - No beats and default settings: one segment, style pitch/rate
      adjusted by the persona's emotion blend — the common path.
    - [whisper] spans: slower and a touch lower.
    - [sigh] / [laugh]: a short pause segment (text "") before the
      words that follow; the standard engines cannot sigh or laugh,
      so the pause is the honest translation.
    """
    pitch, rate = effective(persona_id, base_pitch, base_rate)
    out = []
    for seg in parse_beats(text):
        if seg["beat"] in ("sigh", "laugh") and not seg["text"]:
            out.append({"text": "", "pitch": pitch, "rate": rate, "pause_ms": 350})
            continue
        seg_pitch, seg_rate = pitch, rate
        if seg["beat"] == "whisper":
            seg_pitch, seg_rate = pitch * 0.95, rate * 0.85
        if seg["text"]:
            out.append({"text": seg["text"], "pitch": seg_pitch,
                        "rate": seg_rate, "pause_ms": 0})
    return out or [{"text": plain_text(text), "pitch": pitch,
                    "rate": rate, "pause_ms": 0}]


# --------------------------------------------------------------------- tools

def _describe(persona_id):
    d = get_delivery(persona_id)
    name = persona_id or "jarvis"
    try:
        import personas
        found = personas.get_persona(persona_id)
        if found:
            name = found["name"]
    except Exception:
        pass
    if name == (persona_id or "jarvis"):
        name = name.capitalize()
    return ("%s: emotion %s, intensity %.1f of 1 (calm to dramatic), "
            "rate x%.2f, pitch x%.2f."
            % (name, d["emotion"], d["intensity"], d["rate"], d["pitch"]))


def voice_delivery_status(persona=""):
    """Report a persona's voice delivery settings (emotion dial, default emotion, rate, pitch) and which speech engine performs them. Empty persona = the active one."""
    pid = str(persona or "").strip().lower()
    if not pid:
        try:
            import personas
            pid = personas.active_persona_id()
        except Exception:
            pid = "jarvis"
    engine = expressive_engine()
    engine_line = ("Expressive engine: %s — beats and emotion are performed "
                   "by the engine itself." % engine) if engine else (
        "Expressive engine: none installed — the standard voices (Piper / "
        "edge-tts / system voice) perform the same plan as pitch, rate and "
        "pauses. Installing Chatterbox on the PC upgrades the acting with "
        "no settings change.")
    return "Voice delivery for %s\n%s" % (_describe(pid), engine_line)


def voice_delivery_set(persona="", intensity="", emotion="", rate="", pitch=""):
    """Set a persona's voice delivery: intensity (0 calm to 1 dramatic), a default emotion (calm, warm, bright, cheerful, dry, gentle, serious, dramatic), rate scale and pitch scale (0.5 to 1.5). Settings persist per persona and apply the next time that persona speaks."""
    pid = str(persona or "").strip().lower()
    if not pid:
        try:
            import personas
            pid = personas.active_persona_id()
        except Exception:
            pid = ""
    def _num(value):
        value = str(value or "").strip()
        return float(value) if value else None
    try:
        set_delivery(pid, intensity=_num(intensity),
                     emotion=str(emotion or "").strip() or None,
                     rate=_num(rate), pitch=_num(pitch))
    except ValueError as exc:
        return str(exc)
    return "Voice delivery updated — %s" % _describe(pid)


TOOLS = {
    "voice_delivery_status": voice_delivery_status,
    "voice_delivery_set": voice_delivery_set,
}
