"""Brain shelf: a phone brain Solo picks and downloads herself.

From Solo's Jarvis-others research (2026-12-30, top-5 #3; approved
2026-12-31): the PocketPal pattern — Jarvis Mobile gains a **brain
shelf**: a short catalog of small local models, each labelled in
plain words, sized for her Galaxy A17. She taps one, it downloads
once, and from then on that persona can hold a real offline
conversation on the phone — no PC, no signal. Each persona can hold
a different shelf pick, exactly like PocketPal's Pals.

What is real here, and what is not — stated plainly:

- REAL: the catalog (small free GGUF models, Apache/MIT-licensed
  families, from their official Hugging Face repos), the per-persona
  picks (saved in ~/.jarvis/brain_shelf.json, env override
  JARVIS_BRAIN_SHELF), the fit check against the phone's memory, and
  the download itself — `download()` streams the model file into
  ~/.jarvis/phone_brains/ (env override JARVIS_BRAIN_SHELF_DIR) with
  a free-space check first, the same pattern get_model.py uses for
  the PC brain. The mobile app carries the same catalog and picks in
  its own store (see mobile/app/src/main/assets/index.html, "BRAIN
  SHELF"), so the pick she makes on the phone and the pick recorded
  here are the same list of brains.
- NOT YET REAL: the on-device inference runtime. Nothing in this
  module — or in the Android app today — runs a GGUF model on the
  phone; the app has no llama.cpp-style runtime wired in. A
  downloaded brain file is *ready* for that runtime, and the shelf
  never claims a pick is "thinking" until a runtime exists. Wiring
  the runtime is a separate, later build; this module's job is the
  shelf: catalog, picks, fit, download, and honest status.

The picks also feed the brain connector's world: a persona's shelf
pick is a *phone* brain. On the PC the same persona keeps thinking
through brain_connector / the built-in brains — the shelf never
rewrites PC settings behind Solo's back.

Free only: every model below is a free download from its makers'
own repo, no account, no key. Sizes are the makers' published file
sizes, rounded — the fit check stays conservative on purpose.
"""
import json
import os
import shutil
import threading
import urllib.error
import urllib.request
from pathlib import Path

_LOCK = threading.RLock()

# The phone: Solo's Galaxy A17. It ships in 4/6/8 GB variants, so the
# fit check assumes the smallest — a brain that fits the 4 GB phone
# fits hers whichever one she has. A running model needs its file
# size plus room to think (context + runtime), and Android keeps a
# large share for itself: the shelf allows a model at most ~55% of
# the assumed RAM.
PHONE_RAM_GB = 4.0
_FIT_SHARE = 0.55

# id, display name, plain-words label, what-it-is-like, repo, file,
# approx size in GB. GGUF Q4_K_M builds — the size/quality sweet spot
# every local-brain app uses.
CATALOG = [
    {
        "id": "swift-cub",
        "name": "Qwen2.5 0.5B",
        "label": "Tiny and quick",
        "blurb": "Answers fast and keeps it simple. Good for quick "
                 "questions, reminders and small talk.",
        "repo": "Qwen/Qwen2.5-0.5B-Instruct-GGUF",
        "filename": "qwen2.5-0.5b-instruct-q4_k_m.gguf",
        "size_gb": 0.4,
    },
    {
        "id": "quick-bear",
        "name": "Llama 3.2 1B",
        "label": "Fast and light",
        "blurb": "Everyday chat that still feels snappy on the phone.",
        "repo": "bartowski/Llama-3.2-1B-Instruct-GGUF",
        "filename": "Llama-3.2-1B-Instruct-Q4_K_M.gguf",
        "size_gb": 0.8,
    },
    {
        "id": "steady-bear",
        "name": "Qwen2.5 1.5B",
        "label": "A step smarter, still light",
        "blurb": "Better answers and longer memory for the chat, "
                 "without slowing the phone down.",
        "repo": "Qwen/Qwen2.5-1.5B-Instruct-GGUF",
        "filename": "qwen2.5-1.5b-instruct-q4_k_m.gguf",
        "size_gb": 1.0,
    },
    {
        "id": "clever-bear",
        "name": "Qwen2.5 3B",
        "label": "Smarter — bigger download",
        "blurb": "The best thinking that comfortably fits this phone. "
                 "Slower to answer, worth it for real questions.",
        "repo": "Qwen/Qwen2.5-3B-Instruct-GGUF",
        "filename": "qwen2.5-3b-instruct-q4_k_m.gguf",
        "size_gb": 1.9,
    },
    {
        "id": "big-bear",
        "name": "Phi-3.5 mini 3.8B",
        "label": "Smartest on the shelf — tight on this phone",
        "blurb": "The strongest brain here, but it crowds a 4 GB "
                 "phone: it may run slowly or not at all. Pick it "
                 "only to try.",
        "repo": "bartowski/Phi-3.5-mini-instruct-GGUF",
        "filename": "Phi-3.5-mini-instruct-Q4_K_M.gguf",
        "size_gb": 2.4,
    },
]

_BY_ID = {entry["id"]: entry for entry in CATALOG}

# ---------------------------------------------------------------- desktop shelf
#
# The PC shelf (added with the own-window fix, 2027-01-01): Solo asked
# for a lot more brains — Jarvis has a ton of personas, so the shelf
# should not stop at five small phone brains. These are desktop-sized
# GGUF brains for her PC (RTX 1660 Ti, 6 GB of video memory), in the
# same pattern as the phone shelf: free downloads from the makers' own
# Hugging Face repos (official Qwen repos, and bartowski's GGUF builds
# of openly licensed models — the same source the phone shelf uses),
# Q4_K_M builds, plain-words labels, honest fit marks.
#
# A desktop pick is a *PC* brain: it downloads into Jarvis's own model
# folder (model_profiles.MODEL_DIR — the folder own_brain.py thinks
# with), so a downloaded desktop brain is one the own brain can
# actually load, and the switcher can point a persona at it. Phone
# picks and PC picks are recorded in the same per-persona pick store;
# a persona's pick names a brain, and each side downloads it into its
# own folder.
#
# Fit rule, conservative like the phone's: the model file plus room
# for context and the runtime may use at most ~85% of the video
# memory. Over that is "tight" — listed honestly, never hidden.
DESKTOP_VRAM_GB = 6.0
_DESKTOP_FIT_SHARE = 0.85

DESKTOP_CATALOG = [
    {
        "id": "coder-bear-7b",
        "name": "Qwen2.5-Coder 7B",
        "label": "The coding brain — Jarvis's recommended own brain",
        "blurb": "The model Jarvis's own brain recommends for this "
                 "PC: strong at code and everyday thinking, and it "
                 "fits the 6 GB graphics card with room to spare.",
        "repo": "Qwen/Qwen2.5-Coder-7B-Instruct-GGUF",
        "filename": "qwen2.5-coder-7b-instruct-q4_k_m.gguf",
        "size_gb": 4.7,
        "platform": "desktop",
    },
    {
        "id": "wise-bear-7b",
        "name": "Qwen2.5 7B",
        "label": "The all-rounder",
        "blurb": "Qwen's general 7B: questions, writing, planning "
                 "and chat. A good everyday brain for any persona.",
        "repo": "Qwen/Qwen2.5-7B-Instruct-GGUF",
        "filename": "qwen2.5-7b-instruct-q4_k_m.gguf",
        "size_gb": 4.7,
        "platform": "desktop",
    },
    {
        "id": "big-bear-8b",
        "name": "Llama 3.1 8B",
        "label": "Meta's 8B — a touch bigger",
        "blurb": "Meta's Llama 3.1 at 8B: strong general thinking "
                 "and long context. The biggest brain that still "
                 "fits this graphics card comfortably.",
        "repo": "bartowski/Meta-Llama-3.1-8B-Instruct-GGUF",
        "filename": "Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf",
        "size_gb": 4.9,
        "platform": "desktop",
    },
    {
        "id": "swift-bear-7b",
        "name": "Mistral 7B v0.3",
        "label": "Quick and direct",
        "blurb": "Mistral's 7B: fast, plain-spoken answers. Good "
                 "for personas that should get to the point.",
        "repo": "bartowski/Mistral-7B-Instruct-v0.3-GGUF",
        "filename": "Mistral-7B-Instruct-v0.3-Q4_K_M.gguf",
        "size_gb": 4.4,
        "platform": "desktop",
    },
    {
        "id": "thinker-bear-7b",
        "name": "DeepSeek R1 Distill 7B",
        "label": "The deep thinker",
        "blurb": "A reasoning brain: it thinks step by step before "
                 "answering, so it is slower but stronger on hard "
                 "problems, maths and logic.",
        "repo": "bartowski/DeepSeek-R1-Distill-Qwen-7B-GGUF",
        "filename": "DeepSeek-R1-Distill-Qwen-7B-Q4_K_M.gguf",
        "size_gb": 4.7,
        "platform": "desktop",
    },
    {
        "id": "handy-bear-3b",
        "name": "Llama 3.2 3B",
        "label": "Smaller fallback — light and fast",
        "blurb": "The fallback for a busy or tight PC: half the "
                 "download of the 7B brains, quick answers, gentler "
                 "thinking. Also the own brain's small fallback.",
        "repo": "bartowski/Llama-3.2-3B-Instruct-GGUF",
        "filename": "Llama-3.2-3B-Instruct-Q4_K_M.gguf",
        "size_gb": 2.0,
        "platform": "desktop",
    },
    {
        "id": "giant-bear-14b",
        "name": "Qwen2.5-Coder 14B",
        "label": "Too big for this graphics card — tight",
        "blurb": "The strongest coder here, but its file alone is "
                 "bigger than this PC's 6 GB of video memory: it "
                 "would crawl from system RAM or fail to load. "
                 "Listed so the boundary is honest; pick a 7B "
                 "instead on this machine.",
        "repo": "Qwen/Qwen2.5-Coder-14B-Instruct-GGUF",
        "filename": "qwen2.5-coder-14b-instruct-q4_k_m.gguf",
        "size_gb": 9.0,
        "platform": "desktop",
    },
]

_DESKTOP_BY_ID = {entry["id"]: entry for entry in DESKTOP_CATALOG}
_ALL_BY_ID = dict(_BY_ID)
_ALL_BY_ID.update(_DESKTOP_BY_ID)


def desktop_catalog():
    """The desktop shelf, as a list of plain dicts (copies)."""
    return [dict(entry) for entry in DESKTOP_CATALOG]


def all_entries():
    """Every brain on either shelf (phone first, then desktop)."""
    return [dict(entry) for entry in CATALOG + DESKTOP_CATALOG]


def fits_desktop(model_entry, vram_gb=DESKTOP_VRAM_GB):
    """'fits' / 'tight' for a catalog entry on the PC's graphics card.

    Conservative like the phone check: the model file may use at
    most _DESKTOP_FIT_SHARE of the video memory, leaving room for
    context and the runtime.
    """
    return "fits" if model_entry["size_gb"] <= vram_gb * _DESKTOP_FIT_SHARE \
        else "tight"


def _entry_anywhere(model_id):
    """A catalog entry from either shelf by id, or None."""
    return _ALL_BY_ID.get(str(model_id or "").strip().lower())


class BrainShelfError(Exception):
    """A shelf action could not be done; the message says why, plainly."""


def catalog():
    """The shelf, as a list of plain dicts (copies — safe to show)."""
    return [dict(entry) for entry in CATALOG]


def entry(model_id):
    """One catalog entry by id (either shelf), or None."""
    return _entry_anywhere(model_id)


def download_url(model_entry):
    return "https://huggingface.co/%s/resolve/main/%s" % (
        model_entry["repo"], model_entry["filename"])


def fits_phone(model_entry, ram_gb=PHONE_RAM_GB):
    """'fits' / 'tight' for a catalog entry on the phone.

    Conservative on purpose: the model file may use at most _FIT_SHARE
    of the assumed RAM. 'tight' brains are listed honestly, never
    hidden — Solo decides.
    """
    return "fits" if model_entry["size_gb"] <= ram_gb * _FIT_SHARE else "tight"


# ------------------------------------------------------------------ settings

def settings_path():
    override = (os.environ.get("JARVIS_BRAIN_SHELF") or "").strip()
    if override:
        return Path(override)
    return Path.home() / ".jarvis" / "brain_shelf.json"


def models_dir():
    override = (os.environ.get("JARVIS_BRAIN_SHELF_DIR") or "").strip()
    if override:
        return Path(override)
    return Path.home() / ".jarvis" / "phone_brains"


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


def picks():
    """{persona id: model id} — the brain each persona carries on the phone."""
    raw = _load_settings().get("picks")
    if not isinstance(raw, dict):
        return {}
    return {str(k).strip().lower(): str(v).strip().lower()
            for k, v in raw.items() if entry(v)}


def pick_for(persona=""):
    """The catalog entry a persona carries on the phone, or None."""
    pid = str(persona or "").strip().lower()
    chosen = picks().get(pid)
    return entry(chosen) if chosen else None


def set_pick(persona, model_id):
    """Record a persona's shelf pick. Returns the catalog entry.

    Raises BrainShelfError for an unknown model id — a pick must
    always name a real brain on the shelf.
    """
    pid = str(persona or "").strip().lower()
    chosen = entry(model_id)
    if not pid:
        raise BrainShelfError("Name the persona the pick is for.")
    if chosen is None:
        raise BrainShelfError(
            "There is no brain called '%s' on the shelf. The shelf has: %s."
            % (model_id, ", ".join(e["id"] for e in CATALOG + DESKTOP_CATALOG)))
    data = _load_settings()
    saved = data.get("picks") if isinstance(data.get("picks"), dict) else {}
    saved[pid] = chosen["id"]
    data["picks"] = saved
    _save_settings(data)
    return chosen


# ----------------------------------------------------------------- downloads

def local_path(model_entry):
    return models_dir() / model_entry["filename"]


def is_downloaded(model_entry):
    """True when the brain's file is here and about the right size."""
    path = local_path(model_entry)
    try:
        size = path.stat().st_size
    except OSError:
        return False
    expected = model_entry["size_gb"] * (1024 ** 3)
    return size >= expected * 0.9


def download(model_id, opener=None):
    """Download a brain once, into the phone-brains folder.

    Streams the file (these are hundreds of MB — never held in
    memory), checks free space first, and skips a brain that is
    already here. Returns the local Path. Raises BrainShelfError
    with a plain message when it cannot be done. `opener` is a test
    seam: a callable(url) -> readable binary stream.

    Phone brains only — desktop brains have their own folder and
    their own download (download_desktop below).
    """
    chosen = _BY_ID.get(str(model_id or "").strip().lower())
    if chosen is None:
        raise BrainShelfError(
            "There is no phone brain called '%s' on the shelf." % model_id)
    target = local_path(chosen)
    if is_downloaded(chosen):
        return target
    folder = models_dir()
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise BrainShelfError("Cannot make the brain folder %s (%s)."
                              % (folder, exc))
    need = int(chosen["size_gb"] * (1024 ** 3) * 1.1)
    try:
        free = shutil.disk_usage(str(folder)).free
    except OSError:
        free = need
    if free < need:
        raise BrainShelfError(
            "Not enough free space for %s (needs about %.1f GB). "
            "Free some space, or pick a smaller brain."
            % (chosen["name"], chosen["size_gb"]))
    url = download_url(chosen)
    tmp = target.with_suffix(target.suffix + ".part")
    try:
        stream = opener(url) if opener else urllib.request.urlopen(url)
        with stream, open(tmp, "wb") as out:
            shutil.copyfileobj(stream, out, length=1024 * 256)
        os.replace(tmp, target)
    except (urllib.error.URLError, ConnectionError, OSError) as exc:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise BrainShelfError("The download of %s did not finish (%s). "
                              "Nothing was saved; try again on a good "
                              "connection." % (chosen["name"], exc))
    return target


# ------------------------------------------------------- desktop downloads

def desktop_models_dir():
    """Jarvis's own model folder — where the own brain thinks from."""
    try:
        import model_profiles
        return Path(model_profiles.MODEL_DIR)
    except Exception:
        return models_dir()


def desktop_local_path(model_entry):
    return desktop_models_dir() / model_entry["filename"]


def is_downloaded_desktop(model_entry):
    """True when a desktop brain's file is in Jarvis's model folder."""
    path = desktop_local_path(model_entry)
    try:
        size = path.stat().st_size
    except OSError:
        return False
    expected = model_entry["size_gb"] * (1024 ** 3)
    return size >= expected * 0.9


def download_desktop(model_id, opener=None):
    """Download a desktop brain once, into Jarvis's own model folder.

    Same contract as download(): streamed, free-space checked,
    skipped when already here, BrainShelfError with a plain message
    when it cannot be done. `opener` is the same test seam.
    """
    chosen = _DESKTOP_BY_ID.get(str(model_id or "").strip().lower())
    if chosen is None:
        raise BrainShelfError(
            "There is no desktop brain called '%s' on the shelf." % model_id)
    target = desktop_local_path(chosen)
    if is_downloaded_desktop(chosen):
        return target
    folder = desktop_models_dir()
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise BrainShelfError("Cannot make the brain folder %s (%s)."
                              % (folder, exc))
    need = int(chosen["size_gb"] * (1024 ** 3) * 1.1)
    try:
        free = shutil.disk_usage(str(folder)).free
    except OSError:
        free = need
    if free < need:
        raise BrainShelfError(
            "Not enough free space for %s (needs about %.1f GB). "
            "Free some space, or pick a smaller brain."
            % (chosen["name"], chosen["size_gb"]))
    url = download_url(chosen)
    tmp = target.with_suffix(target.suffix + ".part")
    try:
        stream = opener(url) if opener else urllib.request.urlopen(url)
        with stream, open(tmp, "wb") as out:
            shutil.copyfileobj(stream, out, length=1024 * 256)
        os.replace(tmp, target)
    except (urllib.error.URLError, ConnectionError, OSError) as exc:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise BrainShelfError("The download of %s did not finish (%s). "
                              "Nothing was saved; try again on a good "
                              "connection." % (chosen["name"], exc))
    return target


# --------------------------------------------------------------------- tools

def _status_line(model_entry):
    state = "downloaded" if is_downloaded(model_entry) else "not downloaded"
    return ("- %s (%s) — %s. About %.1f GB, %s on the phone. %s."
            % (model_entry["name"], model_entry["id"], model_entry["label"],
               model_entry["size_gb"], fits_phone(model_entry), state))


def brain_shelf_list():
    """Show the brain shelf: the small downloadable phone brains with plain-words labels and sizes, which ones are downloaded, and which persona carries which brain. Downloads are free, once, from the models' own repos."""
    lines = ["The brain shelf — small brains for the phone, sized for "
             "your Galaxy A17 (checked against a 4 GB phone to be safe):"]
    lines.extend(_status_line(e) for e in CATALOG)
    chosen = picks()
    if chosen:
        lines.append("Picks: " + ", ".join(
            "%s carries %s" % (pid, _ALL_BY_ID[mid]["name"])
            for pid, mid in sorted(chosen.items())) + ".")
    else:
        lines.append("Picks: none yet — every persona uses the phone's "
                     "built-in smarts until you pick a brain for it.")
    lines.append("Honest note: a downloaded brain is ready to think, but "
                 "the phone app's on-device runtime is a later build — "
                 "today the shelf, the picks and the downloads are real, "
                 "and no pick is claimed to be thinking yet.")
    return "\n".join(lines)


def brain_shelf_pick(persona="", model=""):
    """Pick which shelf brain a persona carries: give the persona and the brain's shelf name — a phone brain (swift-cub, quick-bear, steady-bear, clever-bear, big-bear) or a desktop brain (coder-bear-7b, wise-bear-7b, big-bear-8b, swift-bear-7b, thinker-bear-7b, handy-bear-3b, giant-bear-14b). Any persona can carry any brain; the pick is saved per persona. Download phone brains with brain_shelf_download and desktop brains with brain_shelf_desktop_download."""
    try:
        chosen = set_pick(persona, model)
    except BrainShelfError as exc:
        return str(exc)
    state = "already downloaded" if is_downloaded(chosen) else "not downloaded yet"
    who = str(persona or "").strip().lower()
    display = who.capitalize()
    try:
        import personas
        found = personas.get_persona(who)
        if found:
            display = found["name"]
    except Exception:
        pass
    return ("%s will carry %s on the phone (%s, about %.1f GB, %s). "
            "The pick is saved."
            % (display, chosen["name"], chosen["label"],
               chosen["size_gb"], state))


def brain_shelf_download(model=""):
    """Download a shelf brain once to this computer's phone-brains folder (free, from the model's own repo), ready to copy to the phone. Give the brain's shelf name (swift-cub, quick-bear, steady-bear, clever-bear, big-bear)."""
    chosen = entry(model)
    if chosen is None:
        return ("Name a brain on the shelf: %s."
                % ", ".join(e["id"] for e in CATALOG))
    if is_downloaded(chosen):
        return "%s is already downloaded at %s." % (chosen["name"], local_path(chosen))
    try:
        path = download(chosen["id"])
    except BrainShelfError as exc:
        return str(exc)
    return ("Downloaded %s (about %.1f GB) to %s. Copy it to the phone "
            "to finish the pick there." % (chosen["name"], chosen["size_gb"], path))


def _desktop_status_line(model_entry):
    state = "downloaded" if is_downloaded_desktop(model_entry) \
        else "not downloaded"
    return ("- %s (%s) — %s. About %.1f GB, %s on this PC's graphics "
            "card. %s."
            % (model_entry["name"], model_entry["id"],
               model_entry["label"], model_entry["size_gb"],
               fits_desktop(model_entry), state))


def brain_shelf_desktop_list():
    """Show the desktop brain shelf: the bigger downloadable brains for this PC (sized for a 6 GB graphics card), which ones are downloaded into Jarvis's own model folder, and which persona carries which brain. Downloads are free, once, from the models' own repos."""
    lines = ["The desktop brain shelf — brains for this PC, checked "
             "against its 6 GB graphics card:"]
    lines.extend(_desktop_status_line(e) for e in DESKTOP_CATALOG)
    lines.append("A downloaded desktop brain lands in Jarvis's own "
                 "model folder, where his own brain can load it; "
                 "point a persona at it with the brain switcher.")
    return "\n".join(lines)


def brain_shelf_desktop_download(model=""):
    """Download a desktop shelf brain once into Jarvis's own model folder on this PC (free, from the model's own repo), so Jarvis's own brain can think with it. Give the brain's shelf name (coder-bear-7b, wise-bear-7b, big-bear-8b, swift-bear-7b, thinker-bear-7b, handy-bear-3b, giant-bear-14b)."""
    chosen = _DESKTOP_BY_ID.get(str(model or "").strip().lower())
    if chosen is None:
        return ("Name a desktop brain on the shelf: %s."
                % ", ".join(e["id"] for e in DESKTOP_CATALOG))
    if is_downloaded_desktop(chosen):
        return "%s is already downloaded at %s." % (
            chosen["name"], desktop_local_path(chosen))
    try:
        path = download_desktop(chosen["id"])
    except BrainShelfError as exc:
        return str(exc)
    return ("Downloaded %s (about %.1f GB) to %s. Jarvis's own brain "
            "can think with it now — pick it in the brain switcher."
            % (chosen["name"], chosen["size_gb"], path))


TOOLS = {
    "brain_shelf_list": brain_shelf_list,
    "brain_shelf_pick": brain_shelf_pick,
    # brain_shelf_download / brain_shelf_desktop_download are
    # deliberately NOT agent tools (Solo's bar, 2027-01-02): every
    # brain is built into Jarvis, and Jarvis must never decide on his
    # own to download a model. Downloads happen only through the
    # clearly-labelled optional-extra route — the switcher panel's
    # Advanced section — where a person asks on purpose.
    "brain_shelf_desktop_list": brain_shelf_desktop_list,
}
