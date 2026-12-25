"""Designer upgrade: picture first, then the level, for Solo's games.

Part of the designer upgrade (see docs/DESIGNER-UPGRADE.md).

Why: the old level designer (level_designer.py) picked a theme from a fixed
list and rolled dice for the layout, so the world often did not match what
Solo described, and the colours were colour *names*, not a real palette.

New flow:
  1. Solo describes the world. Jarvis makes a concept picture of it
     (concept_art.py, free Pollinations images) and reads the picture's real
     colours back out of it.
  2. Solo looks at the picture. "Redo the picture" makes another take with a
     new seed. Nothing is built until Solo likes the picture.
  3. Jarvis designs the level FROM the picture's spec: the extracted palette
     (real hex colours), layered scenery (background / midground /
     foreground), and denser detail placement, for phone and PC targets.
     The level keeps every field level_designer already used, so old exports
     and loaders keep working.
  4. Solo can place the approved picture inside the finished game as its
     title art or backdrop (build_picture_game).

Original code only. Levels are design data that match the approved picture's
palette, zones and mood — not pixel-perfect copies of the picture.
"""
import json
import random
import re
from pathlib import Path

import concept_art
import level_designer
from config import WORKSPACE

TARGETS = {
    # Both targets get the full layered look. The phone profile only caps how
    # many detail pieces show at once, so it stays smooth on Solo's devices.
    "phone": {"label": "phone", "detail_per_segment": 7, "max_on_screen": 26},
    "pc": {"label": "computer", "detail_per_segment": 10, "max_on_screen": 48},
}


def _slug(name):
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(name or "").strip()).strip("-").lower()
    if not slug:
        raise ValueError("Name is empty after cleaning.")
    return slug


def project_dir(project):
    """Same workspace guard as tools._project_dir (kept local to avoid an
    import cycle: tools.py imports this module to merge its TOOLS)."""
    path = (WORKSPACE / _slug(project)).resolve()
    if WORKSPACE not in path.parents and path != WORKSPACE:
        raise ValueError("Project path escapes the workspace.")
    if not path.exists():
        raise FileNotFoundError(f"No project called '{project}'. Use list_projects to see them.")
    return path


def theme_key_from_description(description):
    """Pick the closest built-in theme for a free-word description."""
    text = str(description or "").lower()
    for key, theme in level_designer.THEMES.items():
        words = [key, theme["name"].lower()] + [s.lower() for s in theme["scenery"]]
        if any(w in text for w in words):
            return key
    return level_designer._theme_key(description)


def image_spec(description, palette_hex, image_rel="", seed=1):
    """The design spec a level is built from: palette, mood, zones, source."""
    key = theme_key_from_description(description)
    theme = level_designer.THEMES[key]
    palette = concept_art.expand_palette(palette_hex, count=6)
    return {
        "description": str(description or ""),
        "theme_key": key,
        "theme_name": theme["name"],
        "palette_hex": palette,
        "palette_words": concept_art.palette_words(palette),
        "mood": theme["mood"],
        "zones": list(theme["scenery"]),
        "concept_image": image_rel,
        "seed": int(seed),
    }


def _layers_for(theme, spec, rng, profile):
    """Layered scenery for one stretch of level: far, middle and near pieces,
    coloured from the picture's palette, denser than the old single pick."""
    scenery = list(theme["scenery"])
    per = profile["detail_per_segment"]
    background = rng.sample(scenery, min(2, len(scenery)))
    midground = [rng.choice(scenery) for _ in range(max(2, per // 3))]
    foreground = [rng.choice(theme["obstacles"]) for _ in range(max(1, per // 4))]
    return {
        "background": {"pieces": background, "color": spec["palette_hex"][0]},
        "midground": {"pieces": midground, "color": spec["palette_hex"][min(1, len(spec["palette_hex"]) - 1)]},
        "foreground": {"pieces": foreground, "color": spec["palette_hex"][min(2, len(spec["palette_hex"]) - 1)]},
        "detail_count": 2 + len(midground) + len(foreground),
    }


def enrich_level(level, spec, target="phone"):
    """Add the picture-driven design data to a level_designer level.

    Every field the old designer produced is kept untouched; the upgrade only
    ADDS fields (palette_hex, art, layers, target), so older exports, the
    fairness check and other loaders keep working on enriched levels.
    """
    profile = TARGETS.get(str(target or "phone").lower(), TARGETS["phone"])
    theme = level_designer.THEMES[level.get("theme_key") or theme_key_from_description(spec["description"])]
    rng = random.Random(f"layers-{spec['description']}-{level.get('difficulty')}")
    out = dict(level)
    out["palette_hex"] = list(spec["palette_hex"])
    out["design_source"] = "concept-image"
    out["art"] = {"concept_image": spec["concept_image"], "palette_words": spec["palette_words"],
                  "mood": spec["mood"], "description": spec["description"]}
    out["target"] = {"name": profile["label"], "max_on_screen": profile["max_on_screen"]}
    if out.get("kind") == "runner":
        for seg in out.get("segments", []):
            seg["layers"] = _layers_for(theme, spec, rng, profile)
    elif out.get("kind") == "city":
        for block in out.get("blocks", []):
            block["layers"] = _layers_for(theme, spec, rng, profile)
    else:
        for zone in out.get("zones", []):
            zone["layers"] = _layers_for(theme, spec, rng, profile)
    out["valid"] = level_designer.validate_level(out)
    return out


def design_from_spec(description, game="Candy Rush", difficulty="normal",
                     palette_hex=None, image_rel="", seed=1, target="phone"):
    """Build an enriched level from words + a palette (no network needed)."""
    key = theme_key_from_description(description)
    level = level_designer.design_special_level(game, key, difficulty, seed=seed)
    if not palette_hex:
        theme = level_designer.THEMES[key]
        named = [concept_art.COLOR_WORDS.get(c, "") for c in theme["palette"]]
        palette_hex = [c for c in named if c] or concept_art.palette_from_description(description)
    spec = image_spec(description, palette_hex, image_rel=image_rel, seed=seed)
    return enrich_level(level, spec, target=target), spec


def _save_design(base, level):
    levels_dir = base / "levels"
    levels_dir.mkdir(exist_ok=True)
    name = _slug(level["theme"] + " " + level["game"])
    path = levels_dir / f"{name}.design.json"
    path.write_text(json.dumps(level, indent=2), encoding="utf-8")
    return path


def describe_design(level, spec):
    """Spoken-friendly summary of a picture-first design."""
    lines = [f"{level['theme']} for {level['game']} ({level['difficulty']}), designed from "
             f"the picture. Colours: {spec['palette_words']} "
             f"({', '.join(level['palette_hex'][:3])}...). Mood: {level['mood']}."]
    lines.append(level_designer.describe_level(level).split("\n", 1)[-1])
    lines.append("Every stretch now has three layers — a background, a middle and a "
                 "foreground — so the world looks full instead of flat blocks, on "
                 "phone and computer both.")
    return "\n".join(lines)


def design_picture_level(project, description, game="Candy Rush", difficulty="normal", target="phone"):
    """Tool: picture first, then design the level from the approved picture.

    Uses the project's saved concept picture when one exists (make one with
    concept_image, redo it until it looks right); otherwise works from the
    palette in Solo's words so the design never blocks.
    """
    base = project_dir(project)
    record = {}
    record_path = base / "art" / "concept.json"
    if record_path.exists():
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            record = {}
    palette = record.get("palette_hex") or None
    image_rel = record.get("image", "") if record.get("image") else ""
    level, spec = design_from_spec(description or record.get("description", ""),
                                   game=game, difficulty=difficulty, palette_hex=palette,
                                   image_rel=image_rel, seed=record.get("seed", 1), target=target)
    path = _save_design(base, level)
    note = ("from your approved picture" if image_rel else
            "from your words (no picture saved yet — say 'make a concept picture' first if you want one)")
    return (f"Designed {note} and saved it to levels/{path.name}.\n"
            + describe_design(level, spec))


def redo_concept_picture(project, description=""):
    """Tool: another take on the concept picture, with a fresh seed.

    The redo loop Solo asked for: keep redoing until the picture matches the
    world in your head, then design from it. Nothing is built from a picture
    until you say it looks right.
    """
    base = project_dir(project)
    record_path = base / "art" / "concept.json"
    record = {}
    if record_path.exists():
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            record = {}
    words = str(description or record.get("description") or "")
    if not words:
        return "Tell me what the world should look like first, then I will make its picture."
    return concept_art.concept_image(project, words, seed=int(record.get("seed", 1)) + 1)


# ---------------------------------------------------------------- in-game art
def inject_concept_image(page_html, image_rel, mode="title"):
    """Put the concept picture into a generated game page (pure string work).

    mode "title": the picture is the game's start art — a full-screen cover
    with the game's name that taps away to play.
    mode "backdrop": the picture also sits behind the page as its backdrop.
    The game code itself is not changed; a small cover div + script is added
    just before </body>.
    """
    if "</body>" not in page_html:
        return page_html
    safe = str(image_rel).replace('"', "")
    backdrop = (f"<style>body{{background-image:url('{safe}');background-size:cover;"
                f"background-position:center}}</style>") if mode == "backdrop" else ""
    cover = (
        f"{backdrop}<div id=\"conceptCover\" style=\"position:fixed;inset:0;z-index:9;"
        "display:flex;flex-direction:column;align-items:center;justify-content:center;"
        "background:rgba(5,8,15,.88);gap:14px;text-align:center;padding:18px\">"
        f"<img src=\"{safe}\" alt=\"Concept art for this game\" "
        "style=\"max-width:92vw;max-height:62vh;border-radius:14px;"
        "box-shadow:0 8px 40px rgba(0,0,0,.6)\">"
        "<div style=\"color:#e8eef9;font-family:system-ui,sans-serif;font-size:17px\">"
        "Your concept picture, designed by you. Tap to play.</div></div>"
        "<script>document.getElementById('conceptCover').addEventListener('pointerdown',"
        "function(){this.style.display='none'});</script>")
    return page_html.replace("</body>", cover + "</body>", 1)


def build_picture_game(project, genre="runner", title="", image_use="title"):
    """Tool: build the game and place the approved concept picture inside it.

    Copies art/concept.jpg into play/assets/ and wires it into play/index.html
    as the title art (or backdrop). The design data is copied next to the game
    as design.json so the game carries the picture's palette and layers too.
    """
    import games
    base = project_dir(project)
    image_path = base / "art" / "concept.jpg"
    if not image_path.exists():
        return ("No concept picture in this project yet. Say 'make a concept picture' "
                "first, look at it, redo it until it is right, and then build.")
    page = games.make_page(genre, title or base.name)
    if page is None:
        return "genre must be one of: " + ", ".join(games.GENRES) + "."
    play_dir = base / "play"
    assets = play_dir / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    (assets / "concept.jpg").write_bytes(image_path.read_bytes())
    page = inject_concept_image(page, "assets/concept.jpg", mode=image_use)
    (play_dir / "index.html").write_text(page, encoding="utf-8")
    designs = sorted((base / "levels").glob("*.design.json")) if (base / "levels").exists() else []
    if designs:
        (play_dir / "design.json").write_text(designs[-1].read_text(encoding="utf-8"), encoding="utf-8")
    where = "title art" if image_use != "backdrop" else "backdrop and title art"
    return (f"Built play/index.html ({genre}) with your concept picture inside as its {where}. "
            "Open it from My games in the Jarvis app, or tap Install APK to put it on the phone.")


# ---------------------------------------------------------------- voice flow
def _voice_concept_dir():
    folder = WORKSPACE / "_concepts"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def picture_level_reply(description="", game="Candy Rush", redo=False):
    """Quick-command flow: picture first, spoken back, redo until approved.

    Saves the picture + spec under the workspace _concepts folder so the
    design step (and a later project build) can use exactly what Solo saw.
    """
    folder = _voice_concept_dir()
    state_path = folder / "last.json"
    state = {}
    if state_path.exists():
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            state = {}
    words = str(description or state.get("description") or "").strip()
    if not words:
        return ("Tell me what the world looks like — for example 'a snowy pine forest "
                "with a frozen pond' — and I will make its picture first.")
    seed = int(state.get("seed", 1)) + 1 if redo and state.get("description") == words else int(state.get("seed", 1))
    prompt = concept_art.build_prompt(words)
    dest = folder / "concept.jpg"
    ok, message = concept_art.fetch_image(prompt, dest, seed=seed)
    palette = concept_art.palette_from_image(dest) if ok else []
    if not palette:
        palette = concept_art.expand_palette(concept_art.palette_from_description(words))
    level, spec = design_from_spec(words, game=game, palette_hex=palette,
                                   image_rel="concept.jpg" if ok else "", seed=seed)
    state = {"description": words, "game": game, "seed": seed, "spec": spec,
             "level_theme": level["theme"]}
    state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
    head = (f"{message} " if ok else
            "The picture service did not answer, so I designed from your words this time. ")
    return (head + f"Here is the design from it: {level['theme']} for {game}, colours "
            f"{spec['palette_words']}, mood {level['mood']}, with layered scenery "
            "(background, middle, foreground) so it looks full on phone and computer. "
            "If the picture is not the world you pictured, say 'redo the picture'. "
            "When it looks right, tell me the project name and I will build the game "
            "with this picture inside it.")


TOOLS = {
    "design_picture_level": design_picture_level,
    "redo_concept_picture": redo_concept_picture,
    "build_picture_game": build_picture_game,
}
