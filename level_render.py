"""Show the level (item H): render a designed level's REAL data as a picture.

level_designer.design_special_level() produces the design as data (lanes,
blocked/open lanes, obstacles, scenery, city blocks, habitat zones, and the
theme's palette) — but until now Jarvis only ever DESCRIBED it in words,
and designer_upgrade's "picture-first" flow decorated it with an external
AI concept image that is NOT the design. This module draws the design
itself: the same segments/blocks/zones and the same palette the export
would build from, as a top-down map (SVG — no dependencies, shows natively
in the PC window and the phone app). Nothing here invents layout: every
box, lane and label comes straight from the level dict.
"""
import hashlib
import html
import json
import os
from pathlib import Path

from config import DATA_ROOT

DESIGNS_DIR = Path(os.environ.get(
    "JARVIS_LEVEL_DESIGNS", str(DATA_ROOT / "level_designs")))

# The themes name their colors in words; these are the hexes the renderer
# paints them with. Unknown names get a stable color from their hash, so a
# picture is always in the theme's own palette, never a stock image.
COLOR_HEX = {
    "pink": "#f78fb3", "mint": "#9fe8c1", "cream": "#fff3d6",
    "tomato red": "#e74c3c", "cheese gold": "#f5b041", "basil green": "#58b368",
    "ice blue": "#aed6f1", "white": "#f7f9f9", "pine green": "#1e8449",
    "red": "#c0392b", "green": "#27ae60", "gold": "#d4ac0d",
    "deep purple": "#4a235a", "star white": "#f4f6f7", "nebula pink": "#e84393",
    "midnight": "#1b2631", "pumpkin orange": "#e67e22", "ghost white": "#eaeded",
    "teal": "#148f77", "coral": "#ff7f6b", "sand": "#eddc9a",
    "black rock": "#2e2a26", "lava orange": "#ff6b1a", "ash grey": "#8d8d93",
    "leaf green": "#4caf50", "mushroom red": "#d32f2f", "sunbeam gold": "#ffd54f",
    "neon pink": "#ff2e88", "electric blue": "#2979ff", "jungle green": "#2e7d32",
    "bone white": "#efebe9", "volcano red": "#b71c1c", "marble white": "#fafafa",
    "sky blue": "#5dade2", "violet": "#8e44ad", "cyan glow": "#4dd0e1",
    "magenta": "#d81b60", "stone grey": "#7f8c8d", "banner red": "#a93226",
    "torch gold": "#f39c12", "sunset orange": "#fb8c00", "wood brown": "#795548",
    "chrome": "#b0bec5",
}


def color(name):
    key = str(name or "").strip().lower()
    if key in COLOR_HEX:
        return COLOR_HEX[key]
    digest = hashlib.md5(key.encode("utf-8")).hexdigest()
    return "#" + digest[:6]


def _esc(text):
    return html.escape(str(text if text is not None else ""))


def _text(x, y, s, size=13, fill="#f5f5f5", anchor="start", weight=""):
    w = f' font-weight="{weight}"' if weight else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
            f'font-family="sans-serif" text-anchor="{anchor}"{w}>{_esc(s)}</text>')


def _header(level, width):
    pal = [color(c) for c in level.get("palette", [])]
    parts = [f'<rect width="{width}" height="64" fill="#20242e"/>']
    parts.append(_text(16, 26, f"{level.get('theme', 'Level')} — {level.get('game', '')}",
                       17, "#ffffff", weight="bold"))
    parts.append(_text(16, 48,
                       f"{level.get('difficulty', '')} · {level.get('mood', '')} · "
                       f"you collect {level.get('collectible', '')}", 12, "#c9d1d9"))
    # the theme's palette, painted as itself
    x = width - 16 - len(pal) * 30
    for hexv in pal:
        parts.append(f'<rect x="{x}" y="18" width="24" height="28" rx="4" fill="{hexv}" stroke="#00000055"/>')
        x += 30
    return "".join(parts)


def _runner_svg(level, width=760):
    pal = [color(c) for c in level.get("palette", [])] or ["#888888"]
    track = pal[0]
    blocked_fill = "#2b2b33"
    segs = level.get("segments", [])
    lanes = int(level.get("lanes", 5))
    lane_w = 64
    track_w = lane_w * lanes
    track_x = (width - track_w) // 2
    y = 64
    parts = [_header(level, width)]
    parts.append(_text(track_x + track_w / 2, y + 20, "▼ START — you run downward ▼",
                       12, "#333333", anchor="middle", weight="bold"))
    y += 30
    for i, seg in enumerate(segs):
        h = max(58, min(112, int(seg.get("length_m", 160)) // 2))
        parts.append(f'<rect x="{track_x - 6}" y="{y}" width="{track_w + 12}" height="{h}" fill="{track}" opacity="0.28"/>')
        for lane in range(lanes):
            x = track_x + lane * lane_w
            blocked = lane in seg.get("blocked_lanes", [])
            fill = blocked_fill if blocked else pal[(i + lane) % len(pal)]
            parts.append(f'<rect x="{x + 2}" y="{y + 3}" width="{lane_w - 4}" height="{h - 6}" rx="7" fill="{fill}"/>')
            if blocked:
                parts.append(_text(x + lane_w / 2, y + h / 2 + 7, "✕", 19, "#ff8a80", anchor="middle", weight="bold"))
            else:
                parts.append(_text(x + lane_w / 2, y + h / 2 + 5, str(lane + 1), 12, "#00000088", anchor="middle"))
        # collectible dots ride the open lanes, in the pattern's spirit
        open_lanes = seg.get("open_lanes", [])
        for j, lane in enumerate(open_lanes):
            cx = track_x + lane * lane_w + lane_w / 2
            cy = y + 12 + (j * 17) % max(20, h - 24)
            parts.append(f'<circle cx="{cx}" cy="{cy}" r="4.5" fill="#fff59d" stroke="#8d6e00"/>')
        parts.append(_text(14, y + 20, seg.get("beat", ""), 12.5, "#333333", weight="bold"))
        parts.append(_text(14, y + 38, seg.get("move", "").title(), 11, "#666666"))
        parts.append(_text(width - 14, y + 20, seg.get("scenery", ""), 12, "#333333", anchor="end"))
        parts.append(_text(width - 14, y + 38, f"{seg.get('obstacle', '')} · {seg.get('length_m', '')}m", 11, "#666666", anchor="end"))
        y += h + 8
    parts.append(_text(track_x + track_w / 2, y + 16, "🏁 FINISH", 14, "#333333", anchor="middle", weight="bold"))
    y += 30
    parts.append(_text(16, y + 14, f"Dark lanes with a cross = {level.get('obstacles', ['obstacle'])[0]} blocking the lane   ● = {level.get('collectible', 'collectibles')}   Secret: behind the scenery — see the description.", 11, "#555555"))
    height = y + 26
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}"><rect width="{width}" height="{height}" fill="#f4f1ea"/>'
            + "".join(parts) + "</svg>")


def _city_svg(level, width=760):
    pal = [color(c) for c in level.get("palette", [])] or ["#888888"]
    parts = [_header(level, width)]
    cell_w, cell_h, gap = 168, 96, 10
    grid_w = 4 * cell_w + 3 * gap
    x0 = (width - grid_w) // 2
    y = 84
    parts.append(_text(width / 2, y - 8, "The district — every building can be entered (park and plaza are open ground)",
                       12, "#333333", anchor="middle"))
    for block in level.get("blocks", []):
        idx = level.get("blocks", []).index(block)
        row, col = divmod(idx, 4)
        x = x0 + col * (cell_w + gap)
        yy = y + row * (cell_h + gap)
        place = str(block.get("place", ""))
        open_ground = place in ("park", "plaza")
        fill = "#a5d6a7" if open_ground else pal[idx % len(pal)]
        parts.append(f'<rect x="{x}" y="{yy}" width="{cell_w}" height="{cell_h}" rx="9" fill="{fill}"/>')
        parts.append(_text(x + cell_w / 2, yy + 38, place.title(), 15, "#212121", anchor="middle", weight="bold"))
        parts.append(_text(x + cell_w / 2, yy + 58, block.get("scenery", ""), 10.5, "#424242", anchor="middle"))
        parts.append(_text(x + cell_w / 2, yy + 76, "open ground" if open_ground else "enterable", 10, "#555555", anchor="middle"))
    y = y + 4 * cell_h + 3 * gap + 22
    for m in level.get("missions", []):
        parts.append(_text(16, y, "Mission: " + str(m), 12, "#333333"))
        y += 18
    height = y + 8
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}"><rect width="{width}" height="{height}" fill="#f4f1ea"/>'
            + "".join(parts) + "</svg>")


def _habitat_svg(level, width=760):
    pal = [color(c) for c in level.get("palette", [])] or ["#888888"]
    parts = [_header(level, width)]
    zones = level.get("zones", [])
    cell_w, cell_h, gap = 232, 130, 14
    x0 = (width - (3 * cell_w + 2 * gap)) // 2
    y = 88
    parts.append(_text(width / 2, y - 10, "The habitat zones", 12.5, "#333333", anchor="middle", weight="bold"))
    for i, zone in enumerate(zones):
        row, col = divmod(i, 3)
        x = x0 + col * (cell_w + gap)
        yy = y + row * (cell_h + gap)
        parts.append(f'<rect x="{x}" y="{yy}" width="{cell_w}" height="{cell_h}" rx="12" fill="{pal[i % len(pal)]}"/>')
        parts.append(_text(x + cell_w / 2, yy + 44, zone.get("zone", ""), 17, "#212121", anchor="middle", weight="bold"))
        parts.append(_text(x + cell_w / 2, yy + 68, zone.get("scenery", ""), 11.5, "#333333", anchor="middle"))
        parts.append(_text(x + cell_w / 2, yy + 90, zone.get("activity", ""), 11.5, "#333333", anchor="middle"))
    rows = (len(zones) + 2) // 3
    height = y + rows * cell_h + (rows - 1) * gap + 18
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}"><rect width="{width}" height="{height}" fill="#f4f1ea"/>'
            + "".join(parts) + "</svg>")


def render_svg(level):
    """Draw the level dict itself as an SVG picture (top-down map)."""
    kind = level.get("kind", "runner")
    if kind == "city":
        return _city_svg(level)
    if kind == "habitat":
        return _habitat_svg(level)
    return _runner_svg(level)


def _slug(text):
    keep = [c if c.isalnum() else "-" for c in str(text or "level").lower()]
    slug = "".join(keep).strip("-") or "level"
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug[:48]


def render_level(level, description=""):
    """Render + save a level design; returns {file, name, svg} and remembers
    it as the latest design the apps can show."""
    svg = render_svg(level)
    DESIGNS_DIR.mkdir(parents=True, exist_ok=True)
    name = _slug(f"{level.get('game', 'game')}-{level.get('theme', 'level')}") + ".svg"
    path = DESIGNS_DIR / name
    path.write_text(svg, encoding="utf-8")
    latest = {"file": str(path), "name": name, "svg": svg,
              "description": description,
              "theme": level.get("theme", ""), "game": level.get("game", ""),
              "kind": level.get("kind", ""),
              "palette": level.get("palette", [])}
    try:
        (DESIGNS_DIR / "latest.json").write_text(json.dumps(latest), encoding="utf-8")
    except OSError:
        pass
    return {"file": str(path), "name": name, "svg": svg}


def latest_design():
    """The most recently rendered design (what the apps show by default)."""
    try:
        data = json.loads((DESIGNS_DIR / "latest.json").read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("svg"):
            return data
    except Exception:
        pass
    return None


def design_and_render(game="Candy Rush", theme="candy", difficulty="normal", seed=None):
    """Design a level, describe it, and DRAW it — the full item-H flow."""
    import level_designer
    level = level_designer.design_special_level(game, theme, difficulty, seed=seed)
    description = level_designer.describe_level(level)
    rendered = render_level(level, description=description)
    level["render"] = rendered
    return level, description, rendered
