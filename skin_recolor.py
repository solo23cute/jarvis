"""Skin recolor engine: the UV Scan Skin Maker's 25 skins, ported to Jarvis.

Part of the PolyForge engine work (see docs/POLYFORGE-ENGINE.md).

Faithful Python port of the recolor engine in solo23cute/UV-texture-app
(app/www/index.html), the same engine being ported into PolyForge-3D itself.
The rule, exactly as the original:

  * A pixel counts as FUR when its HSL saturation is > 0.11 and its
    lightness is between 0.14 and 0.90. Fur pixels get the skin's hue,
    with saturation x satMult (capped at 0.95) and lightness x lightMult
    (clamped to 0.06..0.92).
  * Everything else — the white/black "eye islands" (sclera and pupils) and
    any flat grey — is copied through untouched, so eyes survive every skin.
  * The Rainbow Prism skin sweeps the hue across the picture instead:
    hue = ((x / width) * 0.85 + (y / height) * 0.45) % 1.
  * "Original Purple" is a pass-through copy.

All 25 named palettes are transcribed below with their exact numbers.
Works on any PNG texture (the forge's textures, a puffle scan, concept art).
Like the original, working size is capped at 1024 px on the long side so a
full 25-skin set stays quick. Original code only; the UV app is unmodified.
"""
import colorsys
import json
from pathlib import Path

import designer_upgrade

# (id, name, hue, satMult, lightMult, flags) — transcribed from SKINS in
# UV-texture-app app/www/index.html, values unchanged.
SKINS = [
    ("original", "Original Purple", 0.76, 1.00, 1.00, {"original": True}),
    ("fire", "Fire Red", 0.02, 1.45, 0.92, {}),
    ("sunset", "Coral Sunset", 0.07, 1.40, 1.00, {}),
    ("electric", "Electric Gold", 0.13, 1.45, 1.05, {}),
    ("nature", "Clover Green", 0.34, 1.25, 0.96, {}),
    ("mint", "Mint Pastel", 0.46, 1.15, 1.06, {}),
    ("ice", "Frost Blue", 0.56, 1.25, 1.04, {}),
    ("crystal", "Crystal Cyan", 0.52, 1.35, 1.12, {}),
    ("berry", "Berry Pink", 0.91, 1.35, 1.02, {}),
    ("cosmic", "Cosmic Indigo", 0.69, 1.40, 0.72, {}),
    ("shadow", "Shadow Dark", 0.75, 0.45, 0.34, {}),
    ("rainbow", "Rainbow Prism", 0.00, 1.45, 1.02, {"rainbow": True}),
    ("lava", "Lava Orange", 0.05, 1.50, 0.88, {}),
    ("peach", "Peach Cream", 0.09, 1.10, 1.10, {}),
    ("amber", "Amber Honey", 0.11, 1.30, 1.02, {}),
    ("lime", "Lime Zest", 0.22, 1.35, 1.00, {}),
    ("forest", "Forest Deep", 0.30, 1.20, 0.80, {}),
    ("teal", "Teal Wave", 0.48, 1.30, 0.95, {}),
    ("sky", "Sky Blue", 0.58, 1.20, 1.08, {}),
    ("ocean", "Ocean Deep", 0.62, 1.35, 0.85, {}),
    ("violet", "Violet Bloom", 0.78, 1.40, 0.90, {}),
    ("magenta", "Magenta Pop", 0.86, 1.45, 1.00, {}),
    ("rose", "Rose Blush", 0.95, 1.25, 1.05, {}),
    ("slate", "Slate Grey", 0.60, 0.25, 0.55, {}),
    ("neon", "Neon Glow", 0.16, 1.60, 1.15, {}),
]
SKIN_BY_ID = {row[0]: {"id": row[0], "name": row[1], "hue": row[2],
                       "sat_mult": row[3], "light_mult": row[4], **row[5]}
              for row in SKINS}

MAX_SIZE = 1024  # the original caps its working canvas at 1024 px too


def is_fur(r, g, b):
    """The fur test, exactly as the original: saturated and mid-bright."""
    _h, lum, sat = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    return sat > 0.11 and 0.14 < lum < 0.90


def recolor_pixel(r, g, b, skin, x=0, y=0, width=1, height=1):
    """One pixel through one skin. Eye islands come back unchanged."""
    if skin.get("original"):
        return (r, g, b)
    hue, lum, sat = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if not (sat > 0.11 and 0.14 < lum < 0.90):
        return (r, g, b)
    target = skin["hue"]
    if skin.get("rainbow"):
        target = ((x / max(1, width)) * 0.85 + (y / max(1, height)) * 0.45) % 1.0
    new_sat = min(0.95, sat * skin["sat_mult"])
    new_lum = max(0.06, min(0.92, lum * skin["light_mult"]))
    nr, ng, nb = colorsys.hls_to_rgb(target, new_lum, new_sat)
    return (round(nr * 255), round(ng * 255), round(nb * 255))


def recolor_rgba(pixels, width, height, skin_id):
    """Pure-bytes recolor of an RGBA buffer (the testable core)."""
    skin = SKIN_BY_ID.get(str(skin_id or "").lower())
    if skin is None:
        raise ValueError(f"Unknown skin '{skin_id}'. Skins: "
                         + ", ".join(s["id"] for s in SKIN_BY_ID.values()))
    out = bytearray(len(pixels))
    for i in range(0, len(pixels) - 3, 4):
        p = i // 4
        x, y = p % width, p // width
        nr, ng, nb = recolor_pixel(pixels[i], pixels[i + 1], pixels[i + 2],
                                   skin, x, y, width, height)
        out[i], out[i + 1], out[i + 2], out[i + 3] = nr, ng, nb, pixels[i + 3]
    return bytes(out)


def recolor_image(image, skin_id):
    """Recolor a PIL image (any mode) and return a new RGBA image."""
    img = image.convert("RGBA")
    if max(img.size) > MAX_SIZE:
        img.thumbnail((MAX_SIZE, MAX_SIZE))
    data = recolor_rgba(img.tobytes(), img.size[0], img.size[1], skin_id)
    from PIL import Image
    return Image.frombytes("RGBA", img.size, data)


def skin_names():
    return ", ".join(f"{s['name']} ({s['id']})" for s in SKIN_BY_ID.values())


def _load_texture(base, texture):
    """Find a texture PNG inside a project: models/textures/, models/, art/,
    or the project root — first match wins."""
    name = Path(str(texture or "")).name
    for folder in ("models/textures", "models", "art", ""):
        path = (base / folder / name) if folder else (base / name)
        if path.exists() and path.suffix.lower() == ".png":
            return path
    return None


def make_skin_set(project, texture):
    """Tool: make all 25 skins from one texture PNG in the project.

    Saves models/skins/<texture-name>/<skin>.png for every skin, eyes kept.
    """
    try:
        from PIL import Image
    except ImportError:
        return "Making skins needs Pillow on this computer (Jarvis uses it for art too)."
    base = designer_upgrade.project_dir(project)
    src = _load_texture(base, texture)
    if src is None:
        return (f"I can't find a PNG called '{texture}' in this project. "
                "Textures live in models/textures/, models/ or art/.")
    with Image.open(src) as img:
        img.load()
        out_dir = base / "models" / "skins" / src.stem
        out_dir.mkdir(parents=True, exist_ok=True)
        made = []
        for skin in SKIN_BY_ID.values():
            recolor_image(img, skin["id"]).save(out_dir / f"{skin['id']}.png")
            made.append(skin["name"])
    return (f"Made {len(made)} skins from {src.name} in models/skins/{src.stem}/: "
            + ", ".join(made) + ". Fur recolours; white and black eye islands stay "
            "exactly as they were, like the UV Scan Skin Maker.")


def recolor_texture(project, texture, skin):
    """Tool: make ONE skin from a texture (say a skin id, e.g. 'fire')."""
    try:
        from PIL import Image
    except ImportError:
        return "Recoloring needs Pillow on this computer (Jarvis uses it for art too)."
    skin_row = SKIN_BY_ID.get(str(skin or "").lower())
    if skin_row is None:
        return ("I don't know that skin. The 25 skins are: "
                + ", ".join(s["id"] for s in SKIN_BY_ID.values()) + ".")
    base = designer_upgrade.project_dir(project)
    src = _load_texture(base, texture)
    if src is None:
        return f"I can't find a PNG called '{texture}' in this project."
    with Image.open(src) as img:
        img.load()
        out_dir = base / "models" / "skins" / src.stem
        out_dir.mkdir(parents=True, exist_ok=True)
        recolor_image(img, skin_row["id"]).save(out_dir / f"{skin_row['id']}.png")
    return (f"Made the {skin_row['name']} skin from {src.name}: "
            f"models/skins/{src.stem}/{skin_row['id']}.png.")


TOOLS = {
    "make_skin_set": make_skin_set,
    "recolor_texture": recolor_texture,
}
