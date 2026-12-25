"""Model forge: small multi-part 3D models with real materials.

Part of the designer upgrade (see docs/DESIGNER-UPGRADE.md).

What Jarvis had before: the "3d" game genre is a flat-shaded raycast maze,
and the only real 3D models were the MakeHuman people in human_kit/. There
was no way to ask Jarvis for a 3D model of a thing.

The forge builds a model from PARTS — trunk, canopy, roof, wheels — each
part with its own shape, size, place and material (colour + finish), then
exports standard OBJ + MTL files any 3D tool or engine (Blender, Godot,
PolyForge) can open, plus a JSON spec other Jarvis tools can read.

Original code and original model recipes only. Models are simple,
clean low-poly pieces — good game props, not photo-real sculptures.
"""
import json
import math
import re
from pathlib import Path

import concept_art
import designer_upgrade

# finish -> (MTL roughness feel, spoken word). OBJ/MTL carries the colour;
# the finish is recorded in the JSON spec and the MTL comment.
FINISHES = {"matte": "rough, no shine", "gloss": "smooth and shiny",
            "metal": "hard metal shine", "glow": "glows with its own light"}

# Each recipe: parts of (name, shape, size (w,h,d), offset (x,y,z), material).
# Materials are named colours resolved through concept_art.COLOR_WORDS.
RECIPES = {
    "tree": {"name": "Lollipop Tree", "parts": [
        ("trunk", "cylinder", (0.5, 2.2, 0.5), (0, 1.1, 0), "wood brown", "matte"),
        ("canopy low", "sphere", (2.4, 2.0, 2.4), (0, 3.0, 0), "leaf green", "matte"),
        ("canopy top", "sphere", (1.6, 1.4, 1.6), (0, 4.1, 0), "leaf green", "matte"),
        ("fruit dots", "sphere", (0.5, 0.5, 0.5), (0.8, 3.2, 0.6), "red", "gloss"),
    ]},
    "tower": {"name": "Castle Tower", "parts": [
        ("base", "cylinder", (2.6, 4.2, 2.6), (0, 2.1, 0), "grey", "matte"),
        ("battlements", "box", (3.0, 0.6, 3.0), (0, 4.5, 0), "grey", "matte"),
        ("roof", "cone", (2.6, 1.8, 2.6), (0, 5.7, 0), "red", "matte"),
        ("door", "box", (0.8, 1.4, 0.2), (0, 0.7, 1.3), "wood brown", "matte"),
        ("window glow", "box", (0.5, 0.7, 0.2), (0, 3.2, 1.3), "gold", "glow"),
    ]},
    "house": {"name": "Cozy House", "parts": [
        ("walls", "box", (3.2, 2.2, 2.8), (0, 1.1, 0), "cream", "matte"),
        ("roof", "cone", (4.0, 1.6, 3.6), (0, 3.0, 0), "red", "matte"),
        ("door", "box", (0.8, 1.5, 0.2), (0, 0.75, 1.45), "wood brown", "matte"),
        ("window left", "box", (0.7, 0.7, 0.2), (-0.9, 1.4, 1.45), "sky blue", "gloss"),
        ("window right", "box", (0.7, 0.7, 0.2), (0.9, 1.4, 1.45), "sky blue", "gloss"),
        ("chimney", "box", (0.5, 1.2, 0.5), (1.0, 3.4, 0), "grey", "matte"),
    ]},
    "rocket": {"name": "Bear Rocket", "parts": [
        ("body", "cylinder", (1.4, 3.4, 1.4), (0, 2.6, 0), "star white", "gloss"),
        ("nose", "cone", (1.4, 1.4, 1.4), (0, 5.0, 0), "red", "gloss"),
        ("window", "sphere", (0.7, 0.7, 0.7), (0, 3.4, 0.6), "sky blue", "gloss"),
        ("fin left", "box", (0.2, 1.4, 0.9), (-0.85, 1.2, 0), "red", "matte"),
        ("fin right", "box", (0.2, 1.4, 0.9), (0.85, 1.2, 0), "red", "matte"),
        ("fin back", "box", (0.9, 1.4, 0.2), (0, 1.2, -0.85), "red", "matte"),
        ("engine glow", "cylinder", (0.8, 0.5, 0.8), (0, 0.65, 0), "lava orange", "glow"),
    ]},
    "car": {"name": "Den Cruiser", "parts": [
        ("body", "box", (3.4, 0.8, 1.6), (0, 0.75, 0), "red", "gloss"),
        ("cabin", "box", (1.8, 0.7, 1.4), (-0.2, 1.5, 0), "sky blue", "gloss"),
        ("wheel fl", "cylinder", (0.7, 0.4, 0.7), (1.15, 0.35, 0.85), "black", "matte"),
        ("wheel fr", "cylinder", (0.7, 0.4, 0.7), (1.15, 0.35, -0.85), "black", "matte"),
        ("wheel bl", "cylinder", (0.7, 0.4, 0.7), (-1.15, 0.35, 0.85), "black", "matte"),
        ("wheel br", "cylinder", (0.7, 0.4, 0.7), (-1.15, 0.35, -0.85), "black", "matte"),
        ("headlight glow", "box", (0.15, 0.25, 0.4), (1.72, 0.85, 0.45), "gold", "glow"),
    ]},
    "robot": {"name": "Buddy Robot", "parts": [
        ("legs", "box", (1.0, 0.8, 0.6), (0, 0.4, 0), "grey", "metal"),
        ("body", "box", (1.6, 1.4, 0.9), (0, 1.5, 0), "electric blue", "metal"),
        ("head", "box", (1.1, 0.9, 0.9), (0, 2.7, 0), "silver", "metal"),
        ("eye glow", "box", (0.7, 0.2, 0.1), (0, 2.8, 0.46), "cyan glow", "glow"),
        ("arm left", "box", (0.35, 1.2, 0.35), (-1.05, 1.6, 0), "grey", "metal"),
        ("arm right", "box", (0.35, 1.2, 0.35), (1.05, 1.6, 0), "grey", "metal"),
        ("antenna", "cylinder", (0.08, 0.7, 0.08), (0, 3.5, 0), "silver", "metal"),
        ("antenna tip", "sphere", (0.22, 0.22, 0.22), (0, 3.9, 0), "red", "glow"),
    ]},
    "mushroom": {"name": "Giant Mushroom", "parts": [
        ("stem", "cylinder", (1.1, 1.8, 1.1), (0, 0.9, 0), "cream", "matte"),
        ("cap", "sphere", (3.0, 1.6, 3.0), (0, 2.2, 0), "mushroom red", "gloss"),
        ("spot one", "sphere", (0.5, 0.3, 0.5), (0.8, 2.9, 0.4), "bone white", "matte"),
        ("spot two", "sphere", (0.4, 0.25, 0.4), (-0.9, 2.8, -0.3), "bone white", "matte"),
    ]},
    "lamp": {"name": "Street Lamp", "parts": [
        ("post", "cylinder", (0.22, 3.0, 0.22), (0, 1.5, 0), "black", "metal"),
        ("arm", "box", (1.0, 0.15, 0.15), (0.45, 3.0, 0), "black", "metal"),
        ("lamp glow", "sphere", (0.45, 0.45, 0.45), (0.95, 2.85, 0), "gold", "glow"),
        ("base", "cylinder", (0.6, 0.3, 0.6), (0, 0.15, 0), "black", "metal"),
    ]},
}

ALIASES = {"castle": "tower", "spaceship": "rocket", "ship": "rocket", "auto": "car",
           "vehicle": "car", "bot": "robot", "toadstool": "mushroom", "streetlamp": "lamp",
           "street light": "lamp", "home": "house", "cottage": "house"}


def _material(name):
    words = str(name).lower().split()
    hex_value = "#8b93a1"
    for cut in range(len(words)):  # exact name, then shorter suffixes ("mushroom red" -> "red")
        candidate = " ".join(words[cut:])
        if candidate in concept_art.COLOR_WORDS:
            hex_value = concept_art.COLOR_WORDS[candidate]
            break
    return {"name": str(name), "color": hex_value}


def pick_recipe(description):
    text = str(description or "").lower()
    for word, key in ALIASES.items():
        if word in text:
            return key
    for key in RECIPES:
        if key in text:
            return key
    return "house"


def build_model(description):
    """Build a multi-part model spec from words. Pure logic, no files."""
    key = pick_recipe(description)
    recipe = RECIPES[key]
    text = " " + re.sub(r"[^a-z ]", " ", str(description or "").lower()) + " "
    recolor = ""
    for word in sorted(concept_art.COLOR_WORDS, key=len, reverse=True):
        if f" {word} " in text:
            recolor = word
            break
    parts = []
    for name, shape, size, offset, material, finish in recipe["parts"]:
        mat = material
        if recolor and name in ("canopy low", "roof", "body", "cap", "walls"):
            mat = recolor
        parts.append({"name": name, "shape": shape,
                      "size": [float(s) for s in size],
                      "offset": [float(o) for o in offset],
                      "material": _material(mat), "finish": finish})
    return {"name": recipe["name"], "kind": key, "description": str(description or ""),
            "parts": parts,
            "materials": sorted({p["material"]["name"] for p in parts})}


# ---------------------------------------------------------------- geometry
def _box_vertices(size, offset):
    w, h, d = (s / 2 for s in size)
    x, y, z = offset
    corners = [(x + sx * w, y + sy * h, z + sz * d)
               for sy in (-1, 1) for sz in (-1, 1) for sx in (-1, 1)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3), (0, 2, 6, 4)]
    return corners, faces


def _prism_vertices(size, offset, top_scale=1.0, segments=8):
    w, h, d = size
    x, y, z = offset
    verts, faces = [], []
    for ring, scale in ((0.0, 1.0), (h, top_scale)):
        for i in range(segments):
            a = 2 * math.pi * i / segments
            verts.append((x + math.cos(a) * w / 2 * scale, y - h / 2 + ring, z + math.sin(a) * d / 2 * scale))
    for i in range(segments):
        j = (i + 1) % segments
        faces.append((i, j, segments + j, segments + i))
    faces.append(tuple(reversed(range(segments))))
    faces.append(tuple(range(segments, 2 * segments)))
    return verts, faces


def _sphere_vertices(size, offset, bands=5, segments=10):
    w, h, d = size
    x, y, z = offset
    verts, faces = [], []
    for b in range(bands + 1):
        phi = math.pi * b / bands
        for i in range(segments):
            theta = 2 * math.pi * i / segments
            verts.append((x + math.sin(phi) * math.cos(theta) * w / 2,
                          y + math.cos(phi) * h / 2,
                          z + math.sin(phi) * math.sin(theta) * d / 2))
    for b in range(bands):
        for i in range(segments):
            j = (i + 1) % segments
            faces.append((b * segments + i, b * segments + j,
                          (b + 1) * segments + j, (b + 1) * segments + i))
    return verts, faces


def _part_geometry(part):
    shape = part["shape"]
    if shape == "box":
        return _box_vertices(part["size"], part["offset"])
    if shape == "cylinder":
        return _prism_vertices(part["size"], part["offset"], top_scale=1.0)
    if shape == "cone":
        return _prism_vertices(part["size"], part["offset"], top_scale=0.02)
    return _sphere_vertices(part["size"], part["offset"])


def export_obj(model):
    """Render a model spec to (obj_text, mtl_text). Pure logic."""
    obj = [f"# {model['name']} — made by Jarvis model forge",
           f"mtllib {designer_upgrade._slug(model['name'])}.mtl"]
    mtl, v_offset = [], 0
    seen_materials = set()
    for part in model["parts"]:
        mat = part["material"]
        mat_id = designer_upgrade._slug(mat["name"] + " " + part["finish"])
        if mat_id not in seen_materials:
            seen_materials.add(mat_id)
            r, g, b = concept_art.hex_to_rgb(mat["color"])
            mtl += [f"newmtl {mat_id}", f"Kd {r / 255:.3f} {g / 255:.3f} {b / 255:.3f}",
                    f"# finish: {part['finish']} ({FINISHES.get(part['finish'], '')})", ""]
        verts, faces = _part_geometry(part)
        obj.append(f"# part: {part['name']} ({part['shape']})")
        obj.append(f"usemtl {mat_id}")
        obj += [f"v {x:.3f} {y:.3f} {z:.3f}" for x, y, z in verts]
        obj += ["f " + " ".join(str(v_offset + idx + 1) for idx in face) for face in faces]
        v_offset += len(verts)
    return "\n".join(obj) + "\n", "\n".join(mtl) + "\n"


def describe_model(model):
    pieces = ", ".join(f"a {p['shape']} {p['name']} in {p['material']['name']}" for p in model["parts"])
    return (f"{model['name']}: {len(model['parts'])} parts — {pieces}. "
            f"Materials: {', '.join(model['materials'])}.")


def make_3d_model(project, description):
    """Tool: forge a multi-part 3D model and save OBJ + MTL + JSON spec."""
    base = designer_upgrade.project_dir(project)
    model = build_model(description)
    folder = base / "models"
    folder.mkdir(exist_ok=True)
    slug = designer_upgrade._slug(model["name"])
    obj_text, mtl_text = export_obj(model)
    (folder / f"{slug}.obj").write_text(obj_text, encoding="utf-8")
    (folder / f"{slug}.mtl").write_text(mtl_text, encoding="utf-8")
    (folder / f"{slug}.json").write_text(json.dumps(model, indent=2), encoding="utf-8")
    return (f"Forged models/{slug}.obj (+ .mtl and .json). " + describe_model(model) +
            " Open the OBJ in Blender, Godot or PolyForge to use it in a game.")


TOOLS = {
    "make_3d_model": make_3d_model,
}
