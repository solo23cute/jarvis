"""Model picker: the right-sized brain for this machine, per persona.

Solo approved the top picks from the Jarvis brain research
(2026-12-30): OpenJarvis's hardware-aware setup — recommend a model
that fits the machine it will run on — re-engineered here in original
code (see docs/BRAIN-LAYERS.md, layer 1: Intelligence).

What it does:

- Reads the machine honestly: total RAM (the number that decides how
  big a local model can be), CPU count. When RAM cannot be read, it
  recommends conservatively — the app's own bundled 7B class — and
  says that is what it did.
- Turns RAM into a tier with a size cap: small (up to ~4B), medium
  (~9B), large (~16B), xl (~34B). A model above the cap would crawl
  or fail to load; below it is headroom wasted.
- Chooses, in order: Solo's saved override for the persona (or the
  saved default), the persona definition's own model, then the
  biggest **already installed** model that fits the tier — checked
  against the brain connector's server list, or Ollama's own list.
  Nothing is ever downloaded: an uninstalled recommendation is
  reported as a recommendation, and apply() only switches to models
  that are actually installed.
- Per persona throughout: Ultron can be pinned to the big model
  while Friday keeps the quick one.

Overrides live in ~/.jarvis/model_picker.json (env override:
JARVIS_MODEL_PICKER): {"default": "", "personas": {}}. They store
model names only — never keys, never model data.

Free and local only. Original implementation.
"""
import json
import os
import re
import threading
from pathlib import Path

_LOCK = threading.RLock()

# (minimum RAM in GB, tier name, suggested model when nothing is
# installed to choose from, size cap in billions of parameters)
TIERS = (
    (24, "xl", "qwen2.5-coder:32b", 34),
    (12, "large", "qwen2.5-coder:14b", 16),
    (6, "medium", "qwen2.5-coder:7b", 9),
    (0, "small", "llama3.2:3b", 4),
)
UNKNOWN_RAM_TIER = "medium"


# ------------------------------------------------------------------- machine

def _total_ram_bytes():
    """Total physical RAM in bytes, or None when it cannot be read."""
    try:
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (ValueError, OSError, AttributeError):
        pass
    try:
        import ctypes

        class _MemoryStatus(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("memory_load", ctypes.c_ulong),
                        ("total_phys", ctypes.c_ulonglong),
                        ("avail_phys", ctypes.c_ulonglong),
                        ("total_page_file", ctypes.c_ulonglong),
                        ("avail_page_file", ctypes.c_ulonglong),
                        ("total_virtual", ctypes.c_ulonglong),
                        ("avail_virtual", ctypes.c_ulonglong),
                        ("avail_extended_virtual", ctypes.c_ulonglong)]

        status = _MemoryStatus()
        status.length = ctypes.sizeof(_MemoryStatus)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return int(status.total_phys)
    except Exception:
        pass
    return None


def _cpu_count():
    try:
        return os.cpu_count() or 1
    except Exception:
        return 1


def tier_for_ram(ram_gb):
    """The tier name for a RAM size; the conservative tier when unknown."""
    if ram_gb is None:
        return UNKNOWN_RAM_TIER
    for minimum, name, _suggested, _cap in TIERS:
        if ram_gb >= minimum:
            return name
    return TIERS[-1][1]


def _tier_row(tier):
    for _minimum, name, suggested, cap in TIERS:
        if name == tier:
            return suggested, cap
    return TIERS[2][2], TIERS[2][3]


def machine_profile():
    """{ram_gb, cpus, tier} for this machine, read fresh each call."""
    raw = _total_ram_bytes()
    ram_gb = round(raw / (1024 ** 3), 1) if raw else None
    return {"ram_gb": ram_gb, "cpus": _cpu_count(),
            "tier": tier_for_ram(ram_gb)}


# ------------------------------------------------------------------ settings

def settings_path():
    override = (os.environ.get("JARVIS_MODEL_PICKER") or "").strip()
    if override:
        return Path(override)
    return Path.home() / ".jarvis" / "model_picker.json"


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


def _clean_model(value):
    model = " ".join(str(value or "").split()).strip()
    return model[:120] if model else ""


def override_for(persona=""):
    """Solo's saved model choice for a persona (or the saved default)."""
    data = _load_settings()
    pid = str(persona or "").strip().lower()
    if pid:
        per = data.get("personas")
        if isinstance(per, dict):
            chosen = _clean_model(per.get(pid))
            if chosen:
                return chosen
    return _clean_model(data.get("default"))


def set_override(persona="", model=""):
    """Save (or, with an empty model, clear) a per-persona/default choice."""
    data = _load_settings()
    pid = str(persona or "").strip().lower()
    chosen = _clean_model(model)
    if pid:
        per = data.get("personas") if isinstance(data.get("personas"), dict) else {}
        if chosen:
            per[pid] = chosen
        else:
            per.pop(pid, None)
        data["personas"] = per
    else:
        data["default"] = chosen
    _save_settings(data)
    return chosen


# ------------------------------------------------------------------ choosing

def _params_billions(model_name):
    """Parameter size from a model name ('qwen2.5-coder:7b' -> 7.0)."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*b\b", str(model_name or "").lower())
    return float(m.group(1)) if m else None


def installed_models():
    """Models actually installed/reachable here — never downloaded.

    The brain connector's server list first (it is the server in
    use), then Ollama's own list. Empty when nothing answers.
    """
    try:
        import brain_connector
        models, error = brain_connector.list_models()
        if not error and models:
            return models
    except Exception:
        pass
    try:
        import model_profiles
        models, error = model_profiles._ollama_tags()
        if not error and models:
            return [str(item.get("name") or item.get("model"))
                    for item in models if item.get("name") or item.get("model")]
    except Exception:
        pass
    return []


def _pick_installed(installed, cap):
    """The biggest installed model that fits the cap (or the smallest
    installed when every one is over it; unknown sizes count as fitting
    only when nothing sized fits)."""
    sized = [(name, _params_billions(name)) for name in installed]
    fitting = [(name, size) for name, size in sized
               if size is not None and size <= cap]
    if fitting:
        return max(fitting, key=lambda pair: pair[1])[0]
    unknown = [name for name, size in sized if size is None]
    if unknown:
        return unknown[0]
    if sized:
        return min(sized, key=lambda pair: pair[1])[0]
    return ""


def recommend(persona=""):
    """The model this persona should think with, and why.

    Returns {persona, model, source, tier, ram_gb, cpus, reason}.
    Precedence: Solo's saved override > the persona definition's own
    model > the biggest installed model the machine can carry > the
    tier's suggested model (a recommendation only — not installed,
    never downloaded by this module).
    """
    profile = machine_profile()
    suggested, cap = _tier_row(profile["tier"])
    pid = str(persona or "").strip().lower()
    override = override_for(pid)
    if override:
        return {"persona": pid, "model": override, "source": "your saved choice",
                **profile,
                "reason": "You picked this model yourself; the picker does "
                          "not argue with a saved choice."}
    try:
        import brain_connector
        registry = brain_connector._persona_registry_model(pid)
    except Exception:
        registry = ""
    if registry:
        return {"persona": pid, "model": registry,
                "source": "the persona's own definition", **profile,
                "reason": "The persona definition names this model as its own."}
    installed = installed_models()
    if installed:
        chosen = _pick_installed(installed, cap)
        return {"persona": pid, "model": chosen,
                "source": "biggest installed model this machine can carry",
                **profile,
                "reason": "This machine has %s, so the %s tier (up to ~%dB) "
                          "fits; '%s' is the biggest installed model in it."
                          % (("about %.0f GB of RAM" % profile["ram_gb"])
                             if profile["ram_gb"] else "an unreadable amount of RAM",
                             profile["tier"], cap, chosen)}
    return {"persona": pid, "model": suggested,
            "source": "hardware recommendation", **profile,
            "reason": "No local model server answered to check what is "
                      "installed, so this is the %s tier's suggestion for "
                      "this machine — a recommendation, not a download."
                      % profile["tier"]}


def apply(persona=""):
    """Switch the running brain to the recommended model, when installed.

    Ollama models switch through model_profiles (which re-validates
    that the model is installed); when the brain connector is enabled
    and lists the model, the connector's choice for the persona is
    set instead. Anything not installed is reported, never downloaded.
    """
    rec = recommend(persona)
    model = rec["model"]
    installed = installed_models()
    if installed and model not in installed:
        return ("The recommendation is '%s', but it is not installed on this "
                "machine, so nothing was switched and nothing was downloaded. "
                "Installed: %s." % (model, ", ".join(installed)))
    try:
        import brain_connector
        if brain_connector.enabled():
            brain_connector.brain_connector_set(
                persona=rec["persona"], model=model)
            return ("The brain connector now points %s at '%s' (%s)."
                    % (rec["persona"] or "every persona", model, rec["source"]))
    except Exception:
        pass
    try:
        import model_profiles
        return model_profiles.select_local_model(backend="ollama", model=model)
    except Exception as exc:
        return "Could not switch to '%s': %s" % (model, exc)


# ------------------------------------------------------- first-class choices

def choices(persona=""):
    """Every brain this persona can think with, own brain first.

    The own brain (own_brain.py — Jarvis's embedded runtime and his
    own model file, inside the app) is a first-class choice here, not
    a hidden extra: when it is
    awake it is listed first and marked as the default, because the
    Jarvis persona defaults to his own brain whenever it is
    available. The other entries are the installed local models the
    picker can switch between and the built-in brains that answer
    when no local server does. Nothing here downloads anything.
    """
    pid = str(persona or "").strip().lower()
    out = []
    try:
        import own_brain
        status = own_brain.detect(pid)
        out.append({
            "id": "own",
            "name": own_brain.CHOICE_NAME,
            "available": bool(status["available"]),
            "model": status["model"],
            "default": bool(status["available"]),
            "detail": ("Jarvis thinks with his own brain, on this "
                       "computer, whenever it is awake."
                       if status["available"] else
                       (status["error"] or "Not answering right now.")),
        })
    except Exception as exc:
        out.append({"id": "own", "name": "Jarvis's own brain (local)",
                    "available": False, "model": "", "default": False,
                    "detail": "Could not be checked: %s" % exc})
    rec = recommend(pid)
    out.append({
        "id": "picker",
        "name": "Model picker's model (installed local models)",
        "available": bool(installed_models()),
        "model": rec["model"],
        "default": False,
        "detail": "%s — %s" % (rec["source"], rec["reason"]),
    })
    out.append({
        "id": "builtin",
        "name": "Built-in brains (embedded model, free online, offline)",
        "available": True,
        "model": "",
        "default": False,
        "detail": "The original fallback chain in brain.chat — always "
                  "there when no local server answers.",
    })
    return out


# --------------------------------------------------------------------- tools

def brain_model_choices(persona=""):
    """List the brains a persona can think with: Jarvis's own brain (embedded in Jarvis, running his own model file) first — it is the default whenever it is awake — then the picker's installed-model choice, then the built-in brains."""
    lines = []
    for entry in choices(persona):
        state = "available" if entry["available"] else "not available"
        marker = " (default)" if entry["default"] else ""
        model = " — model: %s" % entry["model"] if entry["model"] else ""
        lines.append("- %s%s: %s%s. %s"
                     % (entry["name"], marker, state, model, entry["detail"]))
    return "\n".join(lines)


def brain_model_recommendation(persona=""):
    """Recommend which local model a persona should think with, based on this machine's RAM and what is actually installed. Give a persona name for its own recommendation; empty means the default."""
    rec = recommend(persona)
    who = rec["persona"] or "the default brain"
    ram = ("about %.0f GB of RAM" % rec["ram_gb"]) if rec["ram_gb"] else "RAM I could not read"
    return ("For %s: '%s' (%s).\nThis machine: %s, %d CPU(s), %s tier.\nWhy: %s"
            % (who, rec["model"], rec["source"], ram, rec["cpus"],
               rec["tier"], rec["reason"]))


def brain_model_set(persona="", model=""):
    """Save your own model choice for a persona (or, with no persona, the default choice) so the picker always uses it. An empty model clears the saved choice. Model names only — nothing is downloaded."""
    chosen = set_override(persona, model)
    who = str(persona or "").strip().lower() or "the default brain"
    if chosen:
        return "Saved: %s will think with '%s'." % (who, chosen)
    return "Cleared the saved model choice for %s." % who


def brain_model_apply(persona=""):
    """Switch the running brain to the model the picker recommends for a persona (or the default). Only switches to models already installed — never downloads."""
    return apply(persona)


TOOLS = {
    "brain_model_recommendation": brain_model_recommendation,
    "brain_model_set": brain_model_set,
    "brain_model_apply": brain_model_apply,
    "brain_model_choices": brain_model_choices,
}
