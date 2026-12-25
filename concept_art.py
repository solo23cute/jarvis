"""Concept pictures for Jarvis's designer: a real image of the world first.

Merged in as part of the designer upgrade (see docs/DESIGNER-UPGRADE.md).

The idea, the way Solo asked for it: when Solo describes a level or a world,
Jarvis first MAKES A PICTURE of it, Solo looks at the picture, and only then
does Jarvis build the level to match. The picture can also be placed inside
the finished game (title art, backdrop, poster).

Pictures come from Pollinations' free image service
(https://image.pollinations.ai), the same free, keyless provider family
Jarvis already trusts for chat text in free_brain.py, and the same image
service Clicker — AI Buddy used before the merge. No key, no account.

Honest limits: the free service can be busy or slow, and picture quality is
whatever the free service gives. When no picture can be fetched, the palette
helpers below still build a colour palette from Solo's words, so designing
never fully blocks.
"""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

USER_AGENT = "Mozilla/5.0 (JarvisConceptArt; personal use)"
IMAGE_BASE = "https://image.pollinations.ai/prompt/"

BUSY_MESSAGE = "The free picture service is busy right now. Give it a minute and try again."
OFFLINE_MESSAGE = "I can't reach the internet right now. Check the connection and try again."
TROUBLE_MESSAGE = "The free picture service is having trouble right now. Try again in a little while."

# Colour words Solo might say -> hex. Used for the no-picture fallback palette
# and for naming what a picture's colours are close to.
COLOR_WORDS = {
    "red": "#d43a2f", "crimson": "#b01e28", "pink": "#f278a8", "rose": "#e5567c",
    "orange": "#ef7d31", "gold": "#e8a91c", "yellow": "#f2d13c", "cream": "#f6ead2",
    "mint": "#7fd8a4", "green": "#3f9e4d", "leaf green": "#57a639", "pine green": "#2e6b46",
    "teal": "#1f9e96", "cyan": "#35b6d9", "sky blue": "#6ec3e8", "blue": "#3366cc",
    "electric blue": "#2f7fe0", "deep purple": "#5b3a8e", "purple": "#7a4fa3",
    "violet": "#8a5fc0", "magenta": "#d13fa0", "nebula pink": "#e86aa8",
    "brown": "#7a4a2b", "wood brown": "#8a5a33", "sand": "#e0c184", "tan": "#cfa96f",
    "white": "#f4f6f8", "star white": "#f8fafc", "ice blue": "#bfe3f2", "snow": "#eef6fb",
    "grey": "#8b93a1", "gray": "#8b93a1", "ash grey": "#9aa0a8", "silver": "#c9ced6",
    "chrome": "#d7dde6", "black": "#17181c", "midnight": "#232338", "black rock": "#2b2b30",
    "coral": "#f2785c", "lava orange": "#f06423", "bone white": "#efe9dc",
    "marble white": "#f2efe8", "ghost white": "#eef1f6", "pumpkin orange": "#e07b24",
}


def build_prompt(description, style="colorful video game level concept art"):
    """Turn Solo's words into a picture prompt for the free image service."""
    words = re.sub(r"\s+", " ", str(description or "")).strip().rstrip(".")
    if not words:
        words = "a cheerful candy kingdom level with lollipop trees"
    return (f"{words}, {style}, wide view of the whole level, layered scenery with a "
            f"background, a middle ground and a foreground, bright clear colours, "
            f"no text, no words, no watermark")


def image_url(prompt, seed=1, width=1024, height=576):
    """The free Pollinations image address for a prompt (keyless, like Clicker used)."""
    quoted = urllib.parse.quote(str(prompt), safe="")
    return (f"{IMAGE_BASE}{quoted}?width={int(width)}&height={int(height)}"
            f"&seed={int(seed)}&nologo=true")


def fetch_image(prompt, dest_path, seed=1, timeout=60):
    """Download the concept picture to dest_path. Returns (ok, message).

    Plain-language errors only, mirroring free_brain.py: busy, offline, trouble.
    """
    dest = Path(dest_path)
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return False, f"I could not make the folder for the picture ({exc})."
    request = urllib.request.Request(image_url(prompt, seed=seed),
                                     headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = response.read()
    except urllib.error.HTTPError as exc:
        if exc.code in (402, 429, 503):
            return False, BUSY_MESSAGE
        return False, TROUBLE_MESSAGE
    except Exception:
        return False, OFFLINE_MESSAGE
    if len(data) < 2000:  # an error page or an empty reply, not a picture
        return False, TROUBLE_MESSAGE
    try:
        dest.write_bytes(data)
    except OSError as exc:
        return False, f"I could not save the picture ({exc})."
    return True, f"Saved the concept picture ({len(data) // 1024} KB)."


# ---------------------------------------------------------------- palettes
def rgb_to_hex(rgb):
    r, g, b = (max(0, min(255, int(c))) for c in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def hex_to_rgb(value):
    text = str(value or "").lstrip("#")
    if len(text) != 6:
        return (0, 0, 0)
    try:
        return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return (0, 0, 0)


def _close(a, b, step=32):
    return all(abs(int(x) - int(y)) <= step for x, y in zip(a, b))


def palette_from_samples(samples, count=6):
    """Pure palette logic: samples are ((r, g, b), how_many) pairs.

    Buckets near-identical colours together, keeps the most common buckets,
    and returns up to `count` hex colours, most common first.
    """
    buckets = []
    for rgb, amount in samples:
        for bucket in buckets:
            if _close(bucket[0], rgb):
                bucket[1] += int(amount)
                break
        else:
            buckets.append([tuple(rgb), int(amount)])
    buckets.sort(key=lambda b: -b[1])
    return [rgb_to_hex(b[0]) for b in buckets[:max(1, int(count))]]


def palette_from_image(path, count=6):
    """Dominant colours of a saved picture. Needs Pillow (Jarvis already uses
    it for art); returns [] when Pillow or the picture is unavailable."""
    try:
        from PIL import Image
    except ImportError:
        return []
    try:
        with Image.open(path) as img:
            small = img.convert("RGB").resize((64, 64))
            colors = small.getcolors(64 * 64) or []
    except Exception:
        return []
    return palette_from_samples([(rgb, n) for n, rgb in colors], count=count)


def palette_from_description(description, count=6):
    """Fallback palette from Solo's own colour words, in the order said."""
    text = " " + re.sub(r"[^a-z ]", " ", str(description or "").lower()) + " "
    found = []
    for word in sorted(COLOR_WORDS, key=len, reverse=True):
        if f" {word} " in text and COLOR_WORDS[word] not in found:
            found.append(COLOR_WORDS[word])
        if len(found) >= count:
            break
    return found


def expand_palette(base_hex, count=6):
    """Fill a short palette out to `count` colours with shade/tint companions,
    so a level always has a background, a mid colour and a bright accent."""
    palette = [c for c in dict.fromkeys(str(c).lower() for c in base_hex if c)]
    if not palette:
        palette = ["#f278a8", "#7fd8a4", "#f6ead2"]
    seed = hex_to_rgb(palette[0])
    companions = [
        rgb_to_hex(tuple(int(c * 0.45) for c in seed)),          # deep shade (backgrounds)
        rgb_to_hex(tuple(255 - int((255 - c) * 0.55) for c in seed)),  # soft tint (highlights)
        rgb_to_hex(tuple(int(c * 0.7) for c in hex_to_rgb(palette[-1]))),
    ]
    for extra in companions:
        if len(palette) >= count:
            break
        if extra not in palette:
            palette.append(extra)
    return palette[:count]


def nearest_color_name(hex_value):
    """Name the built-in colour word closest to a hex colour (for speaking)."""
    target = hex_to_rgb(hex_value)
    best, best_dist = "bright", None
    for word, hx in COLOR_WORDS.items():
        rgb = hex_to_rgb(hx)
        dist = sum((a - b) ** 2 for a, b in zip(target, rgb))
        if best_dist is None or dist < best_dist:
            best, best_dist = word, dist
    return best


def palette_words(palette):
    """Spoken-friendly colour list, e.g. 'pink, mint and cream'."""
    names = [nearest_color_name(c) for c in palette]
    names = list(dict.fromkeys(names))
    if not names:
        return "bright colours"
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


def concept_image(project, description, seed=1):
    """Tool: make a concept picture for a project and read its colours back.

    Saves art/concept.jpg inside the project and art/concept.json with the
    prompt, seed and palette. Say 'redo the picture' (designer_upgrade) for
    another take with a new seed.
    """
    import designer_upgrade  # local project-folder helper, lazy to avoid a cycle
    base = designer_upgrade.project_dir(project)
    prompt = build_prompt(description)
    dest = base / "art" / "concept.jpg"
    ok, message = fetch_image(prompt, dest, seed=int(seed))
    palette = palette_from_image(dest) if ok else []
    if not palette:
        palette = expand_palette(palette_from_description(description)
                                 or palette_from_description(prompt))
    record = {"description": str(description or ""), "prompt": prompt,
              "seed": int(seed), "palette_hex": palette,
              "image": "art/concept.jpg" if ok else "", "saved_at": int(time.time())}
    (base / "art").mkdir(exist_ok=True)
    (base / "art" / "concept.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    if not ok:
        return (f"{message} I still worked out a palette from your words: "
                f"{palette_words(palette)}. The design can use those colours, "
                f"and we can try the picture again in a minute.")
    return (f"{message} The colours in it are mostly {palette_words(palette)}. "
            f"Look at art/concept.jpg in the project. If it is not the world you "
            f"pictured, say 'redo the picture' and I will make another one before "
            f"we build anything.")


TOOLS = {
    "concept_image": concept_image,
}
