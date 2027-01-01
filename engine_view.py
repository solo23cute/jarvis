"""The game engine, visible (item I): watch a game being built.

engine_pipeline.build_game() already builds real games (concept →
design → models → playable page → checklist → store entry → delivery),
but Solo could only read a report afterwards. This module runs the build
on a thread, records every stage as it happens, and serves one status
the PC window and the phone both show: the stages live, the design
picture drawn from the game's own design data (level_render — the same
data that ships inside the game as play/design.json), the concept/title
art flag, the build report, and the delivery actions.

Deliveries:
  * PC install — engine_pipeline.deliver(..., "computer") copies the
    game into ~/Games with a Play launcher.
  * Phone install — the wrapped APK (apk_builder) is served to Jarvis
    Mobile by the existing /api/tablet/apk route; Android shows its own
    Install prompt. This module only reports readiness + the project id.
  * Bear Den Store — STANDING RULE: the send happens ONLY on Solo's tap
    (the send_store() action below, wired to a button she presses).
    Building NEVER sends. On her tap, the official store package is
    made: the wrapped APK + the completed bear-den-entry.json in the
    project's store-package/ folder, marked shared in this state. The
    live store catalog listing itself still goes through the store's
    own catalog step (see docs/POLYFORGE-ENGINE.md) — nothing here
    auto-publishes anywhere.
"""
import json
import os
import shutil
import threading
import time
from pathlib import Path

from config import DATA_ROOT, WORKSPACE

_STATE_FILE = Path(os.environ.get(
    "JARVIS_ENGINE_VIEW", str(DATA_ROOT / "engine_view.json")))
_lock = threading.Lock()
_state = None          # in-memory mirror of the state file
_thread = None

STAGES = [("concept", "Concept picture"), ("design", "Designing the level"),
          ("models", "Forging models"), ("assemble", "Assembling the playable game"),
          ("checklist", "Checking the game against your description"),
          ("storepack", "Whole-game check + store entry"),
          ("deliver", "Packaging and delivery"), ("done", "Finished")]


def _blank():
    return {"running": False, "project": "", "title": "", "genre": "",
            "description": "", "target": "store", "stages": [],
            "report": "", "error": "", "started_at": 0, "finished_at": 0,
            "store_shared": False, "store_shared_at": 0, "deliveries": []}


def _load():
    global _state
    if _state is not None:
        return _state
    try:
        data = json.loads(_STATE_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            _state = data
            return _state
    except Exception:
        pass
    _state = _blank()
    return _state


def _save():
    try:
        _STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        _STATE_FILE.write_text(json.dumps(_state), encoding="utf-8")
    except OSError:
        pass


def _project_dir():
    state = _load()
    if not state.get("project"):
        return None
    base = (WORKSPACE / state["project"]).resolve()
    return base if base.exists() else None


def _design_svg(base):
    """The game's own design, drawn from the data that ships with it."""
    if base is None:
        return ""
    design_path = base / "play" / "design.json"
    if not design_path.exists():
        return ""
    try:
        level = json.loads(design_path.read_text(encoding="utf-8"))
        import level_render
        return level_render.render_svg(level)
    except Exception:
        return ""


def _apk_info(base):
    if base is None:
        return None
    try:
        import apk_builder
        if not apk_builder.available():
            return None
        apk = apk_builder.game_info(base)
    except Exception:
        return None
    if apk is None:
        return None
    return {"name": apk.name, "size_kb": apk.stat().st_size // 1024,
            "project": base.name}


def status():
    """Everything the engine view shows, for the latest build."""
    with _lock:
        state = dict(_load())
    base = _project_dir()
    entry = None
    if base is not None and (base / "bear-den-entry.json").exists():
        try:
            entry = json.loads((base / "bear-den-entry.json").read_text(encoding="utf-8"))
        except Exception:
            entry = None
    state["design_svg"] = _design_svg(base)
    state["has_concept_art"] = bool(base is not None and (base / "art" / "concept.jpg").exists())
    state["playable"] = bool(base is not None and (base / "play" / "index.html").exists())
    state["apk"] = _apk_info(base)
    state["store_entry"] = entry
    return state


def start_build(description, genre="", target="store"):
    """Start a build on a thread; the view polls status() to watch it."""
    global _thread
    with _lock:
        state = _load()
        if state.get("running"):
            return False, "A build is already running — watch it above."
        state.update(_blank())
        state.update({"running": True, "description": str(description or ""),
                      "target": target if target in ("store", "phone", "computer") else "store",
                      "started_at": time.time(),
                      "stages": [{"id": sid, "label": label, "status": "waiting"}
                                 for sid, label in STAGES]})
        _save()

    def mark(stage, label):
        with _lock:
            st = _load()
            seen = False
            for row in st["stages"]:
                if row["id"] == stage:
                    row["status"] = "working"
                    seen = True
                elif row["status"] == "working":
                    row["status"] = "done"
            if not seen:
                st["stages"].append({"id": stage, "label": label, "status": "working"})
            _save()

    def work():
        import engine_pipeline
        try:
            spec = engine_pipeline.parse_description(description)
            title = spec["title"]
            base = engine_pipeline._ensure_project(title, description)
            with _lock:
                st = _load()
                st["project"] = base.name
                st["title"] = title
                st["genre"] = spec["genre"]
                _save()
            report = engine_pipeline.build_game(
                description, target=state_target(), genre_override=genre,
                progress=mark)
            with _lock:
                st = _load()
                st["report"] = report
                for row in st["stages"]:
                    row["status"] = "done"
        except Exception as exc:
            with _lock:
                st = _load()
                st["error"] = str(exc)
                for row in st["stages"]:
                    if row["status"] == "working":
                        row["status"] = "failed"
        finally:
            with _lock:
                st = _load()
                st["running"] = False
                st["finished_at"] = time.time()
                _save()

    def state_target():
        with _lock:
            return _load().get("target", "store")

    _thread = threading.Thread(target=work, daemon=True)
    _thread.start()
    return True, "Build started — watch the stages above."


def install_pc():
    """Install the built game on this PC (~/Games + Play launcher)."""
    base = _project_dir()
    if base is None:
        return False, "No built game yet."
    import engine_pipeline
    with _lock:
        title = _load().get("title") or base.name
    lines = engine_pipeline.deliver(base, {"title": title}, "computer")
    with _lock:
        st = _load()
        st.setdefault("deliveries", []).append(
            {"kind": "pc", "at": time.time(), "detail": " ".join(lines)})
        _save()
    return True, " ".join(lines)


def send_store():
    """HER TAP ONLY: prepare the official Bear Den Store package.

    Wraps the APK, completes the store entry with it, and places entry +
    APK in the project's store-package/ folder — the official package the
    Bear Den Store lists from. Nothing is uploaded or published by this;
    the catalog listing step stays the store's own (docs/POLYFORGE-
    ENGINE.md), and this function runs only when she taps the button.
    """
    base = _project_dir()
    if base is None:
        return False, "No built game yet."
    entry_path = base / "bear-den-entry.json"
    if not entry_path.exists():
        return False, "This build has no store entry yet — build the game first."
    try:
        entry = json.loads(entry_path.read_text(encoding="utf-8"))
    except Exception:
        return False, "The store entry file could not be read."
    apk = _apk_info(base)
    package = base / "store-package"
    package.mkdir(parents=True, exist_ok=True)
    if apk is not None:
        src = base / apk["name"]
        if src.exists():
            shutil.copy2(src, package / apk["name"])
        entry["download"] = apk["name"]
        entry["android"] = "Official APK in this store package (Jarvis engine build)"
    entry["shared_from"] = "Jarvis engine view — sent on Solo's tap"
    (package / "bear-den-entry.json").write_text(
        json.dumps(entry, indent=2), encoding="utf-8")
    entry_path.write_text(json.dumps(entry, indent=2), encoding="utf-8")
    with _lock:
        st = _load()
        st["store_shared"] = True
        st["store_shared_at"] = time.time()
        st.setdefault("deliveries", []).append(
            {"kind": "store", "at": time.time(),
             "detail": f"store package prepared in {package}"})
        _save()
    if apk is not None:
        return True, (f"Sent to your Bear Den Store package: {entry['name']} with its "
                      f"official APK ({apk['name']}, {apk['size_kb']} KB). The package "
                      f"sits in the project's store-package folder, ready for the store.")
    return True, (f"Sent to your Bear Den Store package: {entry['name']} (web game — "
                  "no APK could be wrapped on this machine, so the entry lists the "
                  "web version). The package sits in the project's store-package folder.")


def apply_action(data):
    """One entry point for the web + tablet engine endpoints."""
    action = str(data.get("action", "")).strip()
    if action == "build":
        ok, message = start_build(data.get("description", ""),
                                  genre=str(data.get("genre", "")),
                                  target=str(data.get("target", "store")))
        return ok, message
    if action == "install_pc":
        return install_pc()
    if action == "send_store":
        return send_store()
    return False, "Unknown engine action."


TOOLS = {
    "engine_status": lambda: json.dumps(
        {k: v for k, v in status().items() if k != "design_svg"}, indent=2),
    "engine_build": lambda description, genre="", target="store":
        start_build(description, genre=genre, target=target)[1],
}
