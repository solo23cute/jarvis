"""Switcher: one visible place to switch Jarvis's brain, persona and look.

Solo's design, restated 2027-01-01: Jarvis must have VISIBLE
switching inside the app — switch the brain, switch the persona,
switch the UI look (the holographic face is one UI setting among
many) — and the same switching on PC, on Mobile, and across the
whole app. Until now the pieces existed but were scattered: brain
switching lived only in chat tools (model_picker.py, brain_shelf.py),
personas only in chat tools (personas.py), and looks only in chat
tools and one HUD theme button (ui_styles.py). In the window Solo
actually got, none of it could be found.

This module is the one switchboard behind every surface:

- the web app's Brains panel (server.py /api/switcher) — the full
  app window on PC and the phone's PC-linked view render the same
  panel, so the switching is the same everywhere;
- the Tk HUD's Switch dialog (gui.py), the fallback window;
- chat tools (below), for asking out loud.

It invents no new machinery: brains come from model_picker.choices()
(own brain first) and brain_shelf (phone + desktop catalogs),
personas from personas.py, looks from ui_styles.py (styles, designs,
holograms). Switching APPLIES through those modules' own setters.

The one new piece of state is the brain *choice* itself — which of
the picker's choices a persona thinks with ("own", "picker" or
"builtin", plus a specific own-brain model file when Solo named
one). It lives in ~/.jarvis/brain_choice.json (env override:
JARVIS_BRAIN_CHOICE), per persona with a default, storing names
only. brain.chat reads it through chat_directive(): "own" is the
historic behaviour (own brain first refusal, with the named model
when one is saved); "picker" and "builtin" skip the own brain so
the chosen route is the one that actually answers. Per-persona
throughout, and every persona keeps its own memory partition
(personas.py) whichever brain it thinks with.

Free and local only. Original implementation.
"""
import json
import os
import threading
from pathlib import Path

_LOCK = threading.RLock()

CHOICES = ("own", "picker", "builtin")


# -------------------------------------------------------------------- state

def settings_path():
    override = (os.environ.get("JARVIS_BRAIN_CHOICE") or "").strip()
    if override:
        return Path(override)
    return Path.home() / ".jarvis" / "brain_choice.json"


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


def _clean(value):
    return " ".join(str(value or "").split()).strip()[:160]


def _bundled_model_name():
    """The filename of the brain model bundled inside Jarvis, or "".

    The packaged app carries one GGUF inside it (config's
    BUNDLED_MODEL_PATH). When that file is actually present, it is
    the own brain's model out of the box — never the picker's
    recommendation, which may name a model that is not installed
    and reads to Solo as a download demand.
    """
    try:
        import config
        if config.BUNDLED_MODEL_PATH.is_file():
            return config.BUNDLED_MODEL_FILENAME
    except Exception:
        pass
    return ""


def brain_choice(persona=""):
    """The saved brain choice for a persona: {"choice", "model"}.

    Defaults to the own brain — the behaviour Jarvis has always
    had — when nothing was ever saved. When the own brain is the
    choice and no model file was ever named, the model defaults to
    the GGUF bundled inside Jarvis (when that file is present), so
    the panel and the chat path name the real built-in brain
    instead of "the picker's choice".
    """
    data = _load_settings()
    pid = str(persona or "").strip().lower()
    record = None
    if pid:
        per = data.get("personas")
        if isinstance(per, dict) and isinstance(per.get(pid), dict):
            record = per[pid]
    if record is None and isinstance(data.get("default"), dict):
        record = data["default"]
    record = record or {}
    choice = str(record.get("choice") or "own").strip().lower()
    if choice not in CHOICES:
        choice = "own"
    model = _clean(record.get("model"))
    if choice == "own" and not model:
        model = _bundled_model_name()
    return {"choice": choice, "model": model}


def _save_choice(persona, choice, model):
    data = _load_settings()
    pid = str(persona or "").strip().lower()
    record = {"choice": choice, "model": model}
    if pid:
        per = data.get("personas") if isinstance(data.get("personas"), dict) else {}
        per[pid] = record
        data["personas"] = per
    else:
        data["default"] = record
    _save_settings(data)


def chat_directive(persona=""):
    """What brain.chat should do for this persona.

    {"skip_own": bool, "model": str} — skip_own is True when Solo
    picked the picker models or the built-in brains, so the own
    brain does not take first refusal away from her choice; model
    names the own-brain GGUF file she picked, when she picked one.
    """
    saved = brain_choice(persona)
    if saved["choice"] == "own":
        return {"skip_own": False, "model": saved["model"]}
    return {"skip_own": True, "model": ""}


# ------------------------------------------------------------------ brains

def _resolve_model_name(model):
    """A model pick -> the GGUF filename it means, or "" if unknown.

    Accepts an installed GGUF filename, or a desktop shelf id (whose
    filename is what the own brain loads). A name that matches
    nothing installed is still returned cleaned when it ends in
    .gguf — the own brain reports honestly when it cannot load it.
    """
    wanted = _clean(model)
    if not wanted:
        return ""
    try:
        import brain_shelf
        found = brain_shelf.entry(wanted)
        if found is not None and found.get("platform") == "desktop":
            return found["filename"]
    except Exception:
        pass
    return wanted


def set_brain(persona="", choice="", model=""):
    """Switch which brain a persona thinks with. Returns a plain result.

    choice is one of CHOICES ("own", "picker", "builtin"); model is
    optional: for "own", a GGUF filename (or desktop shelf id) to
    think with; for "picker", the installed server model to pin.
    """
    pid = str(persona or "").strip().lower()
    picked = str(choice or "").strip().lower()
    if picked not in CHOICES:
        return ("Name the brain route: 'own' (Jarvis's own brain), "
                "'picker' (an installed local model), or 'builtin' "
                "(the built-in brains).")
    who = pid or "the default persona"
    if picked == "own":
        filename = _resolve_model_name(model)
        _save_choice(pid, "own", filename)
        if filename:
            return ("%s will think with Jarvis's own brain, using %s."
                    % (who.capitalize(), filename))
        return ("%s will think with Jarvis's own brain — his embedded "
                "brain, whenever it is awake." % who.capitalize())
    if picked == "picker":
        _save_choice(pid, "picker", "")
        try:
            import model_picker
            if _clean(model):
                model_picker.set_override(pid, _clean(model))
            return model_picker.apply(pid)
        except Exception as exc:
            return ("Saved the picker choice for %s, but applying it "
                    "failed: %s" % (who, exc))
    _save_choice(pid, "builtin", "")
    return ("%s will think with the built-in brains (the embedded "
            "model, free online brain and offline answers) — Jarvis's "
            "own brain is set aside until you pick it again."
            % who.capitalize())


def set_shelf_pick(persona="", model=""):
    """Pick a shelf brain for a persona (brain_shelf.set_pick).

    A desktop pick also points the persona's brain choice at the own
    brain with that model file, so once the file is downloaded the
    PC really thinks with it. A phone pick is recorded for the phone;
    the PC choice is left alone.
    """
    pid = str(persona or "").strip().lower()
    try:
        import personas
        if not pid:
            pid = personas.active_persona_id()
        import brain_shelf
        chosen = brain_shelf.set_pick(pid, model)
    except Exception as exc:
        return str(exc)
    if chosen.get("platform") == "desktop":
        _save_choice(pid, "own", chosen["filename"])
        state = ("already downloaded" if brain_shelf.is_downloaded_desktop(chosen)
                 else "not downloaded yet — download it from the desktop shelf")
        return ("%s will think with %s on this PC (%s). The pick is "
                "saved." % (pid.capitalize(), chosen["name"], state))
    state = ("already downloaded" if brain_shelf.is_downloaded(chosen)
             else "not downloaded yet")
    return ("%s will carry %s on the phone (%s). The pick is saved."
            % (pid.capitalize(), chosen["name"], state))


# ----------------------------------------------------------------- personas

def set_persona(persona=""):
    """Switch the active persona (personas.set_active_persona)."""
    try:
        import personas
        found, notes = personas.set_active_persona(persona)
    except ValueError as exc:
        return str(exc)
    except Exception as exc:
        return "Could not switch persona: %s" % exc
    line = "You are talking to %s now." % found["name"]
    if notes:
        line += " " + " ".join(notes)
    return line


# --------------------------------------------------------------------- look

def set_look(kind="", name=""):
    """Switch one part of the look: kind is style, design or hologram.

    The holographic face is the "hologram" kind — one UI setting
    among the three, exactly as Solo describes it.
    """
    kind = str(kind or "").strip().lower()
    try:
        import ui_styles
        if kind == "style":
            found = ui_styles.set_style(name)
            label = "Interface style"
        elif kind == "design":
            found = ui_styles.set_design(name)
            label = "Design"
        elif kind == "hologram":
            found = ui_styles.set_hologram(name)
            label = "Hologram face"
        else:
            return ("Name what to switch: 'style', 'design', or "
                    "'hologram' (the holographic face).")
    except Exception as exc:
        return "Could not switch the %s: %s" % (kind or "look", exc)
    if found is None:
        return "Jarvis has no %s called '%s'." % (kind, name)
    return "%s: %s. It applies across the whole app." % (label, found["label"])


# ---------------------------------------------------------------- downloads
#
# Shelf downloads are hundreds of MB: the panel starts them on a
# background thread and reports state, never blocking the app.

_DOWNLOADS = {}
_DOWNLOAD_LOCK = threading.Lock()


def start_shelf_download(model=""):
    """Start a shelf download in the background. Returns a plain result."""
    model_id = str(model or "").strip().lower()
    try:
        import brain_shelf
        found = brain_shelf.entry(model_id)
    except Exception as exc:
        return "Could not check the shelf: %s" % exc
    if found is None:
        return "There is no brain called '%s' on the shelf." % model
    with _DOWNLOAD_LOCK:
        if _DOWNLOADS.get(model_id) == "downloading":
            return "%s is already downloading." % found["name"]
        _DOWNLOADS[model_id] = "downloading"

    def work():
        try:
            import brain_shelf
            if found.get("platform") == "desktop":
                brain_shelf.download_desktop(found["id"])
            else:
                brain_shelf.download(found["id"])
            state = "done"
        except Exception as exc:
            state = "error: %s" % exc
        with _DOWNLOAD_LOCK:
            _DOWNLOADS[found["id"]] = state

    threading.Thread(target=work, daemon=True).start()
    return ("Downloading %s (about %.1f GB) — it lands in the "
            "background; check the shelf again in a bit."
            % (found["name"], found["size_gb"]))


def download_state(model_id):
    with _DOWNLOAD_LOCK:
        return _DOWNLOADS.get(str(model_id or "").strip().lower(), "")


# -------------------------------------------------------------- panel state

def _persona_section():
    import personas
    active = personas.active_persona_id()
    listing = [{"id": p["id"], "name": p["name"],
                "tagline": p.get("tagline", "")}
               for p in personas.all_personas().values()]
    listing.sort(key=lambda p: (p["id"] != active, p["name"].lower()))
    return {"active": active, "list": listing}


def _brain_section(pid):
    import model_picker
    section = {"choice": brain_choice(pid),
               "choices": model_picker.choices(pid),
               "recommendation": model_picker.recommend(pid),
               "installed_models": []}
    try:
        import own_brain
        section["installed_models"] = [p.name
                                       for p in own_brain.installed_models()]
    except Exception:
        pass
    return section


def _shelf_section():
    import brain_shelf
    phone = []
    for e in brain_shelf.catalog():
        row = dict(e)
        row["fits"] = brain_shelf.fits_phone(e)
        row["downloaded"] = brain_shelf.is_downloaded(e)
        row["download_state"] = download_state(e["id"])
        phone.append(row)
    desktop = []
    for e in brain_shelf.desktop_catalog():
        row = dict(e)
        row["fits"] = brain_shelf.fits_desktop(e)
        row["downloaded"] = brain_shelf.is_downloaded_desktop(e)
        row["download_state"] = download_state(e["id"])
        desktop.append(row)
    return {"phone": phone, "desktop": desktop, "picks": brain_shelf.picks()}


def _look_section():
    import ui_styles
    current = ui_styles.current()
    return {
        "current": current,
        "styles": [{"id": sid, "label": ui_styles.STYLES[sid]["label"]}
                   for sid in ui_styles.STYLE_ORDER],
        "designs": [{"id": did, "label": ui_styles.DESIGNS[did]["label"]}
                    for did in ui_styles.DESIGN_ORDER],
        "holograms": [{"id": hid, "label": ui_styles.HOLOGRAMS[hid]["label"]}
                      for hid in ui_styles.HOLOGRAM_ORDER],
    }


def _specialist_section():
    """The specialist brains (specialist_brains.py) — brains, not
    personas: Cortana, Katana and the twenty task brains. They keep
    their own section in the panel (and their own ask/activate
    controls, unchanged); they are listed here so the switchboard
    shows the whole roster in one place."""
    import specialist_brains
    listing = specialist_brains.list_specialist_brains()
    return {"list": [{"id": b["id"], "name": b["name"],
                      "tagline": b.get("tagline", "")} for b in listing],
            "count": len(listing)}


def _named_agents_section():
    """User-created named agents (named_agents.py), when any exist.

    None ship with Jarvis — the store starts empty and fills only
    with agents Solo creates. They are her own agents with their own
    instructions and memory, driven through the named-agent tools;
    listed here so nothing she made is invisible.
    """
    import named_agents
    agents = named_agents.list_agents()
    return {"list": [{"name": a.get("name", ""), "role": a.get("role", "")}
                     for a in agents if isinstance(a, dict)],
            "count": len(agents)}


def panel_state(persona=""):
    """Everything the Switch panel shows, as one JSON-safe dict.

    Sections fail independently: a broken shelf shows an error line
    in its section instead of blanking the whole panel.
    """
    pid = str(persona or "").strip().lower()
    if not pid:
        try:
            import personas
            pid = personas.active_persona_id()
        except Exception:
            pid = "jarvis"
    state = {"persona_id": pid}
    for key, build in (("persona", _persona_section),
                       ("look", _look_section),
                       ("shelf", _shelf_section),
                       ("specialists", _specialist_section),
                       ("named_agents", _named_agents_section)):
        try:
            state[key] = build()
        except Exception as exc:
            state[key] = {"error": str(exc)}
    try:
        state["brain"] = _brain_section(pid)
    except Exception as exc:
        state["brain"] = {"error": str(exc)}
    return state


def apply_action(data):
    """One panel action. Returns (ok, message); state is re-read by
    the caller from panel_state() so the panel always shows truth."""
    if not isinstance(data, dict):
        return False, "Bad request."
    action = str(data.get("action") or "").strip().lower()
    persona = str(data.get("persona") or "").strip()
    if action == "persona":
        return True, set_persona(persona)
    if action == "brain":
        return True, set_brain(persona, data.get("choice", ""),
                               data.get("model", ""))
    if action == "look":
        return True, set_look(data.get("kind", ""), data.get("name", ""))
    if action == "shelf_pick":
        return True, set_shelf_pick(persona, data.get("model", ""))
    if action == "shelf_download":
        return True, start_shelf_download(data.get("model", ""))
    return False, "Unknown action '%s'." % action


# --------------------------------------------------------------------- tools

def switcher_panel(persona=""):
    """Show the switcher: who you are talking to, which brain they think with (and every brain they could switch to), their shelf picks, and the current look — style, design and holographic face."""
    state = panel_state(persona)
    lines = []
    per = state.get("persona") or {}
    if "error" in per:
        lines.append("Personas: could not be read (%s)." % per["error"])
    else:
        names = ", ".join("%s (%s)" % (p["name"], p["id"])
                          for p in per["list"])
        lines.append("Talking to: %s. All %d personas: %s."
                     % (per["active"], len(per["list"]), names))
    spec = state.get("specialists") or {}
    if "error" in spec:
        lines.append("Specialist brains: could not be read (%s)."
                     % spec["error"])
    else:
        lines.append("Specialist brains: %d — %s."
                     % (spec["count"], ", ".join(
                         b["name"] for b in spec["list"])))
    brain = state.get("brain") or {}
    if "error" in brain:
        lines.append("Brains: could not be read (%s)." % brain["error"])
    else:
        saved = brain["choice"]
        lines.append("Brain choice for %s: %s%s."
                     % (state["persona_id"], saved["choice"],
                        (" with " + saved["model"]) if saved["model"] else ""))
        for entry in brain["choices"]:
            marker = " (default)" if entry["default"] else ""
            lines.append("- %s%s: %s. %s"
                         % (entry["name"], marker,
                            "available" if entry["available"] else "not available",
                            entry["detail"]))
        if brain["installed_models"]:
            lines.append("Own-brain model files: %s."
                         % ", ".join(brain["installed_models"]))
    shelf = state.get("shelf") or {}
    if "error" not in shelf:
        lines.append("Shelf picks: %s."
                     % (", ".join("%s carries %s" % kv
                                  for kv in sorted(shelf["picks"].items()))
                        or "none yet"))
    look = state.get("look") or {}
    if "error" in look:
        lines.append("Look: could not be read (%s)." % look["error"])
    else:
        cur = look["current"]
        lines.append("Look: %s style, %s design, %s hologram face."
                     % (cur["label"], cur["design_label"],
                        cur["hologram_label"]))
    return "\n".join(lines)


def switcher_set_brain(persona="", choice="", model=""):
    """Switch which brain a persona thinks with: choice is own (Jarvis's own brain), picker (an installed local model) or builtin (the built-in brains); model optionally names the own-brain file or picker model. The switch applies right away and is remembered per persona."""
    return set_brain(persona, choice, model)


def switcher_set_persona(persona=""):
    """Switch who you are talking to: give the persona's name (Jarvis, Ultron, Friday, Wren, Sage, Nona and the rest). Their voice, memory and brain choice come with them."""
    return set_persona(persona)


def switcher_set_look(kind="", name=""):
    """Switch part of Jarvis's look across the whole app: kind is style (colours), design (the interface design) or hologram (the holographic face — one UI setting among many); name is the look's name."""
    return set_look(kind, name)


TOOLS = {
    "switcher_panel": switcher_panel,
    "switcher_set_brain": switcher_set_brain,
    "switcher_set_persona": switcher_set_persona,
    "switcher_set_look": switcher_set_look,
}
