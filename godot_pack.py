"""Godot asset pack: hand a Jarvis-built game to a real engine, ready to import.

Part of the PolyForge engine work (see docs/POLYFORGE-ENGINE.md).

Jarvis is Solo's automated game studio: describe a game and it pictures it,
designs it, forges the models and assembles a playable game. For Solo's
biggest 3D worlds (Armyverse, Super Bear Rush) the runtime is Godot 4 — so
the engine also exports a pack Godot can swallow directly:

    godot-pack/
      project.godot          a minimal Godot 4 project file, named for the game
      README.md              how to open it and where everything goes
      assets/models/*.glb    the forged models (Godot imports GLB natively)
      assets/art/concept.jpg the approved concept picture, when there is one
      design/design.json     the level/world design data (palette, layers, map)

Open the pack folder as a Godot 4 project, or copy its assets/ and design/
into an existing project. Original code only.
"""
import json
import shutil
from pathlib import Path

import designer_upgrade

PROJECT_GODOT = """; Engine configuration file.
; Made by Jarvis (Godot asset pack) — open this folder in Godot 4 to start.
; It's best edited using the editor UI and not directly.

config_version=5

[application]

config/name="{name}"
config/features=PackedStringArray("4.2", "GL Compatibility")

[rendering]

renderer/rendering_method="gl_compatibility"
"""

PACK_README = """# {name} — Godot asset pack

Made by Jarvis from Solo's description. Everything here is original and free
to use in Solo's games.

## What's inside

- `assets/models/` — the game's forged 3D models as **GLB** files. Godot 4
  imports GLB natively: just drag the folder into a Godot project and the
  models appear in the FileSystem dock, ready to drop into a scene.
- `assets/art/concept.jpg` — the approved concept picture the game was
  designed from (when one was made). Handy as a splash image, a backdrop,
  or a texture.
- `design/design.json` — the level/world design data: theme, palette (real
  hex colours), layered scenery, and for builder games the exact map grid.
  Load it from GDScript with `JSON.parse_string(FileAccess.get_file_as_string(...))`.

## To use it

1. Open this folder in Godot 4 as its own project, **or** copy `assets/` and
   `design/` into an existing Godot project.
2. Build your scenes around the models; the design data carries the colours
   and layout the game was built with.

Jarvis built the playable web version of this game too (in the project folder
under `play/`). This pack is how the same game grows into a full 3D Godot
game — Jarvis is the studio, Godot is the stage.
"""


def export_godot_pack(project, out_name=""):
    """Tool: bundle a project's GLB models + design + concept art into a
    Godot 4-ready pack folder inside the project (godot-pack/)."""
    base = designer_upgrade.project_dir(project)
    pack = base / "godot-pack"
    models_dir = pack / "assets" / "models"
    art_dir = pack / "assets" / "art"
    design_dir = pack / "design"
    for folder in (models_dir, art_dir, design_dir):
        folder.mkdir(parents=True, exist_ok=True)
    copied = []
    models_src = base / "models"
    if models_src.exists():
        for glb in sorted(models_src.glob("*.glb")):
            shutil.copy2(glb, models_dir / glb.name)
            copied.append(f"assets/models/{glb.name}")
    concept = base / "art" / "concept.jpg"
    if concept.exists():
        shutil.copy2(concept, art_dir / "concept.jpg")
        copied.append("assets/art/concept.jpg")
    designs = sorted((base / "levels").glob("*.design.json")) if (base / "levels").exists() else []
    design_note = "no design data yet"
    if designs:
        shutil.copy2(designs[-1], design_dir / "design.json")
        copied.append("design/design.json")
        design_note = "design data included"
    name = str(out_name or base.name).replace('"', "")
    (pack / "project.godot").write_text(PROJECT_GODOT.format(name=name), encoding="utf-8")
    (pack / "README.md").write_text(PACK_README.format(name=name), encoding="utf-8")
    manifest = {"game": name, "files": copied, "design": design_note,
                "made_by": "Jarvis Godot asset pack"}
    (pack / "pack.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if not copied:
        return ("Made godot-pack/ with project.godot and a README, but the project "
                "has no models or design yet — forge a model or design a level first, "
                "then export the pack again.")
    return (f"Exported the Godot pack to godot-pack/ ({len(copied)} files: "
            + ", ".join(copied) + "). Open that folder in Godot 4, or copy assets/ "
            "and design/ into an existing Godot project — the GLB models import as-is.")


TOOLS = {
    "export_godot_pack": export_godot_pack,
}
