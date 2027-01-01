"""Jarvis special level designer for Solo's games.

Designs levels the way lilbear does with Solo: pick a theme, lay out the
route in beats (teach, twist, challenge, breather, finale), place
obstacles fairly (always at least one open lane), hide a secret route,
and export the design as JSON, Python, JavaScript, Kotlin-style data, or
a readable design doc Solo can hand to any coding helper.

Games it knows: Candy Rush and Puffle Rush (5-lane runners), Armyverse
(city districts and eras), SpriteHollow (habitats). Unknown games get a
general runner layout. Original themes only.
"""
import json
import random
import re

THEMES = {
    "candy": {"name": "Candy Kingdom", "palette": ["pink", "mint", "cream"], "scenery": ["lollipop trees", "gumdrop hills", "icing river"],
              "obstacles": ["jawbreaker boulder", "licorice gate", "sour puddle"], "collectible": "candy coins", "mood": "bouncy and sweet"},
    "food": {"name": "Pizza Party", "palette": ["tomato red", "cheese gold", "basil green"], "scenery": ["pizza slice ramps", "cheese waterfalls", "pepperoni platforms"],
             "obstacles": ["rolling meatball", "cheese stretch barrier", "hot sauce pool"], "collectible": "topping tokens", "mood": "silly and tasty"},
    "snow": {"name": "Snowy Hills", "palette": ["ice blue", "white", "pine green"], "scenery": ["snowy pines", "ice arch", "frozen pond"],
             "obstacles": ["snowball roll", "ice crack", "sled barrier"], "collectible": "snowflakes", "mood": "cozy winter"},
    "holiday": {"name": "Holiday Train", "palette": ["red", "green", "gold"], "scenery": ["gift stacks", "string lights", "toy workshop"],
                "obstacles": ["gift box wall", "tinsel gate", "toy train crossing"], "collectible": "ornaments", "mood": "warm and festive"},
    "galaxy": {"name": "Gumdrop Galaxy", "palette": ["deep purple", "star white", "nebula pink"], "scenery": ["ringed planets", "star bridges", "comet trails"],
               "obstacles": ["asteroid chunk", "gravity well", "laser gate"], "collectible": "star candies", "mood": "dreamy space"},
    "haunted": {"name": "Haunted Carnival", "palette": ["midnight", "pumpkin orange", "ghost white"], "scenery": ["crooked tents", "fog", "jack-o-lanterns"],
                "obstacles": ["spinning wheel arm", "ghost wall", "trapdoor gap"], "collectible": "pumpkin seeds", "mood": "spooky fun"},
    "underwater": {"name": "Coral Reef", "palette": ["teal", "coral", "sand"], "scenery": ["coral towers", "bubbles", "sunken arch"],
                   "obstacles": ["jellyfish drift", "clam snap", "current push"], "collectible": "pearls", "mood": "calm and bubbly"},
    "volcano": {"name": "Lava Volcano", "palette": ["black rock", "lava orange", "ash grey"], "scenery": ["lava falls", "ember rain", "obsidian spires"],
                "obstacles": ["lava burst", "falling rock", "crumbling bridge"], "collectible": "ember gems", "mood": "hot and tense"},
    "jungle": {"name": "Mushroom Forest", "palette": ["leaf green", "mushroom red", "sunbeam gold"], "scenery": ["giant mushrooms", "vines", "fireflies"],
               "obstacles": ["spore cloud", "vine swing gap", "rolling log"], "collectible": "glow spores", "mood": "magical forest"},
    "neon": {"name": "Neon City Night", "palette": ["neon pink", "electric blue", "midnight"], "scenery": ["glowing signs", "rooftop rails", "rain reflections"],
             "obstacles": ["holo barrier", "traffic drone", "laser grid"], "collectible": "data chips", "mood": "fast city night"},
    "dinosaur": {"name": "Dinosaur Age", "palette": ["jungle green", "bone white", "volcano red"], "scenery": ["giant ferns", "egg nests", "bone arches"],
                 "obstacles": ["dino tail sweep", "tar pit", "falling boulder"], "collectible": "fossils", "mood": "wild and ancient"},
    "myth": {"name": "Myth Age", "palette": ["marble white", "gold", "sky blue"], "scenery": ["temples", "griffin statues", "cloud stairs"],
             "obstacles": ["stone guardian", "wind gust", "crumbling column"], "collectible": "laurel coins", "mood": "heroic legend"},
    "alien": {"name": "Xeno Prime", "palette": ["violet", "cyan glow", "magenta"], "scenery": ["crystal towers", "ringed planet sky", "glow plants"],
              "obstacles": ["hover traffic", "crystal shard", "portal surge"], "collectible": "star shards", "mood": "out of this world"},
    "medieval": {"name": "Castle Kingdom", "palette": ["stone grey", "banner red", "torch gold"], "scenery": ["castle walls", "market stalls", "banners"],
                 "obstacles": ["portcullis gate", "barrel roll", "moat gap"], "collectible": "gold coins", "mood": "knights and quests"},
    "west": {"name": "Wild West", "palette": ["sand", "sunset orange", "wood brown"], "scenery": ["saloon fronts", "cacti", "water tower"],
             "obstacles": ["tumbleweed", "barrel stack", "train crossing"], "collectible": "sheriff stars", "mood": "dusty showdown"},
    "future": {"name": "San Aurelio 2099", "palette": ["cyan glow", "violet", "chrome"], "scenery": ["hover lanes", "holo billboards", "sky towers"],
               "obstacles": ["hover car lane", "security drone", "energy gate"], "collectible": "credits", "mood": "bright future"},
}

GAME_KIND = {"candy rush": "runner", "candy": "runner", "puffle rush": "runner", "puffle": "runner",
             "armyverse": "city", "omniverse": "city", "spritehollow": "habitat", "sprite hollow": "habitat"}

BEATS = ["Opening teach", "First twist", "Challenge climb", "Breather reward", "Secret route chance", "Finale rush"]


def _theme_key(theme):
    t = str(theme or "").lower()
    for key in THEMES:
        if key in t or THEMES[key]["name"].lower() in t:
            return key
    return "candy"


def _runner_segments(theme, difficulty, rng):
    lanes = 5
    density = {"easy": 1, "normal": 2, "hard": 3, "expert": 3}.get(difficulty, 2)
    segments = []
    for i, beat in enumerate(BEATS):
        blocked = sorted(rng.sample(range(lanes), min(density + (1 if i >= 4 and difficulty in ("hard", "expert") else 0), lanes - 1)))
        segments.append({
            "beat": beat,
            "length_m": rng.choice([120, 160, 200, 240]),
            "scenery": rng.choice(theme["scenery"]),
            "obstacle": rng.choice(theme["obstacles"]),
            "blocked_lanes": blocked,
            "open_lanes": [lane for lane in range(lanes) if lane not in blocked],
            "collectible_pattern": rng.choice(["arc over the jump", "zigzag between lanes", "straight line reward", "circle around the obstacle"]),
            "move": rng.choice(["jump", "slide", "steer", "spin dash", "boost ramp"]),
        })
    return segments


def _city_layout(theme, rng):
    kinds = ["home", "corner store", "diner", "bank", "clinic", "garage", "park", "plaza"]
    blocks = []
    for row in range(4):
        for col in range(4):
            kind = rng.choice(kinds)
            blocks.append({"block": f"{row + 1}-{col + 1}", "place": kind, "enterable": kind != "park",
                           "scenery": rng.choice(theme["scenery"])})
    return blocks


def design_special_level(game="Candy Rush", theme="candy", difficulty="normal", seed=None):
    """Design one full level: theme, layout beats, obstacles, secret, finale."""
    rng = random.Random(seed if seed is not None else f"{game}-{theme}-{difficulty}")
    key = _theme_key(theme)
    t = THEMES[key]
    kind = GAME_KIND.get(str(game or "").lower().strip(), "runner")
    level = {
        "game": game, "kind": kind, "theme": t["name"], "theme_key": key,
        "difficulty": difficulty, "palette": t["palette"], "mood": t["mood"],
        "scenery": t["scenery"], "obstacles": t["obstacles"], "collectible": t["collectible"],
        "secret_route": f"Behind the {t['scenery'][0]}, a hidden path with a {t['collectible']} bonus and a shortcut.",
        "finale": f"A {t['obstacles'][0]} gauntlet, then a boost ramp through the {t['scenery'][1]} to the finish.",
        "music": f"Original {t['mood']} loop, faster in the finale. No copyrighted music.",
    }
    if kind == "runner":
        level["lanes"] = 5
        level["segments"] = _runner_segments(t, difficulty, rng)
    elif kind == "city":
        level["blocks"] = _city_layout(t, rng)
        level["missions"] = [f"Help someone at the {rng.choice(['diner', 'clinic', 'garage'])}",
                             f"Explore the {t['scenery'][0]} and meet the locals",
                             f"Choose: protect the district or take it over"]
    else:  # habitat
        level["zones"] = [{"zone": name, "scenery": rng.choice(t["scenery"]),
                           "activity": rng.choice(["hatch eggs", "feed puffles", "play mini-game", "decorate home"])}
                          for name in ("Nest", "Playground", "Garden", "Pond", "Cozy Home")]
    level["valid"] = validate_level(level)
    return level


def validate_level(level):
    """Fairness check: runners always keep an open lane; cities have enterable places."""
    if level.get("kind") == "runner":
        return all(seg["open_lanes"] for seg in level.get("segments", []))
    if level.get("kind") == "city":
        return any(b["enterable"] for b in level.get("blocks", []))
    return bool(level.get("zones"))


def describe_level(level):
    """Plain-words description Solo can listen to."""
    lines = [f"{level['theme']} for {level['game']} ({level['difficulty']}). Mood: {level['mood']}. "
             f"Colors: {', '.join(level['palette'])}. You collect {level['collectible']}."]
    if level["kind"] == "runner":
        for seg in level["segments"]:
            lines.append(f"{seg['beat']}: {seg['length_m']}m past the {seg['scenery']}, "
                         f"{seg['obstacle']} blocks lanes {[l + 1 for l in seg['blocked_lanes']]}, "
                         f"lanes {[l + 1 for l in seg['open_lanes']]} stay open. {seg['move'].title()} here; "
                         f"{seg['collectible_pattern']}.")
    elif level["kind"] == "city":
        lines.append(f"A 4x4 district. Places: {', '.join(sorted({b['place'] for b in level['blocks']}))}. "
                     "Every building can be entered; people inside talk and give jobs.")
        lines.append("Missions: " + "; ".join(level["missions"]) + ".")
    else:
        lines.append("Zones: " + ", ".join(f"{z['zone']} ({z['activity']})" for z in level["zones"]) + ".")
    lines.append("Secret: " + level["secret_route"])
    lines.append("Finale: " + level["finale"])
    lines.append("Music: " + level["music"])
    return "\n".join(lines)


def export_level(level, fmt="json"):
    """Export a designed level as json, python, javascript, kotlin, or markdown."""
    fmt = str(fmt or "json").lower()
    if fmt == "markdown" or fmt == "md":
        return f"# {level['theme']} — {level['game']}\n\n" + describe_level(level) + "\n"
    if fmt == "python":
        return "LEVEL = " + repr(level) + "\n"
    if fmt in ("javascript", "js"):
        return "export const LEVEL = " + json.dumps(level, indent=2) + ";\n"
    if fmt == "kotlin":
        segs = level.get("segments", [])
        rows = ",\n    ".join(
            f'Segment(beat = "{s["beat"]}", lengthM = {s["length_m"]}, obstacle = "{s["obstacle"]}", '
            f'blockedLanes = listOf({", ".join(map(str, s["blocked_lanes"]))}))' for s in segs)
        return (f'// {level["theme"]} for {level["game"]}\nval level = Level(\n'
                f'    theme = "{level["theme"]}", difficulty = "{level["difficulty"]}",\n'
                f'    segments = listOf(\n    {rows}\n    )\n)\n')
    return json.dumps(level, indent=2)


def level_ideas(game="Candy Rush", count=6, seed=None):
    """Brainstorm fresh level ideas for one of Solo's games."""
    rng = random.Random(seed if seed is not None else f"ideas-{game}")
    keys = rng.sample(sorted(THEMES), min(int(count), len(THEMES)))
    ideas = []
    for key in keys:
        t = THEMES[key]
        ideas.append(f"{t['name']}: {t['mood']}, dodge the {t['obstacles'][0]}, collect {t['collectible']} "
                     f"past the {t['scenery'][0]}.")
    return f"Level ideas for {game}:\n" + "\n".join(f"{i + 1}. {idea}" for i, idea in enumerate(ideas))


def design_level_reply(game="Candy Rush", theme="candy", difficulty="normal", fmt=""):
    """Design + describe (+ export when asked) in one spoken-friendly reply.

    Item H: the design is also DRAWN from its own data (level_render) so
    Solo can SEE the level — the reply names the picture file, and the app
    shows it under Games → Level designs on PC and mobile.
    """
    level = design_special_level(game, theme, difficulty)
    reply = describe_level(level)
    try:
        import level_render
        rendered = level_render.render_level(level, description=reply)
        reply += (f"\n\nI drew the level from the design itself — picture saved as "
                  f"{rendered['name']}. Open Games → Level designs in the app to see "
                  "the actual lanes, obstacles and colors I designed.")
    except Exception:
        pass
    if fmt:
        reply += f"\n\nExport ({fmt}):\n" + export_level(level, fmt)
    return reply


TOOLS = {
    "design_special_level": design_level_reply,
    "level_ideas": level_ideas,
}
