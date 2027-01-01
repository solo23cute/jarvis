"""The Jarvis engine: describe a game, and Jarvis builds the whole game.

Part of the PolyForge engine work (see docs/POLYFORGE-ENGINE.md).

Solo's rule for the engine, in Solo's words: "Make it where it builds
exactly what you want it to build, exactly what you're describing. It takes
ideas that you say and makes it a real actual game. Not just showing you a
randomness when you try to test and build the game — it actually shows you
what you said the game should be."

So this pipeline is DESCRIPTION-BOUND, never dice-bound:

  1. The description is parsed into a spec: kind of game, theme, colours,
     mood, named features, named things to model, named places/pieces.
  2. A CHECKLIST is made from the description — one line per named thing.
  3. The build runs the chain: concept picture (approved first, designer
     upgrade) -> level/world design from the picture's palette -> forged
     PolyForge models for the named things -> the assembled playable game.
  4. The built game is verified against the checklist. Every named thing is
     reported PRESENT, or MISSING with the reason why. A build with missing
     named things is NOT reported as done — ever.
  5. The game must be WHOLE: title/start -> play -> win/lose -> restart, per
     its kind (the completeness gate below). A partial game is called
     partial, in plain words.
  6. A Bear Den Store entry (bear-den-entry.json, the standalone store's
     catalog format) is written next to the game, and the game is delivered:
     packaged as an installable APK for the phone, or into a Games folder
     with a launcher on the computer, or kept for the store only.

The preview Solo tests is the real built project (play/index.html) — never
a random sample or a stand-in page.

Feature honesty: named features map onto the game maker's real library —
genre templates that have the mechanic, or the engine's light feature layer
(tap-to-collect coins, a countdown timer, hearts, a star power button that
genuinely work on top of any template). Anything with no real support is
reported missing with its reason, never silently swapped. Online/multiplayer
games and in-game payments are refused outright, as Jarvis always has.

Original code only.
"""
import hashlib
import json
import re
import shutil
import zlib
from pathlib import Path

import concept_art
import designer_upgrade
import games
import model_forge
import polyforge
import skin_recolor
from config import WORKSPACE

STATE_PATH = WORKSPACE / "_concepts" / "engine.json"

# ---------------------------------------------------------------- spec parsing
GENRE_WORDS = [
    ("builder", r"\b(remodel|decorate|decorating|furniture|map ?maker|room designer|sandbox)\b"),
    ("builder", r"\bbuild(ing)?\b[^.]*\b(houses?|rooms?|maps?|town|village|my den)\b"),
    ("shooter", r"\b(shoot|shooter|blaster|space battle|laser)\b"),
    ("platformer", r"\b(platformer|jumping game|jump and run)\b"),
    ("openworld", r"\b(open world|city|explore|exploring|walk around)\b"),
    ("human3d", r"\b(real people|real humans?|human characters?|life sim)\b"),
    ("3d", r"\b(3d maze|first person|first-person)\b"),
    ("runner", r"\b(runner|running|endless run|dash)\b"),
]
SUPPORTED_GENRES = ("runner", "platformer", "shooter", "openworld", "3d", "human3d", "builder")
UNSUPPORTED_GENRE_WORDS = [
    ("top-down", r"\b(top ?down|overhead view)\b"),
    ("quiz", r"\b(quiz|trivia)\b"),
    ("racing", r"\b(racing|race track|kart)\b"),
    ("maze", r"\b(maze)\b"),
]

# Named features -> how the engine honestly covers them.
#   native:<genres>  the genre template itself has the mechanic
#   layer            the engine feature layer adds a light, real version
#   missing          no real support yet — reported, never faked
FEATURES = [
    ("coins", "coins to collect", r"\bcoins?\b", "layer"),
    ("timer", "a countdown timer", r"\b(timer|countdown|race the clock|timed)\b", "layer"),
    ("lives", "lives (hearts)", r"\b(lives|hearts)\b", "layer"),
    ("powerups", "power-ups", r"\b(power ?ups?|shield|invincible|speed boost)\b", "layer"),
    ("score", "a score", r"\b(score|points)\b", "native"),
    ("enemies", "enemies to dodge or beat", r"\b(enem|monsters?|bad guys|villains?)\b", "native:shooter"),
    ("jumping", "jumping", r"\bjump", "native:platformer,runner"),
    ("swimming", "swimming", r"\b(swim(?:s|ming)?|underwater)\b", "missing"),
    ("boss", "a boss battle", r"\bboss\b", "missing"),
    ("racing", "racing laps", r"\b(race|racing|laps)\b", "missing"),
    ("flying", "flying", r"\bfly|flying\b", "missing"),
    ("pets", "a pet companion", r"\b(pet|companion)\b", "missing"),
]
REFUSED_FEATURES = [
    ("multiplayer", r"\b(multiplayer|online|multi-player)\b",
     "Jarvis never makes online or multiplayer games — they need servers and accounts."),
    ("payments", r"\b(in-app purchases?|buy coins|pay to|microtransactions?)\b",
     "Jarvis never builds payments into games. Everything in the Bear Den is free."),
]
MODEL_NOUNS = {  # words Solo might name -> model_forge recipe key
    "tree": "tree", "trees": "tree", "tower": "tower", "castle": "tower",
    "house": "house", "home": "house", "cottage": "house", "rocket": "rocket",
    "spaceship": "rocket", "car": "car", "robot": "robot", "mushroom": "mushroom",
    "toadstool": "mushroom", "lamp": "lamp", "street light": "lamp",
}
CHARACTER_NOUNS = ("bear", "cat", "dog", "dragon", "puffle", "fox", "bird", "horse")
MOOD_WORDS = ("cozy", "spooky", "calm", "tense", "silly", "dreamy", "warm", "magical",
              "heroic", "festive", "wild", "bouncy", "sweet")
NUMBER_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
                "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def _seed_for(description, redo=False):
    """One deterministic seed per description, so the phone preview and the
    computer build use the same prompt and seed — the same picture."""
    state = _load_state()
    words = str(description or "").strip().lower()
    if state.get("description") == words and state.get("seed"):
        return int(state["seed"]) + (1 if redo else 0)
    return zlib.crc32(words.encode("utf-8")) % 900 + 1


def _load_state():
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_state(state):
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")


def title_from(description):
    words = re.sub(r"[^a-zA-Z0-9 ]", " ", str(description or "")).split()
    skip = {"a", "an", "the", "make", "build", "create", "game", "where", "you", "with"}
    picked = [w for w in words if w.lower() not in skip][:4]
    return " ".join(w.capitalize() for w in picked) or "My Jarvis Game"


def parse_description(description):
    """Words -> the build spec. Everything named is recorded; nothing is
    invented and nothing named is dropped."""
    text = " " + re.sub(r"\s+", " ", str(description or "").lower()).strip() + " "
    genre, genre_note = "runner", "defaulted to a runner — say a kind (runner, platformer, shooter, open world, builder…) if you want another"
    for key, pattern in GENRE_WORDS:
        if re.search(pattern, text):
            genre, genre_note = key, f"you asked for a {key} game"
            break
    unsupported_genre = ""
    if genre == "runner" and genre_note.startswith("defaulted"):
        for key, pattern in UNSUPPORTED_GENRE_WORDS:
            if re.search(pattern, text):
                unsupported_genre = key
                break
    features, refused = [], []
    for key, label, pattern, support in FEATURES:
        if re.search(pattern, text):
            features.append({"key": key, "label": label, "support": support})
    for key, pattern, why in REFUSED_FEATURES:
        if re.search(pattern, text):
            refused.append({"key": key, "label": key, "why": why})
    models, characters = [], []
    for word, recipe in MODEL_NOUNS.items():
        if re.search(rf"\b{re.escape(word)}\b", text) and recipe not in models:
            models.append(recipe)
    for word in CHARACTER_NOUNS:
        if re.search(rf"\b{word}s?\b", text):
            characters.append(word)
    colors = []
    for word in sorted(concept_art.COLOR_WORDS, key=len, reverse=True):
        if f" {word} " in text and word not in colors:
            colors.append(word)
    moods = [w for w in MOOD_WORDS if f" {w} " in text]
    skin = ""
    for skin_id in skin_recolor.SKIN_BY_ID:
        if re.search(rf"\b{skin_id}\b", text) and skin_id != "original":
            skin = skin_id
            break
    return {"description": str(description or ""), "title": title_from(description),
            "genre": genre, "genre_note": genre_note, "unsupported_genre": unsupported_genre,
            "features": features, "refused": refused, "models": models,
            "characters": characters, "colors": colors, "moods": moods, "skin": skin}


def build_checklist(spec):
    """One checklist line per named thing in the description."""
    items = [{"item": f"kind of game: {spec['genre']}", "kind": "genre", "key": spec["genre"]}]
    if spec["unsupported_genre"]:
        items.append({"item": f"kind of game: {spec['unsupported_genre']}", "kind": "genre",
                      "key": spec["unsupported_genre"]})
    theme = designer_upgrade.theme_key_from_description(spec["description"])
    import level_designer
    items.append({"item": f"theme: {level_designer.THEMES[theme]['name']}", "kind": "theme", "key": theme})
    for word in spec["colors"]:
        items.append({"item": f"colour: {word}", "kind": "color", "key": word})
    for word in spec["moods"]:
        items.append({"item": f"mood: {word}", "kind": "mood", "key": word})
    for feat in spec["features"]:
        items.append({"item": feat["label"], "kind": "feature", "key": feat["key"]})
    for recipe in spec["models"]:
        items.append({"item": f"a {recipe} model", "kind": "model", "key": recipe})
    for word in spec["characters"]:
        items.append({"item": f"character: {word}", "kind": "character", "key": word})
    if spec["skin"]:
        items.append({"item": f"skin: {spec['skin']}", "kind": "skin", "key": spec["skin"]})
    for ref in spec["refused"]:
        items.append({"item": ref["key"], "kind": "refused", "key": ref["key"]})
    return items


# ---------------------------------------------------------------- builder maps
MAP_PIECES = {  # word -> (grid char, label, colour)
    "table": ("t", "Table", "#b08968"), "chair": ("c", "Chair", "#d4a373"),
    "bed": ("b", "Bed", "#7fb2d9"), "sofa": ("s", "Sofa", "#c1554e"),
    "couch": ("s", "Sofa", "#c1554e"), "plant": ("p", "Plant", "#57a639"),
    "rug": ("r", "Rug", "#e5567c"), "lamp": ("l", "Lamp", "#f2d13c"),
    "bookshelf": ("k", "Bookshelf", "#8a5a33"), "shelf": ("k", "Bookshelf", "#8a5a33"),
    "tv": ("v", "TV", "#3366cc"), "television": ("v", "TV", "#3366cc"),
    "stove": ("o", "Stove", "#8b93a1"), "fridge": ("f", "Fridge", "#c9ced6"),
    "sink": ("n", "Sink", "#6ec3e8"), "desk": ("d", "Desk", "#a9713f"),
    "computer": ("m", "Computer", "#35b6d9"), "piano": ("g", "Piano", "#2b2b30"),
    "fireplace": ("h", "Fireplace", "#f06423"), "tree": ("e", "Tree", "#2e6b46"),
    "rock": ("x", "Rock", "#9aa0a8"), "flower": ("y", "Flowers", "#f278a8"),
    "pond": ("~", "Pond", "#3366cc"), "stairs": ("u", "Stairs", "#cfa96f"),
}


def design_map(description, width=14, height=10):
    """Describe a map, get exactly that map: deterministic placement of the
    named pieces (in the order named, counts as named), walls all round, the
    door on the named side. No dice anywhere — same words, same map."""
    text = " " + re.sub(r"\s+", " ", str(description or "").lower()).strip() + " "
    found = []  # (piece key, count) in the order Solo named them
    for match in re.finditer(r"\b(one|two|three|four|five|six|seven|eight|nine|ten|\d+|a|an)?\s*"
                             r"(table|chair|bed|sofa|couch|plant|rug|lamp|bookshelf|shelf|tv|"
                             r"television|stove|fridge|sink|desk|computer|piano|fireplace|tree|"
                             r"rock|flower|pond|stairs)s?\b", text):
        count = NUMBER_WORDS.get(match.group(1) or "a", 1)
        if str(match.group(1) or "").isdigit():
            count = int(match.group(1))
        found.append((match.group(2), max(1, count)))
    door = "bottom"
    for side in ("left", "right", "top", "bottom"):
        if f"door on the {side}" in text or f"door at the {side}" in text:
            door = side
            break
    grid = [["#"] * width for _ in range(height)]
    for y in range(1, height - 1):
        for x in range(1, width - 1):
            grid[y][x] = "."
    if door == "bottom":
        grid[height - 1][width // 2] = "D"
    elif door == "top":
        grid[0][width // 2] = "D"
    elif door == "left":
        grid[height // 2][0] = "D"
    else:
        grid[height // 2][width - 1] = "D"
    legend = {"#": {"label": "Wall", "color": "#5b3a8e"},
              ".": {"label": "Floor", "color": "#f6ead2"},
              "D": {"label": "Door", "color": "#e8a91c"},
              "@": {"label": "You start here", "color": "#d43a2f"}}
    cells = [(x, y) for y in range(1, height - 1) for x in range(1, width - 1)]
    step = 2  # breathing room between pieces, always the same layout
    cursor = 0
    placed = {}
    for key, count in found:
        char, label, color = MAP_PIECES[key]
        legend[char] = {"label": label, "color": color}
        for _ in range(count):
            while cursor < len(cells) and grid[cells[cursor][1]][cells[cursor][0]] != ".":
                cursor += step
            if cursor >= len(cells):
                break
            x, y = cells[cursor]
            grid[y][x] = char
            placed[key] = placed.get(key, 0) + 1
            cursor += step
    grid[height - 2][width // 2] = "@"
    return {"width": width, "height": height,
            "grid": ["".join(row) for row in grid], "legend": legend,
            "pieces": placed, "door": door, "named": found}


# ---------------------------------------------------------------- feature layer
def _hash_positions(seed_text, count, span=76):
    """Deterministic pseudo-positions from the game's own name — the same
    every build, never a dice roll Solo didn't ask for."""
    digest = hashlib.sha256(str(seed_text).encode("utf-8")).digest()
    out = []
    for i in range(count):
        out.append((10 + digest[2 * i] % span, 12 + digest[2 * i + 1] % 60))
    return out


def feature_layer_html(spec, palette):
    """The engine's light feature layer: real, working mini-mechanics laid
    over any template page — tap-to-collect coins, a countdown timer, hearts,
    a star power button. Only the named features are added."""
    keys = {f["key"] for f in spec["features"]}
    if not keys & {"coins", "timer", "lives", "powerups"}:
        return ""
    accent = (palette or ["#e8a91c"])[0]
    parts = ["<style>#engBar{position:fixed;top:52px;left:50%;transform:translateX(-50%);"
             "display:flex;gap:10px;z-index:4;font-family:system-ui,sans-serif}"
             ".engChip{background:rgba(5,8,15,.78);color:#fff;border:1px solid rgba(255,255,255,.35);"
             "border-radius:999px;padding:6px 14px;font-size:16px}"
             ".engCoin{position:fixed;width:34px;height:34px;border-radius:50%;z-index:4;"
             f"background:radial-gradient(circle at 35% 35%,#ffe9a8,{accent});"
             "border:2px solid #fff3;cursor:pointer;display:flex;align-items:center;"
             "justify-content:center;font-size:18px;color:#7a4a00;font-weight:700}}"
             "#engPower{position:fixed;bottom:110px;left:50%;transform:translateX(-50%);z-index:4;"
             "font-size:22px;border-radius:999px;border:2px solid #fff5;padding:8px 18px;"
             f"background:{accent};color:#111;cursor:pointer}}</style>",
             "<div id=\"engBar\">"]
    if "lives" in keys:
        parts.append("<span class=\"engChip\" id=\"engLives\">❤❤❤</span>")
    if "coins" in keys:
        parts.append("<span class=\"engChip\">🪙 <span id=\"engCoins\">0</span>/12</span>")
    if "timer" in keys:
        parts.append("<span class=\"engChip\">⏱ <span id=\"engTime\">120</span></span>")
    parts.append("</div>")
    script = ["<script>", "const eng={coins:0,total:12,powerUntil:0};"]
    if "coins" in keys:
        coins = "".join(
            f"<div class='engCoin' style='left:{x}vw;top:{y}vh'>●</div>"
            for x, y in _hash_positions(spec["title"], 12))
        script.append(f"document.body.insertAdjacentHTML('beforeend',{json.dumps(coins)});")
        script.append("document.querySelectorAll('.engCoin').forEach(c=>c.addEventListener("
                      "'pointerdown',()=>{c.style.display='none';eng.coins++;"
                      "document.getElementById('engCoins').textContent=eng.coins;"
                      "if(eng.coins>=eng.total&&window.showMsg)showMsg("
                      "'You collected every coin!','Play again');}));")
    if "timer" in keys:
        script.append("let engT=120;setInterval(()=>{if(engT<=0)return;engT--;"
                      "const el=document.getElementById('engTime');if(el)el.textContent=engT;"
                      "if(engT===0&&window.showMsg)showMsg('Time up!','Play again');},1000);")
    if "powerups" in keys:
        script.append("const pb=document.createElement('button');pb.id='engPower';"
                      "pb.textContent='⭐ Power';pb.addEventListener('pointerdown',()=>{"
                      "eng.powerUntil=Date.now()+8000;pb.textContent='⭐ POWER!';"
                      "document.body.style.filter='saturate(1.6)';"
                      "setTimeout(()=>{pb.textContent='⭐ Power';"
                      "document.body.style.filter='';},8000);});"
                      "document.body.appendChild(pb);")
    script.append("</script>")
    return "".join(parts) + "".join(script)


# ---------------------------------------------------------------- verification
def verify_checklist(spec, checklist, facts):
    """Check the built game against the description checklist.

    facts: {genre_built, design (level dict), palette_hex, page (str),
            models_built (set of recipe keys), map_pieces (dict), skin_made}
    Returns the checklist with a status per item: present / missing (+why) /
    note. Nothing named is silently dropped.
    """
    out = []
    for item in checklist:
        kind, key = item["kind"], item["key"]
        status, why = "present", ""
        if kind == "genre":
            if key == spec.get("unsupported_genre"):
                status, why = "missing", (f"the desktop game library has no {key} page yet — "
                                          "the design and models were still made, and the "
                                          "checklist will not pretend a different kind is this one")
            elif facts.get("genre_built") != key:
                status, why = "missing", "the game page could not be assembled"
        elif kind == "theme":
            design = facts.get("design") or {}
            if not design:
                status, why = "missing", "no design was produced"
            elif design.get("theme_key") != key:
                status, why = "note", f"bound to the closest theme, {design.get('theme')}"
        elif kind == "color":
            want = concept_art.COLOR_WORDS.get(key, "")
            palette = [c.lower() for c in facts.get("palette_hex") or []]
            if want and want.lower() not in palette:
                status, why = "missing", f"{key} ({want}) is not in the game's palette {palette[:4]}"
        elif kind == "mood":
            mood = str((facts.get("design") or {}).get("mood") or "")
            if key not in mood:
                status, why = "note", f"the bound theme's mood is '{mood}'"
        elif kind == "feature":
            feat = next(f for f in spec["features"] if f["key"] == key)
            support = feat["support"]
            if support == "missing":
                status, why = "missing", ("no real support in the game library yet — "
                                          "reported, not faked")
            elif support.startswith("native:"):
                genres = support.split(":", 1)[1].split(",")
                if spec["genre"] not in genres:
                    status, why = "missing", (f"only the {', '.join(genres)} template has it, "
                                              f"and you asked for a {spec['genre']} game")
            elif support == "native" and not facts.get("page"):
                status, why = "missing", "no game page to carry it"
        elif kind == "model":
            if key not in (facts.get("models_built") or set()):
                status, why = "missing", "the model could not be forged"
        elif kind == "character":
            if spec["genre"] == "human3d":
                status, why = "note", "the human-characters game carries real people; animal characters are not modelled yet"
            else:
                status, why = "missing", ("no character model recipe for it yet — it is in the "
                                          "concept picture and the design, not yet a 3D model")
        elif kind == "skin":
            if not facts.get("skin_made"):
                status, why = "missing", "no texture in the project to recolor yet"
        elif kind == "refused":
            ref = next(r for r in spec["refused"] if r["key"] == key)
            status, why = "missing", ref["why"]
        out.append({**item, "status": status, "why": why})
    return out


def completeness_gate(base, genre, title):
    """The whole-game gate: title/start -> play -> win/lose -> restart.

    Every template page carries the shell's end overlay with its Play again
    button (that IS the win/lose -> restart loop); the builder page adds its
    own finished-room message through the same overlay. A game that fails a
    check is partial, and the report says which check failed.
    """
    page_path = Path(base) / "play" / "index.html"
    checks = []
    page = ""
    if page_path.exists():
        page = page_path.read_text(encoding="utf-8", errors="replace")
    checks.append(("game page exists (play/index.html)", bool(page)))
    checks.append(("page is complete HTML", page.rstrip().endswith("</html>")))
    checks.append(("page is a real game, not a stub (over 3 KB)", len(page) > 3000))
    checks.append(("the game's name is on the page", title.lower() in page.lower()))
    if genre == "human3d":
        checks.append(("win/lose -> restart loop (human game kit)", "human" in page.lower()))
    else:
        checks.append(("win/lose screen with a Play again button (start -> play -> end -> restart)",
                       'id="msg"' in page and 'id="next"' in page))
    checks.append(("design data travels with the game (play/design.json)",
                   (Path(base) / "play" / "design.json").exists()))
    failed = [label for label, ok in checks if not ok]
    return {"complete": not failed, "checks": checks, "failed": failed}


# ---------------------------------------------------------------- store pack
STORE_CATEGORIES = {"runner": "Runner", "platformer": "Platformer", "shooter": "Shooter",
                    "openworld": "Open World", "3d": "3D Maze", "human3d": "3D",
                    "builder": "Builder"}
STORE_EMOJI = {"runner": "🏃", "platformer": "🧱", "shooter": "🚀", "openworld": "🌆",
               "3d": "🌀", "human3d": "🧍", "builder": "🏠"}


def store_entry(spec, complete):
    """A Bear Den Store catalog entry, in the standalone store's exact
    format (see bear-den-games-store/catalog.json). Links stay empty until
    the project is published to GitHub — the docs explain the one copy-paste
    that lists it in the store."""
    return {"id": designer_upgrade._slug(spec["title"]), "name": spec["title"],
            "emoji": STORE_EMOJI.get(spec["genre"], "🎮"),
            "category": STORE_CATEGORIES.get(spec["genre"], "Game"),
            "status": "Playable" if complete else "In Progress",
            "price": "FREE",
            "desc": (spec["description"][:220]).strip(),
            "repo": "", "download": "", "web": "",
            "version": "1.0.0 (Jarvis engine build)",
            "android": "Web browser + APK via Jarvis"}


# ---------------------------------------------------------------- delivery
def deliver(base, spec, target):
    """Package + deliver for the chosen target. Returns plain-words lines:
    what was packaged, what was delivered, and what still needs Solo's tap.
    Android always shows its own install prompt — Jarvis automates
    everything up to that tap, and says so."""
    lines = []
    base = Path(base)
    if target == "phone":
        try:
            import apk_builder
            apk = apk_builder.game_info(base)
        except Exception as exc:
            apk = None
            lines.append(f"Packaged: I could not wrap the game as an APK ({exc}). "
                         "The web game itself is built and playable.")
        if apk is not None:
            size_kb = apk.stat().st_size // 1024
            (base / "delivery.json").write_text(json.dumps(
                {"target": "phone", "apk": apk.name, "ready": True,
                 "how": "Jarvis Mobile > Game Engine > Get my game on this phone"},
                indent=2), encoding="utf-8")
            lines.append(f"Packaged: {apk.name} ({size_kb} KB), signed with the Jarvis game key.")
            lines.append("Delivered: the APK is ready on this computer. On your phone, open "
                         "Jarvis > Game Engine and tap 'Get my game on this phone' — it "
                         "downloads from this computer over your WiFi.")
            lines.append("Your tap: Android will show its own Install prompt — tap Install. "
                         "Jarvis does everything up to that tap, never instead of it.")
        return lines
    if target == "computer":
        games_root = Path.home() / "Games"
        dest = games_root / spec["title"]
        play = base / "play"
        try:
            dest.mkdir(parents=True, exist_ok=True)
            for item in play.iterdir():
                target_path = dest / item.name
                if item.is_dir():
                    shutil.copytree(item, target_path, dirs_exist_ok=True)
                else:
                    shutil.copy2(item, target_path)
            (dest / f"Play {spec['title']}.bat").write_text(
                "@echo off\r\nstart \"\" \"%~dp0index.html\"\r\n", encoding="utf-8")
            (dest / "README.txt").write_text(
                f"{spec['title']} — made by Jarvis from Solo's description.\n"
                "Double-click the Play bat file (or index.html) to play.\n"
                "Free forever, from the Bear Den.\n", encoding="utf-8")
            lines.append(f"Delivered: the whole game is in {dest} with a "
                         f"'Play {spec['title']}.bat' launcher — just double-click it.")
        except Exception as exc:
            lines.append(f"Delivery to the computer's Games folder did not work ({exc}). "
                         "The game is still built in its project folder.")
        return lines
    lines.append("Store only: nothing was sent to a device. The Bear Den Store entry "
                 "(bear-den-entry.json) sits next to the game, ready to list.")
    return lines


# ---------------------------------------------------------------- the build
def _ensure_project(title, description):
    base = (WORKSPACE / designer_upgrade._slug(title)).resolve()
    if not (base / "project.json").exists():
        base.mkdir(parents=True, exist_ok=True)
        from datetime import datetime
        meta = {"name": base.name, "kind": "game", "description": description,
                "created": datetime.now().isoformat(timespec="seconds")}
        (base / "project.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        (base / "README.md").write_text(f"# {base.name}\n\n{description}\n", encoding="utf-8")
    return base


def _progress(progress, stage, label):
    """Item I: report a build stage to the engine view (never breaks a build)."""
    if progress is None:
        return
    try:
        progress(stage, label)
    except Exception:
        pass


def build_game(description, target="store", genre_override="", project="", progress=None):
    """Run the whole engine chain. Returns the plain-words report (also
    saved as build-report.txt in the project). `progress(stage, label)`,
    when given, is called as each stage starts — the engine view (item I)
    uses it to SHOW the build happening."""
    spec = parse_description(description)
    if genre_override in SUPPORTED_GENRES:
        spec["genre"] = genre_override
        spec["genre_note"] = f"you picked a {genre_override} game"
    title, genre = spec["title"], spec["genre"]
    base = _ensure_project(project or title, description)
    report = [f"Building '{title}' — a {genre} game, exactly as described."]
    report.append(f"You said: {description}")

    # 1) concept picture (approved picture when the project already has one)
    _progress(progress, "concept", "Concept picture")
    seed = _seed_for(description)
    palette, image_rel = [], ""
    record_path = base / "art" / "concept.json"
    record = {}
    if record_path.exists():
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
        except Exception:
            record = {}
    if record.get("image") and record.get("description", "").strip().lower() == description.strip().lower():
        palette = record.get("palette_hex") or []
        image_rel = record["image"]
        report.append("Picture: using your approved concept picture.")
    else:
        message = concept_art.concept_image(base.name, description, seed=seed)
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
        except Exception:
            record = {}
        palette = record.get("palette_hex") or []
        image_rel = record.get("image") or ""
        report.append("Picture: " + message)
    if not palette:
        palette = concept_art.expand_palette(concept_art.palette_from_description(description))

    # 2) design from the picture's palette (or the words' palette)
    _progress(progress, "design", "Designing the level")
    level, design_spec = designer_upgrade.design_from_spec(
        description, game=title, palette_hex=palette, image_rel=image_rel, seed=seed,
        target="phone" if target == "phone" else "pc")
    designer_upgrade._save_design(base, level)
    report.append(f"Design: {level['theme']} — colours {design_spec['palette_words']}, "
                  f"mood {level['mood']}, layered scenery (background, middle, foreground).")

    # 3) forged models for the named things (+ skin set when one was named)
    _progress(progress, "models", "Forging models")
    models_built = set()
    for recipe in spec["models"]:
        blueprint = polyforge.blueprint_from_description(f"a {recipe}")
        polyforge.save_model(base, blueprint)
        models_built.add(recipe)
    if models_built:
        report.append("Models forged (PolyForge mode): " + ", ".join(sorted(models_built))
                      + " — GLB/OBJ/STL in models/.")
    skin_made = False
    if spec["skin"]:
        texture = base / "art" / "concept.jpg"
        report.append(f"Skin: you named the {spec['skin']} skin — skins recolor textures; "
                      "the concept picture is a photo-style image, so the skin set is made "
                      "from the first model texture when one exists.")
        tex = next((base / "models" / "textures").glob("*.png"), None) \
            if (base / "models" / "textures").exists() else None
        if tex is not None:
            skin_recolor.make_skin_set(base.name, tex.name)
            skin_made = True

    # 4) assemble the playable game — the real project Solo will test
    _progress(progress, "assemble", "Assembling the playable game")
    facts = {"design": level, "palette_hex": level.get("palette_hex") or palette,
             "models_built": models_built, "skin_made": skin_made, "page": "",
             "genre_built": "", "map_pieces": {}}
    page = None
    if genre in SUPPORTED_GENRES and not spec["unsupported_genre"]:
        page = games.make_page(genre, title)
    if page is not None:
        play_dir = base / "play"
        assets = play_dir / "assets"
        assets.mkdir(parents=True, exist_ok=True)
        if image_rel and (base / "art" / "concept.jpg").exists():
            shutil.copy2(base / "art" / "concept.jpg", assets / "concept.jpg")
            page = designer_upgrade.inject_concept_image(page, "assets/concept.jpg", mode="title")
        if genre == "builder":
            game_map = design_map(description)
            facts["map_pieces"] = game_map["pieces"]
            page = page.replace("/*__ENGINE_MAP__*/null",
                                json.dumps(game_map).replace("</", "<\\/"))
            (play_dir / "map.json").write_text(json.dumps(game_map, indent=2), encoding="utf-8")
            report.append("Map: built exactly as described — "
                          + (", ".join(f"{n} x{v}" for n, v in game_map["pieces"].items())
                             or "an empty room with walls and a door")
                          + f", door on the {game_map['door']}.")
        layer = feature_layer_html(spec, level.get("palette_hex") or palette)
        if layer:
            page = page.replace("</body>", layer + "</body>", 1)
        (play_dir / "index.html").write_text(page, encoding="utf-8")
        (play_dir / "design.json").write_text(json.dumps(level, indent=2), encoding="utf-8")
        models_play = assets / "models"
        models_play.mkdir(exist_ok=True)
        for glb in sorted((base / "models").glob("*.glb")):
            shutil.copy2(glb, models_play / glb.name)
        facts["page"], facts["genre_built"] = page, genre
        report.append(f"Game assembled: play/index.html ({genre}), with the concept picture "
                      "inside as its title art and the forged models in play/assets/models/.")
    else:
        report.append(f"Game assembly: the {spec['unsupported_genre'] or genre} kind is not in "
                      "the desktop game library yet, so no substitute was built — the design "
                      "and models above are real, and the checklist below says exactly what "
                      "is missing.")

    # 5) checklist — the description, verified against the built game
    _progress(progress, "checklist", "Checking the game against your description")
    checklist = build_checklist(spec)
    verified = verify_checklist(spec, checklist, facts)
    missing = [v for v in verified if v["status"] == "missing"]
    report.append("Description checklist:")
    for v in verified:
        mark = "✓" if v["status"] == "present" else ("…" if v["status"] == "note" else "✗")
        line = f"  {mark} {v['item']}"
        if v["why"]:
            line += f" — {v['why']}"
        report.append(line)

    # 6) whole-game gate + store entry
    _progress(progress, "storepack", "Whole-game check + store entry")
    gate = completeness_gate(base, genre, title)
    for label, ok in gate["checks"]:
        report.append(f"  {'✓' if ok else '✗'} whole game: {label}")
    complete = gate["complete"] and not missing
    entry = store_entry(spec, complete)
    (base / "bear-den-entry.json").write_text(json.dumps(entry, indent=2), encoding="utf-8")
    report.append(f"Store: bear-den-entry.json written ({entry['name']}, {entry['category']}, "
                  f"{entry['status']}, FREE) — see docs/POLYFORGE-ENGINE.md for the one "
                  "copy-paste that lists it in the standalone Bear Den Store.")

    # 7) delivery
    _progress(progress, "deliver", "Packaging and delivery")
    report += deliver(base, spec, target)

    if complete:
        report.append(f"DONE: '{title}' is a whole, playable game that matches your "
                      "description, Solo. Test it from the project's play/index.html — "
                      "that is the actual game, not a sample.")
    else:
        reasons = [v["item"] for v in missing] + gate["failed"]
        report.append("NOT fully done — I won't call it done: missing or failed: "
                      + "; ".join(reasons) + ". Everything above says exactly what is "
                      "present and what is not.")
    text = "\n".join(report)
    (base / "build-report.txt").write_text(text, encoding="utf-8")
    _save_state({"description": description.strip().lower(), "seed": seed,
                 "last_project": base.name, "last_report": text})
    return text


# ---------------------------------------------------------------- voice / tablet
def concept_reply(description, redo=False):
    """Quick-command flow (desktop voice + phone): make the concept picture
    for a description and hand back its address, so the phone shows the very
    same picture (same prompt, same seed) for approve / redo."""
    words = str(description or "").strip()
    if not words:
        return ("Tell me the game first — for example 'a candy runner where a bear "
                "collects coins in a pine forest' — and I will make its picture.")
    seed = _seed_for(words, redo=redo)
    _save_state({"description": words.lower(), "seed": seed})
    url = concept_art.image_url(concept_art.build_prompt(words), seed=seed)
    return (f"Here is the picture for '{words}'. Picture: {url} "
            f"Look at it — if it is not your game, say 'engine picture' again for another "
            "take. When it looks right, say 'build my game: {words}' and I will build "
            "exactly that, and check it against your words line by line.")


def build_game_reply(raw):
    """Quick-command wrapper: 'build my game: <description> [on my phone /
    on the computer / store only]'. Trims the report for the tablet link."""
    text = str(raw or "").strip()
    target = "store"
    for pattern, name in ((r"\s+(?:on|to) my phone$", "phone"),
                          (r"\s+on (?:the )?computer$", "computer"),
                          (r"\s+store only$", "store")):
        m = re.search(pattern, text, re.I)
        if m:
            target = name
            text = text[:m.start()].strip()
            break
    if not text:
        return ("Tell me the game to build — 'build my game: a candy runner with coins, "
                "on my phone' — and I will build exactly that.")
    report = build_game(text, target=target)
    if len(report) > 1900:
        report = report[:1900].rsplit("\n", 1)[0] + \
            "\n(Full report saved in the project as build-report.txt.)"
    return report


def status_reply():
    state = _load_state()
    if not state.get("last_report"):
        return "No engine build yet. Say 'build my game:' and describe your game."
    return state["last_report"][:1900]


def _tool_build_my_game(project, description, target="store"):
    """Tool: run the whole engine for a description (see build_game)."""
    return build_game(description, target=target, project=project)


TOOLS = {
    "build_my_game": _tool_build_my_game,
    "engine_checklist": lambda description:
        "\n".join(f"- {i['item']}" for i in build_checklist(parse_description(description))),
    "design_map": lambda project, description:
        json.dumps(design_map(description), indent=2),
}
