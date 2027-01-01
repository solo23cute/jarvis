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


class BrainShelfError(Exception):
    """A shelf action could not be done; the message says why, plainly."""


def catalog():
    """The shelf, as a list of plain dicts (copies — safe to show)."""
    return [dict(entry) for entry in CATALOG]


def entry(model_id):
    """One catalog entry by id, or None."""
    return _BY_ID.get(str(model_id or "").strip().lower())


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
            % (model_id, ", ".join(e["id"] for e in CATALOG)))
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
    """
    chosen = entry(model_id)
    if chosen is None:
        raise BrainShelfError(
            "There is no brain called '%s' on the shelf." % model_id)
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
            "%s carries %s" % (pid, _BY_ID[mid]["name"])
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
    """Pick which shelf brain a persona carries on the phone: give the persona and the brain's shelf name (swift-cub, quick-bear, steady-bear, clever-bear, big-bear). The pick is saved; download it with brain_shelf_download."""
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


TOOLS = {
    "brain_shelf_list": brain_shelf_list,
    "brain_shelf_pick": brain_shelf_pick,
    "brain_shelf_download": brain_shelf_download,
}
