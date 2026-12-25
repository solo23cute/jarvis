"""Idea to game: turn an idea — yours, or one sparked by another app — into
an ORIGINAL game design Jarvis can build.

Part of the designer upgrade (see docs/DESIGNER-UPGRADE.md).

The rule, in code and in the words Jarvis says: ideas and inspiration are
fine; copying is not. This module never copies another app's code, art,
music, levels or name. It reads a description (or a Re-engineer-style
blueprint), keeps only the *kind of fun* it describes, and drafts a fresh
game around it: a new name (checked against the source's distinctive
words), new characters, an art direction from Jarvis's own themes, and
mechanics recombined from Jarvis's own mechanic library with a twist.
"""
import json
import random
import re

import level_designer

# Jarvis's own mechanic building blocks: (name, plain words, best game genre)
MECHANICS = [
    ("lane runner", "run in lanes, dodge, jump and slide", "runner"),
    ("tile explorer", "walk a tile world, find the exit and the treasures", "topdown"),
    ("wave defender", "guard your den while waves of troublemakers arrive", "topdown"),
    ("collect and deliver", "pick things up and carry them to the right places", "topdown"),
    ("dodge and dash", "dash through gaps at the last second", "runner"),
    ("stack and balance", "stack pieces high without toppling the tower", "platformer"),
    ("bounce quest", "bounce from platform to platform, higher and higher", "platformer"),
    ("gem maze", "a 3D maze of gems and one glowing exit", "3d"),
    ("target gallery", "tap the right targets, never the decoys", "shooter"),
    ("open roam", "roam an open field, meet characters, do little jobs", "openworld"),
]

TWISTS = [
    "the floor slowly floods, so high ground matters",
    "a shadow copy of you runs beside you and collects what you miss",
    "every level is at golden hour, then a storm rolls in for the finale",
    "your pet rides with you and can reach one thing you cannot",
    "the colours of the world come from a picture you approved first",
    "gravity flips every time you collect a star",
    "the world is built from your own den, street and favourite places",
]

NAME_STARTS = ["Bear", "Honey", "Cozy", "Turbo", "Star", "Den", "Cub", "Amber"]
NAME_ENDS = ["Quest", "Rush", "Dash", "Hollow", "Trail", "Voyage", "Works", "Tales"]

GENERIC_WORDS = {"game", "games", "play", "player", "level", "levels", "world",
                 "fun", "free", "best", "super", "mini", "big", "new", "the",
                 "and", "with", "from", "that", "this", "your", "you"}


def _distinctive_words(source):
    """Words that belong to the source's identity and must NOT be reused."""
    words = re.findall(r"[a-z]{4,}", str(source or "").lower())
    return {w for w in words if w not in GENERIC_WORDS}


def make_title(source, rng):
    """A fresh name that shares no distinctive word with the source."""
    banned = _distinctive_words(source)
    starts = [w for w in NAME_STARTS if w.lower() not in banned]
    ends = [w for w in NAME_ENDS if w.lower() not in banned]
    return f"{rng.choice(starts)} {rng.choice(ends)}"


def design_from_idea(source, seed=None):
    """Draft an original game design from a description or a blueprint.

    `source` is plain words: what Solo said, or the summary of a blueprint
    from the Re-engineer tab. Only the kind of fun is kept; everything
    shipped — name, characters, art, levels — is new.
    """
    rng = random.Random(seed if seed is not None else f"idea-{source}")
    text = str(source or "")
    lowered = text.lower()
    scored = []
    for name, words, genre in MECHANICS:
        hits = sum(1 for w in re.findall(r"[a-z]{4,}", words) if w in lowered)
        scored.append((hits, name, words, genre))
    scored.sort(key=lambda row: -row[0])
    if scored[0][0]:
        picked = scored[:2]
    else:
        first = rng.randrange(len(scored))
        second = rng.randrange(len(scored) - 1)
        if second >= first:
            second += 1
        picked = [scored[first], scored[second]]
    theme_key = level_designer._theme_key(text)
    theme = level_designer.THEMES[theme_key]
    title = make_title(text, rng)
    design = {
        "title": title,
        "source_idea": text[:400],
        "hook": (f"{picked[0][1].title()} meets {picked[1][1]}: "
                 f"{picked[0][2]}, while you {picked[1][2]} — and {rng.choice(TWISTS)}."),
        "mechanics": [{"name": p[1], "what": p[2]} for p in picked],
        "recommended_genre": picked[0][3],
        "art_direction": {"theme": theme["name"], "palette": theme["palette"],
                          "scenery": theme["scenery"], "mood": theme["mood"]},
        "characters": ("An original bear cub hero and original animal neighbours, "
                       "drawn in the game's own style. No characters from any other app."),
        "first_level": (f"Design a {theme['name']} level with the picture-first designer: "
                        "make the concept picture, approve it, then build from its colours."),
        "originality": ("Original game drafted from an idea only. No code, art, music, "
                        "levels or names were copied from any other app."),
    }
    return design


def describe_design(design):
    lines = [f"{design['title']} — an original game from your idea.",
             f"The fun: {design['hook']}",
             f"Look: {design['art_direction']['theme']} — "
             f"{', '.join(design['art_direction']['palette'])}, {design['art_direction']['mood']}.",
             f"Characters: {design['characters']}",
             f"First level: {design['first_level']}",
             design["originality"],
             f"Say 'start the idea game in <project>' and I will write the design "
             f"into that project and build its first playable page "
             f"({design['recommended_genre']})."]
    return "\n".join(lines)


def game_from_idea(source_description):
    """Tool: draft an original game from an idea or another app's description."""
    if not str(source_description or "").strip():
        return "Tell me the idea first — what kind of fun should the game be?"
    return describe_design(design_from_idea(source_description))


def start_idea_game(project, source_description):
    """Tool: save the original design into a project and build its first page."""
    import games
    import designer_upgrade
    base = designer_upgrade.project_dir(project)
    design = design_from_idea(source_description)
    (base / "design.json").write_text(json.dumps(design, indent=2), encoding="utf-8")
    (base / "DESIGN.md").write_text(
        f"# {design['title']}\n\n" + describe_design(design) + "\n", encoding="utf-8")
    page = games.make_page(design["recommended_genre"], design["title"])
    if page is None:
        return f"Saved the design for {design['title']} in the project, but the genre page failed to build."
    play = base / "play"
    play.mkdir(exist_ok=True)
    (play / "index.html").write_text(page, encoding="utf-8")
    return (f"Started {design['title']} in {base.name}: DESIGN.md and design.json hold the "
            f"original design, and play/index.html is its first playable page "
            f"({design['recommended_genre']}). Next: design its first level picture-first "
            "and place the picture inside with build_picture_game.")


TOOLS = {
    "game_from_idea": game_from_idea,
    "start_idea_game": start_idea_game,
}
