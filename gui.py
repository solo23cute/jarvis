"""Jarvis desktop window: its own screen with an animated voice orb, chat, voice and settings.

Jarvis.exe opens this window by default and starts the phone web app in the background.
Run `Jarvis.exe --console` (or `python launcher.py --text`) for the terminal mode.
"""
import threading
import time
import webbrowser


def enable_crisp_dpi():
    """Tell Windows this app draws at real pixels (no fuzzy bitmap stretch).

    Must run before any window is created. On a 125%/150% scaled display,
    without this Windows renders Jarvis small then stretches the picture,
    which is exactly the fuzzy look. Per-monitor aware = crisp text/rings.
    """
    try:
        import ctypes
        try:
            # PER_MONITOR_AWARE_V2
            ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
            return True
        except Exception:
            pass
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
            return True
        except Exception:
            pass
        ctypes.windll.user32.SetProcessDPIAware()
        return True
    except Exception:
        return False

# ------------------------------------------------- holographic sphere math
def _rotate_point(x, y, z, tilt, spin):
    """Rotate a 3D point: spin around the vertical axis, then tilt forward."""
    import math
    cs, sn = math.cos(spin), math.sin(spin)
    x, z = x * cs + z * sn, -x * sn + z * cs
    ct, st = math.cos(tilt), math.sin(tilt)
    y, z = y * ct - z * st, y * st + z * ct
    return x, y, z


def hologram_sphere_points(count=160, spin=0.0, tilt=0.42):
    """Evenly spread points on a unit sphere, rotated for this frame.

    Returns (x, y, depth) tuples; depth -1 is the far side, +1 the near
    side, so the drawing can make near particles bigger and brighter.
    """
    import math
    points = []
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(count):
        y = 1.0 - (i / max(count - 1, 1)) * 2.0
        r = math.sqrt(max(0.0, 1.0 - y * y))
        theta = golden * i
        x, yy, z = _rotate_point(math.cos(theta) * r, y, math.sin(theta) * r, tilt, spin)
        points.append((x, yy, z))
    return points


def hologram_wireframe(spin=0.0, tilt=0.42, latitudes=7, longitudes=10, segments=40):
    """Latitude/longitude lines of a unit sphere as projected polylines.

    Each line is a list of (x, y, depth) points, ready to scale and draw.
    """
    import math
    lines = []
    for i in range(1, latitudes + 1):
        lat = -math.pi / 2 + math.pi * i / (latitudes + 1)
        line = []
        for j in range(segments + 1):
            lon = math.pi * 2 * j / segments
            line.append(_rotate_point(math.cos(lat) * math.cos(lon), math.sin(lat),
                                      math.cos(lat) * math.sin(lon), tilt, spin))
        lines.append(line)
    for i in range(longitudes):
        lon = math.pi * i / longitudes
        line = []
        for j in range(segments + 1):
            lat = -math.pi / 2 + math.pi * j / segments
            line.append(_rotate_point(math.cos(lat) * math.cos(lon), math.sin(lat),
                                      math.cos(lat) * math.sin(lon), tilt, spin))
        lines.append(line)
    return lines


def hologram_orbit_ring(spin=0.0, tilt=1.15, radius=1.45, segments=72):
    """One tilted orbit ring around the sphere, as (x, y, depth) points."""
    import math
    ring = []
    for j in range(segments + 1):
        a = math.pi * 2 * j / segments
        ring.append(_rotate_point(math.cos(a) * radius, 0.0, math.sin(a) * radius, tilt, spin))
    return ring


# ------------------------------------------------- smooth glowing orb (arc-reactor style)
# Solo asked for the look other Jarvis builds use: not a wireframe globe,
# but a smooth glowing orb with segmented rings turning around it and a
# circular voice waveform. Original drawing code, no copied assets.
# ------------------------------------------------- colour themes
# Solo chose red and black, like her bears, as the default look.
# The Theme button in the header cycles Bear -> Classic -> Violet,
# and the choice is remembered for next time.
THEMES = {
    "bear": {
        "label": "🐻 Bear Red/Black",
        "bg": "#0a0103", "panel": "#1c0509", "line": "#c81e2b",
        "text": "#fff1f2", "mute": "#f0a6b0", "accent": "#ff2a3c",
        "accent2": "#ff6a5e", "ok": "#ff9a8a", "bright": "#ffd7db",
        "deep": "#4a060d", "mid": "#8f0f1d", "terminal": "#120204",
        "active": "#5c0a14", "send": "#c81e2b", "talk": "#5c0a14",
        "orb": {
            "calm":      ((255, 235, 236), (255, 42, 60),  (74, 6, 13),   (255, 60, 72),  0.30),
            "listening": ((255, 244, 230), (255, 122, 64), (80, 24, 4),   (255, 150, 80), 0.85),
            "speaking":  ((255, 240, 240), (255, 70, 80),  (96, 8, 18),   (255, 110, 110), 1.00),
            "thinking":  ((252, 232, 255), (200, 60, 120), (56, 8, 40),   (230, 90, 150), 0.60),
        },
    },
    "classic": {
        "label": "Classic Cyan",
        "bg": "#010a14", "panel": "#03182b", "line": "#1288c4",
        "text": "#eafaff", "mute": "#9fd8f2", "accent": "#19bfff",
        "accent2": "#27c4ff", "ok": "#34e6be", "bright": "#bff1ff",
        "deep": "#04263d", "mid": "#0a6aa8", "terminal": "#020f1c",
        "active": "#0a4a73", "send": "#0a6aa8", "talk": "#0a4a73",
        "orb": {
            "calm":      ((235, 252, 255), (64, 196, 255), (4, 52, 96),   (56, 200, 255), 0.30),
            "listening": ((240, 255, 248), (52, 230, 190), (3, 70, 66),   (64, 240, 200), 0.85),
            "speaking":  ((245, 253, 255), (80, 205, 255), (6, 58, 120),  (110, 220, 255), 1.00),
            "thinking":  ((248, 244, 255), (150, 130, 255), (38, 28, 96), (170, 150, 255), 0.60),
        },
    },
    "violet": {
        "label": "Violet",
        "bg": "#0d0318", "panel": "#1d0a33", "line": "#8b5cf6",
        "text": "#f5efff", "mute": "#c4aef0", "accent": "#a855f7",
        "accent2": "#c084fc", "ok": "#e9b8ff", "bright": "#e9d5ff",
        "deep": "#2e1065", "mid": "#6d28d9", "terminal": "#140826",
        "active": "#4c1d95", "send": "#7c3aed", "talk": "#4c1d95",
        "orb": {
            "calm":      ((248, 240, 255), (168, 85, 247), (46, 16, 101), (192, 132, 252), 0.30),
            "listening": ((255, 240, 252), (232, 121, 249), (74, 4, 78),  (240, 171, 252), 0.85),
            "speaking":  ((245, 243, 255), (139, 92, 246), (59, 7, 100),  (196, 181, 253), 1.00),
            "thinking":  ((238, 242, 255), (99, 102, 241), (30, 27, 75),  (165, 180, 252), 0.60),
        },
    },
}
THEME_ORDER = ["bear", "classic", "violet"]
DEFAULT_THEME = "bear"
_active_theme = DEFAULT_THEME


def theme_names():
    return list(THEME_ORDER)


def get_theme(name=None):
    return THEMES.get(name or _active_theme, THEMES[DEFAULT_THEME])


def active_theme_name():
    return _active_theme


def next_theme_name(name=None):
    cur = name or _active_theme
    i = THEME_ORDER.index(cur) if cur in THEME_ORDER else -1
    return THEME_ORDER[(i + 1) % len(THEME_ORDER)]


def _theme_file():
    import os
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Jarvis", "theme.txt")


def load_saved_theme():
    # The shared UI-styles registry (~/.jarvis/ui_style.json) wins when
    # it has an opinion — it is the one state the GUI, the hologram page
    # and the voice tools all agree on. Guarded: themes must never be
    # able to break startup.
    try:
        import ui_styles

        ui_styles.sync_from_persona_state()
        shared = ui_styles.current_style()
        if shared in THEMES:
            return shared
    except Exception:
        pass
    try:
        with open(_theme_file()) as fh:
            name = fh.read().strip().lower()
        if name in THEMES:
            return name
    except Exception:
        pass
    return DEFAULT_THEME


def save_theme(name):
    try:
        import os
        path = _theme_file()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write(name)
        return True
    except Exception:
        return False
    finally:
        # Keep the shared registry in step with the header button.
        try:
            import ui_styles

            ui_styles.record_external_choice(name)
        except Exception:
            pass


def set_active_theme(name):
    """Switch the palette globals + orb colours. Returns theme dict."""
    global _active_theme, BG, PANEL, LINE, TEXT, MUTE, PURPLE, BLUE, ORB_STATE_STYLE
    if name not in THEMES:
        name = DEFAULT_THEME
    _active_theme = name
    t = THEMES[name]
    BG, PANEL, LINE = t["bg"], t["panel"], t["line"]
    TEXT, MUTE = t["text"], t["mute"]
    PURPLE, BLUE = t["accent"], t["accent2"]
    ORB_STATE_STYLE = t["orb"]
    _ORB_BASE_CACHE.clear()
    _refresh_design()
    _refresh_hologram()
    return t


def _hex_rgb(value):
    v = value.lstrip("#")
    return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))


ORB_STATE_STYLE = THEMES[DEFAULT_THEME]["orb"]

# UI styles registry (ui_styles.py): the newer styles (Crimson, Gold,
# Emerald, Mono) live there so the GUI, the hologram page and the voice
# tools share one list. Merge them into the theme cycle; the three
# original themes above keep their exact values. Guarded — if the
# registry cannot load, the GUI keeps its original three themes.
try:
    import ui_styles as _ui_styles

    for _sid in _ui_styles.STYLE_ORDER:
        if _sid in THEMES:
            continue
        _s = _ui_styles.STYLES[_sid]
        THEMES[_sid] = {
            "label": _s["label"],
            **_s["palette"],
            "orb": {
                mode: (
                    _hex_rgb(e["core"]), _hex_rgb(e["mid"]), _hex_rgb(e["deep"]),
                    tuple(int(v) for v in e["glow"].split(",")), e["level"],
                )
                for mode, e in _s["orb"].items()
            },
        }
        THEME_ORDER.append(_sid)
except Exception:
    pass


# UI design profile (ui_styles.py DESIGNS): the SHAPE of the interface —
# orb ring style, animation speed, type families — as opposed to the
# theme's colours. Refreshed by set_active_theme. The defaults are the
# Classic Hologram profile itself, so the GUI is complete even if the
# registry cannot load.
DESIGN = {"id": "hologram", "label": "Classic Hologram",
          "orb_ring": "segmented", "motion_speed": 1.0,
          "font_gui": ("Segoe UI", "Consolas")}


def _refresh_design():
    """Pull the active design profile from the registry. Never raises."""
    global DESIGN
    try:
        import ui_styles

        DESIGN = {"id": ui_styles.current_design(),
                  **ui_styles.current_design_profile()}
    except Exception:
        pass
    return DESIGN


# UI hologram (ui_styles.py HOLOGRAMS): what the orb itself is built
# from — core type, ring system, waveform form, spin, pulse. Refreshed
# with the design. The default is the Classic Orb, so the GUI is
# complete even if the registry cannot load.
HOLOGRAM = {"id": "classic", "label": "Classic Orb", "core": "solid",
            "rings": "design", "particles": "none", "waveform": "bars",
            "spin": 1.0, "pulse": 0.5}


def _refresh_hologram():
    """Pull the active hologram profile from the registry. Never raises."""
    global HOLOGRAM
    try:
        import ui_styles

        HOLOGRAM = {"id": ui_styles.current_hologram(),
                    **ui_styles.current_hologram_profile()}
    except Exception:
        pass
    return HOLOGRAM


def orb_waveform_bars(count=72, phase=0.0, energy=0.3):
    """Circular voice waveform: (angle_radians, height_0_to_1) per bar.

    Layered sines make it move like a voice without needing the mic level;
    `energy` (how active Jarvis is) controls how tall the bars dance.
    """
    import math
    bars = []
    for i in range(count):
        a = math.pi * 2 * i / count
        v = (0.55 * math.sin(3 * a + phase * 5.0)
             + 0.30 * math.sin(7 * a - phase * 8.0)
             + 0.20 * math.sin(13 * a + phase * 13.0)
             + 0.15 * math.sin(23 * a - phase * 19.0))
        h = 0.12 + energy * max(0.0, 0.5 + 0.5 * v) ** 1.5
        bars.append((a, max(0.05, min(1.0, h))))
    return bars


def orb_ring_segments(phase=0.0, ring_style=None):
    """HUD rings around the orb, shaped by the active design.

    Returns [(radius_factor, [(start_deg, end_deg), ...], width_factor)].
    The Classic Hologram design (and the default) is the segmented
    arc-reactor dial: rings turning in opposite directions at different
    speeds. Other designs ask for other rings: "single" is one smooth
    ring (Soft Orb), "double" is two thin full rings (Workbench);
    "particles" (Galaxy) uses the segmented set plus a particle halo
    that _draw_orb_motion adds.
    """
    import math
    style = ring_style or DESIGN.get("orb_ring", "segmented")
    d = math.degrees(phase)
    if style == "single":
        a = (d * 10) % 360
        return [(1.44, [(a, a + 360)], 0.030)]
    if style == "double":
        a = (d * 14) % 360
        b = (-d * 9) % 360
        return [(1.36, [(a, a + 360)], 0.020),
                (1.58, [(b, b + 360)], 0.013)]

    def segs(offset, spans):
        out = []
        for start, length in spans:
            a = (start + offset) % 360
            out.append((a, a + length))
        return out
    return [
        (1.36, segs(d * 22, [(0, 86), (104, 52), (176, 118), (316, 30)]), 0.042),
        (1.50, segs(-d * 14, [(10, 38), (66, 96), (186, 44), (252, 82)]), 0.024),
        (1.64, segs(d * 8, [(0, 150), (180, 60), (262, 74)]), 0.016),
    ]


def _lerp(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def render_orb_frame(width, height, phase=0.0, state="calm", theme=None):
    """Render one smooth glowing-orb frame as a PIL Image (or None).

    Soft radial-gradient orb with a bright core and glass highlight,
    swirling energy arcs inside, segmented rings + tick dial around it,
    and a circular waveform that dances with Jarvis's state. Rendered
    supersampled with a blurred glow layer, then shrunk, so edges look
    smooth instead of jagged. Returns None if Pillow is unavailable.
    """
    import math
    try:
        from PIL import Image, ImageDraw, ImageFilter, ImageFont
    except Exception:
        return None
    _t = get_theme(theme)
    _orb = _t["orb"]
    core_c, mid_c, edge_c, ring_c, energy = _orb.get(state, _orb["calm"])
    SS = 1.5  # supersample for smooth edges
    W, H = int(width * SS), int(height * SS)
    cx, cy = W / 2, (H - 64 * SS) / 2
    pulse = 0.5 + 0.5 * math.sin(phase * 6)
    R = min(W, H - 64 * SS) * 0.285
    cache_key = (W, H, state, theme or _active_theme, HOLOGRAM.get("id", "classic"))
    cached = _ORB_BASE_CACHE.get(cache_key)
    if cached is not None:
        img = cached.copy()
        d = ImageDraw.Draw(img, "RGBA")
        _draw_orb_motion(d, cx, cy, R, SS, phase, state, ring_c, energy, pulse)
        _draw_orb_word(d, W, H, cx, SS, state, ImageFont, _hex_rgb(_t["text"]))
        return img.convert("RGB").resize((int(width), int(height)), Image.BILINEAR)
    img = Image.new("RGB", (W, H), _hex_rgb(_t["bg"]))
    # --- HUD backdrop: blueprint grid, scanlines, corner brackets
    bgd = ImageDraw.Draw(img, "RGBA")
    step = int(42 * SS)
    for gx in range(0, W, step):
        bgd.line([gx, 0, gx, H], fill=ring_c + (16,), width=1)
    for gy in range(0, H, step):
        bgd.line([0, gy, W, gy], fill=ring_c + (16,), width=1)
    for gx in range(0, W, step):
        for gy in range(0, H, step):
            bgd.ellipse([gx - 2, gy - 2, gx + 2, gy + 2], fill=ring_c + (42,))
    for sy in range(0, H, int(5 * SS)):
        bgd.line([0, sy, W, sy], fill=(0, 0, 0, 26), width=1)
    # faint range rings + crosshair through the core
    for f in (0.62, 0.92, 1.22):
        rr = min(W, H) * f / 2
        bgd.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=ring_c + (34,), width=max(1, int(SS)))
    bgd.line([0, cy, W, cy], fill=ring_c + (26,), width=1)
    bgd.line([cx, 0, cx, H], fill=ring_c + (26,), width=1)
    bl, bm = int(34 * SS), int(12 * SS)
    for sx, sy in ((bm, bm), (W - bm, bm), (bm, H - bm), (W - bm, H - bm)):
        dx = bl if sx < W / 2 else -bl
        dy = bl if sy < H / 2 else -bl
        bgd.line([sx, sy, sx + dx, sy], fill=ring_c + (220,), width=max(2, int(3 * SS)))
        bgd.line([sx, sy, sx, sy + dy], fill=ring_c + (220,), width=max(2, int(3 * SS)))

    # --- soft glow (drawn small, blurred, scaled up = cheap and smooth)
    glow = Image.new("RGBA", (W // 2, H // 2), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gcx, gcy, gR = cx / 2, cy / 2, R / 2
    for f, alpha in ((2.05, 26), (1.7, 40), (1.38, 62), (1.12, 90)):
        r = gR * f
        gd.ellipse([gcx - r, gcy - r, gcx + r, gcy + r], fill=ring_c + (alpha,))
    glow = glow.filter(ImageFilter.GaussianBlur(18)).resize((W, H), Image.BILINEAR)
    img = Image.alpha_composite(img.convert("RGBA"), glow)
    d = ImageDraw.Draw(img, "RGBA")

    # --- the orb itself: smooth radial gradient, light from upper-left.
    # Hologram variants: the Particle Sphere's ball is points (drawn
    # per-frame over a dark disc), the Wireframe Globe has no fill at
    # all, and the Waveform Ring's nucleus is a smaller orb.
    _holo_core = HOLOGRAM.get("core", "solid")
    if _holo_core == "particles":
        d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=edge_c + (255,))
    elif _holo_core == "wireframe":
        pass
    else:
        _orb_R = R * 0.45 if _holo_core == "nucleus" else R
        steps = 90
        for i in range(steps, 0, -1):
            t = i / steps  # 1 at rim -> 0 at centre
            r = _orb_R * t
            if t > 0.45:
                col = _lerp(mid_c, edge_c, (t - 0.45) / 0.55)
            else:
                col = _lerp(core_c, mid_c, t / 0.45)
            ox = -_orb_R * 0.16 * (1 - t)  # centre drifts toward the light
            oy = -_orb_R * 0.20 * (1 - t)
            d.ellipse([cx + ox - r, cy + oy - r, cx + ox + r, cy + oy + r], fill=col + (255,))

    _ORB_BASE_CACHE[cache_key] = img.copy()
    _draw_orb_motion(d, cx, cy, R, SS, phase, state, ring_c, energy, pulse)
    _draw_orb_word(d, W, H, cx, SS, state, ImageFont, _hex_rgb(_t["text"]))
    return img.convert("RGB").resize((int(width), int(height)), Image.BILINEAR)


_ORB_BASE_CACHE = {}


def _ellipse_points(cx, cy, rx, ry, rot=0.0, n=90):
    """Points around a tilted ellipse (gyroscope rings, globe lines)."""
    import math
    pts = []
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(n + 1):
        a = math.pi * 2 * i / n
        x, y = math.cos(a) * rx, math.sin(a) * ry
        pts.append((cx + x * cr - y * sr, cy + x * sr + y * cr))
    return pts


def _draw_orb_motion_holo(d, cx, cy, R, SS, phase, state, ring_c, energy, pulse):
    """The non-Classic holograms' moving parts (ui_styles.HOLOGRAMS).

    The Classic Orb keeps _draw_orb_motion exactly as shipped; every
    other hologram is drawn here from its registry parameters — core,
    rings, particles, waveform form, spin. Original drawing code.
    """
    import math
    hid = HOLOGRAM.get("id", "classic")
    ts = phase * HOLOGRAM.get("spin", 1.0)

    def core_dot(rf):
        r = R * rf * (1 + 0.05 * energy * pulse)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(248, 254, 255, 255))

    def wave_bars():
        for a, h in orb_waveform_bars(72, ts, energy):
            r1 = R * 1.06
            r2 = r1 + h * R * 0.17
            d.line([cx + math.cos(a) * r1, cy + math.sin(a) * r1,
                    cx + math.cos(a) * r2, cy + math.sin(a) * r2],
                   fill=ring_c + (int(90 + 150 * h),),
                   width=max(2, int(4 * SS)))

    def wave_ring(base_f):
        pts = []
        for i in range(91):
            a = math.pi * 2 * i / 90
            v = (0.55 * math.sin(3 * a + ts * 8.0)
                 + 0.30 * math.sin(7 * a - ts * 13.0)
                 + 0.20 * math.sin(13 * a + ts * 21.0))
            rr = R * base_f * (1 + 0.13 * energy * v)
            pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
        d.line(pts, fill=ring_c + (230,), width=max(2, int(3.5 * SS)),
               joint="curve")

    def single_ring(rf=1.42, alpha=150):
        rr = R * rf
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr],
                  outline=ring_c + (alpha,), width=max(2, int(2.5 * SS)))

    def halo(count=46):
        for i in range(count):
            ang = ts * (0.5 + (i % 5) * 0.13) * (1 if i % 2 else -1) + i * 2.39996
            rr = R * (1.18 + 0.55 * ((i * 37 % 23) / 23.0))
            px, py = cx + math.cos(ang) * rr, cy + math.sin(ang) * rr
            pr = max(1.2, SS * (1.1 + (i % 3) * 0.5))
            d.ellipse([px - pr, py - pr, px + pr, py + pr],
                      fill=ring_c + (90 + (i * 29) % 140,))

    if hid in ("gyroscope", "orbgyro"):
        core_dot(0.20)
        wave_ring(1.16)
        for k, tilt in enumerate((0.30, 0.52, 0.74)):
            rot = ts * (0.45 + 0.21 * k) * (1 if k % 2 == 0 else -1) + k * 1.05
            d.line(_ellipse_points(cx, cy, R * 1.30, R * 1.30 * tilt, rot),
                   fill=ring_c + (215 - 45 * k,),
                   width=max(2, int((4 - k) * SS)), joint="curve")
    elif hid in ("particle", "orbparticle"):
        n = 240
        ga = math.pi * (3 - math.sqrt(5))
        for i in range(n):
            y = 1 - (i / (n - 1)) * 2
            rad = math.sqrt(max(0.0, 1 - y * y))
            th = ga * i + ts * 0.9
            x, z = math.cos(th) * rad, math.sin(th) * rad
            front = (z + 1) / 2
            pr = (1.1 + 1.9 * front) * SS
            px, py = cx + x * R, cy + y * R
            d.ellipse([px - pr, py - pr, px + pr, py + pr],
                      fill=ring_c + (int(50 + 180 * front),))
        core_dot(0.07)
        wave_bars()
    elif hid in ("galaxy", "orbgalaxy"):
        for arm in range(3):
            for j in range(80):
                fr = j / 80
                ang = arm * 2.094 + fr * 4.4 + ts * 0.7 * (1.15 - fr * 0.55)
                rad = R * (0.07 + 0.96 * fr)
                px = cx + math.cos(ang) * rad
                py = cy + math.sin(ang) * rad * 0.92
                pr = (0.7 + 1.9 * (1 - fr)) * SS
                d.ellipse([px - pr, py - pr, px + pr, py + pr],
                          fill=ring_c + (int(200 - 110 * fr),))
        core_dot(0.13)
        wave_bars()
        single_ring(1.42)
        halo(30)
    elif hid in ("waveform", "orbwave"):
        core_dot(0.16)
        for k, tilt in enumerate((0.35, 0.60)):
            rot = ts * (0.8 - 0.3 * k) * (1 if k % 2 == 0 else -1) + k * 0.9
            d.line(_ellipse_points(cx, cy, R * 0.42, R * 0.42 * tilt, rot),
                   fill=ring_c + (140,), width=max(2, int(1.6 * SS)),
                   joint="curve")
            ea = ts * (1.6 - 0.5 * k) + k * 2.4
            ex, ey = math.cos(ea) * R * 0.42, math.sin(ea) * R * 0.42 * tilt
            px = cx + ex * math.cos(rot) - ey * math.sin(rot)
            py = cy + ex * math.sin(rot) + ey * math.cos(rot)
            pr = 2.6 * SS
            d.ellipse([px - pr, py - pr, px + pr, py + pr],
                      fill=(235, 252, 255, 255))
        wave_ring(0.80)
        single_ring(1.42)
    elif hid in ("glyph", "orbglyph"):
        for k in range(7):
            rr = R * (0.34 + 0.09 * k)
            start = math.degrees(ts) * (26 + 7 * k) * (1 if k % 2 else -1) + k * 57
            d.arc([cx - rr, cy - rr, cx + rr, cy + rr], start,
                  start + 105 + 18 * k, fill=(225, 250, 255, 78),
                  width=max(2, int(3.2 * SS)))
        core_dot(0.20)
        wave_bars()
        for i in range(24):
            a0 = math.radians(i * 15) + ts * 0.22
            rr = R * 1.20
            d.arc([cx - rr, cy - rr, cx + rr, cy + rr], math.degrees(a0),
                  math.degrees(a0) + 9.5,
                  fill=ring_c + (235 if i % 2 == 0 else 120,),
                  width=max(3, int(R * 0.062)))
        halo()
        try:
            from PIL import ImageFont as _IF
            try:
                _f = _IF.truetype("DejaVuSans-Bold.ttf", int(15 * SS))
            except Exception:
                _f = _IF.load_default()
            glyphs = "◆✦▲●■✚"
            scramble = int(phase * (9 if state == "thinking" else 1.5))
            for i in range(28):
                a = ts * 0.25 + i * math.pi * 2 / 28
                px = cx + math.cos(a) * R * 1.52
                py = cy + math.sin(a) * R * 1.52
                d.text((px, py), glyphs[(i + scramble) % len(glyphs)],
                       font=_f, fill=ring_c + (235 if i % 2 == 0 else 150,),
                       anchor="mm")
        except Exception:
            pass
    elif hid in ("globe", "orbglobe"):
        d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=ring_c + (220,),
                  width=max(2, int(2 * SS)))
        for lat in (-60, -30, 0, 30, 60):
            phi = math.radians(lat)
            lry = math.cos(phi) * R
            d.line(_ellipse_points(cx, cy - math.sin(phi) * R, lry, lry * 0.30),
                   fill=ring_c + (130,), width=max(2, int(1.6 * SS)),
                   joint="curve")
        for k in range(6):
            lam = ts * 0.5 + k * math.pi / 6
            rx = abs(math.cos(lam)) * R
            if rx < R * 0.04:
                continue
            d.line(_ellipse_points(cx, cy, rx, R),
                   fill=ring_c + (int(60 + 120 * abs(math.cos(lam))),),
                   width=max(2, int(1.6 * SS)), joint="curve")
        for n_i in range(3):
            na = ts * (0.6 + n_i * 0.17) + n_i * 2.1
            px, py = cx + math.cos(na) * R * 1.3, cy + math.sin(na) * R * 1.3
            pr = 3 * SS
            d.ellipse([px - pr, py - pr, px + pr, py + pr],
                      fill=ring_c + (230,))
        single_ring(1.46)
        halo(24)
    elif hid == "orbsaturn":
        # The Saturn Orb: a particle sphere wearing one wide, flat
        # tilted ring (Minhen96's Saturn morph shape as an orb).
        n = 240
        ga = math.pi * (3 - math.sqrt(5))
        for i in range(n):
            y = 1 - (i / (n - 1)) * 2
            rad = math.sqrt(max(0.0, 1 - y * y))
            th = ga * i + ts * 0.9
            x, z = math.cos(th) * rad, math.sin(th) * rad
            front = (z + 1) / 2
            pr = (1.1 + 1.9 * front) * SS
            px, py = cx + x * R, cy + y * R
            d.ellipse([px - pr, py - pr, px + pr, py + pr],
                      fill=ring_c + (int(50 + 180 * front),))
        core_dot(0.07)
        d.line(_ellipse_points(cx, cy, R * 1.52, R * 1.52 * 0.30, -0.42),
               fill=ring_c + (190,), width=max(2, int(3.2 * SS)),
               joint="curve")
        d.line(_ellipse_points(cx, cy, R * 1.66, R * 1.66 * 0.30, -0.42),
               fill=ring_c + (120,), width=max(2, int(1.6 * SS)),
               joint="curve")
        wave_bars()
    elif hid == "reactor":
        # The Reactor Rings: Tony's-Jarvis version — concentric
        # segmented rings turning at different speeds around the
        # bright core, a counter-turning arc ring, readout pips and
        # a fine tick dial outside them. Original drawing; design
        # inspiration only, no copied artwork.
        core_dot(0.20)
        for b in range(36):
            a0 = math.radians(b * 10) + ts * 0.30
            d.arc([cx - R * 1.17, cy - R * 1.17, cx + R * 1.17,
                   cy + R * 1.17], math.degrees(a0),
                  math.degrees(a0) + 6.6,
                  fill=ring_c + (235 if b % 3 == 0 else 120,),
                  width=max(3, int(R * 0.055)))
        for a_start, a_len in ((0.0, 2.2), (2.6, 0.7), (3.7, 1.4),
                               (5.5, 0.5)):
            a0 = a_start - ts * 0.52
            d.arc([cx - R * 1.34, cy - R * 1.34, cx + R * 1.34,
                   cy + R * 1.34], math.degrees(a0),
                  math.degrees(a0 + a_len),
                  fill=ring_c + (225,), width=max(2, int(3.5 * SS)))
        d.ellipse([cx - R * 1.45, cy - R * 1.45, cx + R * 1.45,
                   cy + R * 1.45], outline=ring_c + (130,),
                  width=max(2, int(2 * SS)))
        for dd in range(60):
            if dd % 3 == 2:
                continue
            pa = dd * math.pi / 30 - ts * 0.12
            px = cx + math.cos(pa) * R * 1.53
            py = cy + math.sin(pa) * R * 1.53
            pr = 1.6 * SS
            d.ellipse([px - pr, py - pr, px + pr, py + pr],
                      fill=ring_c + (200 if dd % 5 == 0 else 95,))
        for j in range(120):
            ta = math.pi * 2 * j / 120 + ts * 0.07
            major = j % 10 == 0
            tr = R * 1.66
            tr1 = tr - R * (0.105 if major else 0.045)
            d.line([cx + math.cos(ta) * tr1, cy + math.sin(ta) * tr1,
                    cx + math.cos(ta) * tr, cy + math.sin(ta) * tr],
                   fill=ring_c + (225 if major else 100,),
                   width=max(2, int((2.4 if major else 1.5) * SS)))
        halo(30)


def _draw_orb_motion(d, cx, cy, R, SS, phase, state, ring_c, energy, pulse):
    """The moving parts: swirl arcs, core pulse, waveform, rings, ticks."""
    import math
    if HOLOGRAM.get("id", "classic") not in ("classic", "orb", "orbface",
                                             "orbhead"):
        # The Original Jarvis Orb IS the classic composition, and the
        # Orb Face / Orb Head wear it too (their faces are web-canvas
        # drawings; the GUI's orb is the orb itself).
        _draw_orb_motion_holo(d, cx, cy, R, SS, phase, state,
                              ring_c, energy, pulse)
        return
    # swirling energy arcs inside the orb
    for k in range(7):
        rr = R * (0.34 + 0.09 * k)
        start = math.degrees(phase) * (26 + 7 * k) * (1 if k % 2 else -1) + k * 57
        d.arc([cx - rr, cy - rr, cx + rr, cy + rr], start, start + 105 + 18 * k,
              fill=(225, 250, 255, 78), width=max(2, int(3.2 * SS)))
    # bright core pulse + glass highlight
    core_r = R * (0.20 + 0.05 * energy * pulse)
    d.ellipse([cx - core_r, cy - core_r, cx + core_r, cy + core_r], fill=(248, 254, 255, 255))
    hx, hy, hr = cx - R * 0.40, cy - R * 0.48, R * 0.13
    d.ellipse([hx - hr, hy - hr * 0.55, hx + hr, hy + hr * 0.55], fill=(255, 255, 255, 34))
    # circular voice waveform just outside the orb
    wave_r = R * 1.06
    for a, h in orb_waveform_bars(72, phase, energy):
        r2 = wave_r + h * R * 0.17
        x1, y1 = cx + math.cos(a) * wave_r, cy + math.sin(a) * wave_r
        x2, y2 = cx + math.cos(a) * r2, cy + math.sin(a) * r2
        alpha = int(90 + 150 * h)
        d.line([x1, y1, x2, y2], fill=ring_c + (alpha,), width=max(2, int(4 * SS)))
        cap = max(1.5, 1.7 * SS)
        d.ellipse([x2 - cap, y2 - cap, x2 + cap, y2 + cap], fill=(220, 248, 255, alpha))
    # arc-reactor segment blocks: chunky trapezoid ring hugging the core
    for i in range(24):
        a0 = math.radians(i * 15) + phase * 0.22
        rr = R * 1.20
        alpha = 235 if i % 2 == 0 else 120
        d.arc([cx - rr, cy - rr, cx + rr, cy + rr], math.degrees(a0),
              math.degrees(a0) + 9.5, fill=ring_c + (alpha,), width=max(3, int(R * 0.062)))
    # HUD labels around the core
    try:
        from PIL import ImageFont as _IF
        try:
            _f = _IF.truetype("DejaVuSansMono-Bold.ttf", int(12 * SS))
        except Exception:
            _f = _IF.load_default()
        d.text((18 * SS, 16 * SS), "VOICE CORE // ONLINE", font=_f, fill=ring_c + (210,))
        d.text((18 * SS, 34 * SS), "WAVEFORM 72-BAR", font=_f, fill=ring_c + (150,))
        _t = "SYS." + state.upper()
        _bb = d.textbbox((0, 0), _t, font=_f)
        d.text((cx * 2 - 18 * SS - (_bb[2] - _bb[0]), 16 * SS), _t, font=_f, fill=ring_c + (210,))
    except Exception:
        pass
    # segmented rings turning around the orb
    for radius_f, spans, width_f in orb_ring_segments(phase):
        rr = R * radius_f
        wdt = max(2, int(R * width_f))
        for start, end in spans:
            d.arc([cx - rr, cy - rr, cx + rr, cy + rr], start, end,
                  fill=ring_c + (235,), width=wdt)
            for ang in (start, end):
                a = math.radians(ang)
                px, py = cx + math.cos(a) * rr, cy + math.sin(a) * rr
                cap = wdt / 2
                d.ellipse([px - cap, py - cap, px + cap, py + cap], fill=ring_c + (235,))
    # Galaxy design: a halo of orbiting particles around the rings
    # (aceFelix's ambient particle layer idea, in the orb's own colour).
    if DESIGN.get("orb_ring") == "particles":
        for i in range(46):
            ang = phase * (0.5 + (i % 5) * 0.13) * (1 if i % 2 else -1) + i * 2.39996
            rr = R * (1.18 + 0.55 * ((i * 37 % 23) / 23.0))
            px, py = cx + math.cos(ang) * rr, cy + math.sin(ang) * rr
            pr = max(1.2, SS * (1.1 + (i % 3) * 0.5))
            alpha = 90 + (i * 29) % 140
            d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=ring_c + (alpha,))
    # tick dial + orbiting nodes
    tick_r = R * 1.58
    for i in range(72):
        a = math.pi * 2 * i / 72 + phase * 0.35
        long_tick = (i % 6 == 0)
        r1 = tick_r - R * (0.055 if long_tick else 0.028)
        d.line([cx + math.cos(a) * r1, cy + math.sin(a) * r1,
                cx + math.cos(a) * tick_r, cy + math.sin(a) * tick_r],
               fill=ring_c + (200 if long_tick else 110,), width=max(2, int(2 * SS)))
    for i in range(5):
        a = phase * (1.1 if i % 2 else -0.8) + i * (math.pi * 2 / 5)
        rr = R * (1.50 if i % 2 else 1.36)
        px, py = cx + math.cos(a) * rr, cy + math.sin(a) * rr
        pr = R * 0.028
        d.ellipse([px - pr * 2.2, py - pr * 2.2, px + pr * 2.2, py + pr * 2.2],
                  fill=ring_c + (70,))
        d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(235, 252, 255, 255))


def _draw_orb_word(d, W, H, cx, SS, state, ImageFont, colour=(234, 250, 255)):
    word = {"calm": "READY", "listening": "LISTENING",
            "speaking": "SPEAKING", "thinking": "THINKING"}.get(state, "READY")
    font = None
    for name in ("segoeuib.ttf", "DejaVuSans-Bold.ttf", "arialbd.ttf"):
        try:
            font = ImageFont.truetype(name, int(30 * SS))
            break
        except Exception:
            continue
    if font is None:
        try:
            font = ImageFont.load_default(size=int(30 * SS))
        except Exception:
            font = ImageFont.load_default()
    spaced = " ".join(word)
    bbox = d.textbbox((0, 0), spaced, font=font)
    d.text((cx - (bbox[2] - bbox[0]) / 2, H - 52 * SS), spaced,
           font=font, fill=colour + (255,))


_GPU_CACHE = {"at": None, "info": None}


def system_stats():
    """Real CPU/RAM/disk percentages for the HUD gauges (stdlib only).

    Returns dict with 0-100 floats or None when a value is unavailable,
    so the HUD shows a dash instead of inventing a number. Also carries
    the GPU name and video-memory share (computer_check, cached).
    """
    import os
    import shutil
    stats = {"cpu": None, "ram": None, "disk": None}
    try:
        total, _used, free = shutil.disk_usage(os.path.expanduser("~"))
        if total:
            stats["disk"] = 100.0 * (total - free) / total
    except Exception:
        pass
    try:
        import psutil  # optional, present in some builds
        stats["cpu"] = float(psutil.cpu_percent(interval=None))
        stats["ram"] = float(psutil.virtual_memory().percent)
        return stats
    except Exception:
        pass
    try:  # Linux /proc/meminfo
        info = {}
        with open("/proc/meminfo") as fh:
            for line in fh:
                parts = line.split()
                if len(parts) >= 2:
                    info[parts[0].rstrip(":")] = float(parts[1])
        if info.get("MemTotal"):
            avail = info.get("MemAvailable", info.get("MemFree", 0))
            stats["ram"] = 100.0 * (info["MemTotal"] - avail) / info["MemTotal"]
    except Exception:
        pass
    try:  # Windows physical memory via ctypes
        import ctypes

        class _MemStatus(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        ms = _MemStatus()
        ms.dwLength = ctypes.sizeof(_MemStatus)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
            stats["ram"] = float(ms.dwMemoryLoad)
    except Exception:
        pass
    try:
        load = os.getloadavg()[0]
        stats["cpu"] = min(100.0, 100.0 * load / max(1, os.cpu_count() or 1))
    except Exception:
        pass
    # GPU name + memory share, cached: nvidia-smi is too heavy to poll
    # every second, and the card does not change while Jarvis runs.
    global _GPU_CACHE
    now = time.monotonic()
    if _GPU_CACHE["at"] is None or now - _GPU_CACHE["at"] > 60:
        _GPU_CACHE["at"] = now
        try:
            import computer_check
            _GPU_CACHE["info"] = computer_check._gpu()
        except Exception:
            _GPU_CACHE["info"] = None
    info = _GPU_CACHE.get("info") or {}
    stats["gpu"] = info.get("name") or None
    if info.get("vram_gb"):
        stats["gpu_pct"] = round(
            100.0 * (info.get("used_gb") or 0) / info["vram_gb"], 1)
    else:
        stats["gpu_pct"] = None
    return stats


def gauge_text(label, value):
    """One HUD gauge line, e.g. 'CPU  [██████░░░░]  57%'."""
    if value is None:
        return "%-4s [----------]   --" % label
    filled = int(round(max(0.0, min(100.0, value)) / 10.0))
    bar = "█" * filled + "░" * (10 - filled)
    return "%-4s [%s] %3d%%" % (label, bar, round(value))


BG = THEMES[DEFAULT_THEME]["bg"]
PANEL = THEMES[DEFAULT_THEME]["panel"]
LINE = THEMES[DEFAULT_THEME]["line"]
TEXT = THEMES[DEFAULT_THEME]["text"]
MUTE = THEMES[DEFAULT_THEME]["mute"]
PURPLE = THEMES[DEFAULT_THEME]["accent"]
BLUE = THEMES[DEFAULT_THEME]["accent2"]
RED = "#ef4444"
AMBER = "#f59e0b"


class JarvisWindow:
    def __init__(self, root):
        import tkinter as tk
        from tkinter import scrolledtext
        self.tk = tk
        self.root = root
        self.history = []
        self.state = "calm"
        self.voice_on = True
        self.listening = False
        self.hf_on = False
        self.call_on = False
        self.buddy_on = False
        self.buddy_win = None
        self.drive_on = False
        self.call_muted = False
        self.phase = 0.0
        self.turn_lock = threading.Lock()
        self.call_pending = False
        self.call_reply = ""
        self.link_url = ""
        self._link_prompted = set()
        self.link_var = tk.StringVar(value="Phone link: starting...")
        self.status_var = tk.StringVar(value="Ready")
        self.clock_var = tk.StringVar(value="")
        self.date_var = tk.StringVar(value="")
        self.session_state_var = tk.StringVar(value="READY")
        self.cpu_var = tk.StringVar(value=gauge_text("CPU", None))
        self.ram_var = tk.StringVar(value=gauge_text("RAM", None))
        self.disk_var = tk.StringVar(value=gauge_text("DISK", None))
        self.gpu_var = tk.StringVar(value="GPU  —")
        self._tick = 0
        set_active_theme(load_saved_theme())
        self.theme_name = active_theme_name()
        root.title("Jarvis")
        root.configure(bg=BG)
        root.geometry("1320x880")
        root.minsize(1020, 700)
        self._build(scrolledtext)
        self._animate()
        self._poll_link()
        try:
            import pc_call
            pc_call.subscribe(self._on_call_thread)
        except Exception:
            pass
        pc_num = ""
        try:
            import jarvis_numbers
            pc_num = jarvis_numbers.pc_number()
        except Exception:
            pass
        self._append("Jarvis", "Hi. I am Jarvis. This is my own window. Type here or tap Talk, and I will answer and act. "
                               "I also started the phone link so your phone can connect to me." +
                               (" My Jarvis PC number is " + pc_num + "." if pc_num else ""))

    # ------------------------------------------------------------ layout
    def _button(self, parent, text, command, bg=None, fg=None):
        tk = self.tk
        return tk.Button(parent, text=text, command=command,
                         bg=bg or self._t("panel"), fg=fg or self._t("text"),
                         activebackground=self._t("active"),
                         activeforeground=self._t("text"), relief="flat", padx=10, pady=5, cursor="hand2",
                         font=(DESIGN.get("font_gui", ("Segoe UI", "Consolas"))[1], 10, "bold"),
                         highlightthickness=1,
                         highlightbackground=self._t("line"), highlightcolor=self._t("accent2"), bd=0)


    def _t(self, key):
        return get_theme(self.theme_name)[key]

    def cycle_theme(self):
        """Theme switcher: Bear Red/Black -> Classic Cyan -> Violet."""
        old = get_theme(self.theme_name)
        self.theme_name = next_theme_name(self.theme_name)
        new = set_active_theme(self.theme_name)
        save_theme(self.theme_name)
        # recolour every widget: map each old palette colour to the new one
        mapping = {}
        for key in ("bg", "panel", "line", "text", "mute", "accent",
                    "accent2", "ok", "bright", "deep", "mid", "terminal",
                    "active", "send", "talk"):
            mapping[old[key].lower()] = new[key]
        # extra hard-coded shades used in the layout
        mapping.update({"#7fe3ff": new["accent2"], "#9fe8c8": new["ok"],
                        "#ffffff": new["text"], "#fff": new["text"]})
        def walk(widget):
            for opt in ("bg", "fg", "activebackground", "activeforeground",
                        "highlightbackground", "highlightcolor",
                        "insertbackground", "selectcolor"):
                try:
                    cur = str(widget.cget(opt)).lower()
                except Exception:
                    continue
                if cur in mapping:
                    try:
                        widget.configure(**{opt: mapping[cur]})
                    except Exception:
                        pass
            for child in widget.winfo_children():
                walk(child)
        walk(self.root)
        try:
            self.chat.tag_config("me", foreground=new["accent2"])
            self.chat.tag_config("jarvis", foreground=new["ok"])
            self.chat.tag_config("body", foreground=new["text"])
        except Exception:
            pass
        try:
            # The design's type families follow the theme live on the two
            # surfaces that carry the look: the header title and the chat.
            fam = DESIGN.get("font_gui", ("Segoe UI", "Consolas"))
            self.title_label.configure(font=(fam[0], 26, "bold"))
            self.chat.tag_config("me", font=(fam[1], 11, "bold"))
            self.chat.tag_config("jarvis", font=(fam[1], 11, "bold"))
            self.chat.tag_config("body", font=(fam[1], 11))
        except Exception:
            pass
        self.theme_btn.configure(text="Theme: " + new["label"])
        self.status_var.set("Theme: " + new["label"])
        self._append("Jarvis", "Theme changed to " + new["label"] + ".")

    def _panel(self, parent, title):
        tk = self.tk
        frame = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        tk.Label(frame, text=title, bg=PANEL, fg=self._t("accent2"), font=("Consolas", 11, "bold"),
                 anchor="w").pack(fill="x", padx=10, pady=(8, 2))
        tk.Frame(frame, bg=LINE, height=1).pack(fill="x", padx=10, pady=(0, 6))
        return frame

    def _hud_label(self, parent, text=None, var=None, size=10, fg=None, bold=False, pady=1):
        tk = self.tk
        kw = {"textvariable": var} if var is not None else {"text": text}
        lbl = tk.Label(parent, bg=self._t("panel"), fg=fg or self._t("text"), anchor="w", justify="left",
                       font=(DESIGN.get("font_gui", ("Segoe UI", "Consolas"))[1], size,
                             "bold" if bold else "normal"), **kw)
        lbl.pack(fill="x", padx=10, pady=pady)
        return lbl

    def _build(self, scrolledtext):
        tk = self.tk
        # ---- top HUD bar
        header = tk.Frame(self.root, bg=BG, highlightthickness=1, highlightbackground=LINE)
        header.pack(fill="x", padx=10, pady=(10, 6))
        self.title_label = tk.Label(header, text="J . A . R . V . I . S", bg=BG,
                                     fg=self._t("bright"),
                                     font=(DESIGN.get("font_gui", ("Segoe UI", "Consolas"))[0],
                                           26, "bold"))
        self.title_label.pack(side="left", padx=(14, 6), pady=6)
        tk.Label(header, text="●", bg=BG, fg=self._t("ok"), font=("Segoe UI", 14)).pack(side="left")
        tk.Label(header, textvariable=self.status_var, bg=BG, fg=MUTE,
                 font=("Consolas", 12, "bold")).pack(side="left", padx=6)
        self.theme_btn = self._button(header, "Theme: " + get_theme(self.theme_name)["label"], self.cycle_theme)
        self.theme_btn.pack(side="right", padx=(3, 12), pady=8)
        self.voice_btn = self._button(header, "Voice: On", self.toggle_voice)
        self.voice_btn.pack(side="right", padx=(3, 12), pady=8)
        try:
            import voice as _voice
            _label = _voice.VOICE_STYLES[_voice.voice_style()]["label"]
        except Exception:
            _label = "Bear Jarvis"
        self.voice_style_btn = self._button(
            header, "Voice style: " + _label, self.cycle_voice_style)
        self.voice_style_btn.pack(side="right", padx=(3, 12), pady=8)
        self._button(header, "Full app", self.open_app).pack(side="right", padx=3, pady=8)
        self._button(header, "Switch", self.open_switcher).pack(side="right", padx=3, pady=8)
        self._button(header, "Settings", self.open_settings).pack(side="right", padx=3, pady=8)
        self._button(header, "Call phone", self.call_phone_dialog).pack(side="right", padx=3, pady=8)
        tk.Label(header, textvariable=self.clock_var, bg=BG, fg=self._t("accent2"),
                 font=("Consolas", 16, "bold")).pack(side="right", padx=14)
        self.call_var = tk.StringVar(value="")
        self.call_banner = tk.Label(self.root, textvariable=self.call_var, bg="#5b1220", fg="#fecdd3",
                                    font=("Segoe UI", 10, "bold"), pady=4, wraplength=900)

        # ---- cockpit: left telemetry | central orb | right session
        main = tk.Frame(self.root, bg=BG)
        self.main_frame = main
        main.pack(fill="both", expand=True, padx=10, pady=2)
        main.columnconfigure(0, minsize=248)
        main.columnconfigure(1, weight=1)
        main.columnconfigure(2, minsize=248)
        main.rowconfigure(0, weight=1)

        left = tk.Frame(main, bg=BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        sys_panel = self._panel(left, "// SYSTEM")
        sys_panel.pack(fill="x", pady=(0, 6))
        self._hud_label(sys_panel, var=self.cpu_var, fg=self._t("bright"))
        self._hud_label(sys_panel, var=self.ram_var, fg=self._t("bright"))
        self._hud_label(sys_panel, var=self.disk_var, fg=self._t("bright"))
        self._hud_label(sys_panel, var=self.gpu_var, fg=self._t("bright"), size=9)
        self._hud_label(sys_panel, text="", pady=2)
        sub_panel = self._panel(left, "// SUBSYSTEMS")
        sub_panel.pack(fill="x", pady=(0, 6))
        for name in ("VOICE CORE", "BRAIN", "MEMORY", "LEVEL DESIGNER", "CODING HELP"):
            self._hud_label(sub_panel, text="●  " + name + "  ONLINE", fg=self._t("ok"), size=9)
        self.phone_state_var = tk.StringVar(value="●  PHONE LINK  STARTING")
        self._hud_label(sub_panel, var=self.phone_state_var, fg=self._t("ok"), size=9)
        self.brain_state_var = tk.StringVar(value="●  LILBEAR BRAIN  CHECKING")
        self._hud_label(sub_panel, var=self.brain_state_var, fg=self._t("ok"), size=9)
        threading.Thread(target=self._refresh_brain_state, daemon=True).start()
        self._hud_label(sub_panel, text="", pady=2)
        cmd_panel = self._panel(left, "// QUICK COMMANDS")
        cmd_panel.pack(fill="both", expand=True)
        grid = tk.Frame(cmd_panel, bg=PANEL)
        grid.pack(fill="x", padx=8, pady=(0, 8))
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)
        commands = (("Time", "what time is it"), ("Weather", "weather"), ("News", "news"),
                    ("Joke", "tell me a joke"), ("Briefing", "daily briefing"),
                    ("Storage", "how much storage"), ("Downloads", "open downloads"),
                    ("OneDrive", "open onedrive"), ("Drive", "open google drive"),
                    ("Design level", "design a candy level for candy rush"),
                    ("Lilbear", "ask lilbear to say hello"), ("Two brains", "ask both brains what you can do"))
        for i, (label, cmd) in enumerate(commands):
            self._button(grid, label, lambda c=cmd: self.send(c)).grid(
                row=i // 2, column=i % 2, sticky="ew", padx=2, pady=2)

        center = tk.Frame(main, bg=BG, highlightthickness=1, highlightbackground=LINE)
        center.grid(row=0, column=1, sticky="nsew")
        self.canvas = tk.Canvas(center, width=720, height=520, bg=BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        right = tk.Frame(main, bg=BG)
        right.grid(row=0, column=2, sticky="nsew", padx=(6, 0))
        ses_panel = self._panel(right, "// SESSION")
        ses_panel.pack(fill="x", pady=(0, 6))
        self._hud_label(ses_panel, var=self.clock_var, size=22, fg=self._t("text"), bold=True, pady=2)
        self._hud_label(ses_panel, var=self.date_var, size=10, fg=MUTE)
        self._hud_label(ses_panel, text="STATE", size=9, fg=self._t("accent2"), bold=True, pady=(8, 0))
        self._hud_label(ses_panel, var=self.session_state_var, size=16, fg=self._t("ok"), bold=True)
        self._hud_label(ses_panel, text="Say 'Jarvis' or tap Talk.", size=9, fg=MUTE, pady=(4, 8))
        dir_panel = self._panel(right, "// DIRECTIVES")
        dir_panel.pack(fill="x", pady=(0, 6))
        for label, cmd in (("🎙  Talk to Jarvis", None),
                           ("Design a level", "design a food level for candy rush"),
                           ("Help me code", "help me code"),
                           ("Daily briefing", "daily briefing"),
                           ("What can you do?", "what can you do")):
            if cmd is None:
                btn = self._button(dir_panel, label, self.talk, bg=self._t("talk"))
            else:
                btn = self._button(dir_panel, label, lambda c=cmd: self.send(c))
            btn.pack(fill="x", padx=8, pady=2)
        tk.Frame(dir_panel, bg=PANEL, height=6).pack()
        log_panel = self._panel(right, "// MISSION LOG")
        log_panel.pack(fill="both", expand=True)
        self._hud_label(log_panel, text="▸ HUD online", size=9, fg=MUTE)
        self._hud_label(log_panel, text="▸ Voice core ready", size=9, fg=MUTE)
        self._hud_label(log_panel, text="▸ Awaiting command…", size=9, fg=MUTE)

        # ---- dialogue terminal
        term = tk.Frame(self.root, bg=BG, highlightthickness=1, highlightbackground=LINE)
        term.pack(fill="x", padx=10, pady=(6, 4))
        tk.Label(term, text="// DIALOGUE TERMINAL", bg=BG, fg=self._t("accent2"),
                 font=("Consolas", 10, "bold"), anchor="w").pack(fill="x", padx=10, pady=(6, 2))
        self.chat = scrolledtext.ScrolledText(
            term, height=7, bg=self._t("terminal"), fg=TEXT, insertbackground=TEXT, relief="flat", wrap="word",
            font=("Consolas", 11), padx=10, pady=8, highlightthickness=0)
        self.chat.tag_config("me", foreground=self._t("accent2"), font=("Consolas", 11, "bold"))
        self.chat.tag_config("jarvis", foreground=self._t("ok"), font=("Consolas", 11, "bold"))
        self.chat.tag_config("body", foreground=TEXT, font=("Consolas", 11))
        self.chat.configure(state="disabled")
        self.chat.pack(fill="x", padx=8, pady=(0, 8))
        row = tk.Frame(self.root, bg=BG)
        row.pack(fill="x", padx=10, pady=4)
        tk.Label(row, text=">", bg=BG, fg=self._t("ok"), font=("Consolas", 16, "bold")).pack(side="left", padx=(4, 6))
        self.entry = tk.Entry(row, bg=self._t("terminal"), fg=TEXT, insertbackground=self._t("ok"), relief="flat",
                              font=("Consolas", 13), highlightthickness=1, highlightbackground=LINE,
                              highlightcolor=self._t("accent2"))
        self.entry.pack(side="left", fill="x", expand=True, ipady=8)
        self.entry.bind("<Return>", lambda event: self._send_entry())
        self.root.bind_all("<Control-Alt-j>", lambda event: self.hotkey_ask())
        self.root.bind_all("<Escape>", lambda event: self.stop_drive("Stopped with Esc, Solo. You have control back."))
        self._button(row, "SEND", self._send_entry, bg=self._t("send"), fg=self._t("text")).pack(side="left", padx=(8, 0))
        self._button(row, "🎙 TALK", self.talk, bg=self._t("talk")).pack(side="left", padx=(6, 0))
        self.hf_var = tk.BooleanVar(value=False)
        tk.Checkbutton(row, text="Always listen", variable=self.hf_var, command=self.toggle_hands_free,
                       bg=BG, fg=MUTE, selectcolor=PANEL, activebackground=BG, activeforeground=TEXT,
                       font=("Consolas", 10)).pack(side="left", padx=(8, 0))
        linkrow = tk.Frame(self.root, bg=BG)
        linkrow.pack(fill="x", padx=10, pady=(0, 10))
        tk.Label(linkrow, textvariable=self.link_var, bg=BG, fg=MUTE, font=("Consolas", 9), anchor="w").pack(
            side="left", fill="x", expand=True)
        self._button(linkrow, "Forget phone", self.forget_tablets).pack(side="right")
        callrow = tk.Frame(self.root, bg=BG)
        callrow.pack(fill="x", padx=10, pady=(0, 10))
        self.call_var = tk.StringVar(value="Phone-call style: tap Call Jarvis, then just talk.")
        tk.Label(callrow, textvariable=self.call_var, bg=BG, fg=MUTE,
                 font=("Consolas", 9), anchor="w").pack(side="left", fill="x", expand=True)
        self._button(callrow, "📴 End call", self.end_call).pack(side="right")
        self._button(callrow, "✋ Interrupt", self.interrupt_call).pack(side="right")
        self.call_mute_btn = self._button(callrow, "🔇 Mute", self.toggle_call_mute)
        self.call_mute_btn.pack(side="right")
        self._button(callrow, "📞 Call Jarvis", self.start_call).pack(side="right")
        self._button(callrow, "✅ Do what screen says", self.do_what_screen_says).pack(side="right")
        self._button(callrow, "🔊 Read screen", self.read_screen_aloud).pack(side="right")
        buddyrow = tk.Frame(self.root, bg=BG)
        buddyrow.pack(fill="x", padx=10, pady=(0, 10))
        tk.Label(buddyrow, text="🐻 Cursor buddy (Ctrl+Alt+J asks Jarvis) — screenshot only when you ask",
                 bg=BG, fg=MUTE, font=("Consolas", 9), anchor="w").pack(side="left", fill="x", expand=True)
        self._button(buddyrow, "🎙 Dictate type", self.dictate_type).pack(side="right")
        self._button(buddyrow, "🚗 Drive mode", self.drive_mode).pack(side="right")
        self._button(buddyrow, "👉 Teach / point", self.teach_point).pack(side="right")
        self._button(buddyrow, "🧭 Walk me through", self.walkthrough_start).pack(side="right")
        self._button(buddyrow, "🐻 Cursor buddy", self.toggle_buddy).pack(side="right")
        self._button(buddyrow, "⏰ Start with Windows", self.toggle_autostart).pack(side="right")
        ghrow = tk.Frame(self.root, bg=BG)
        ghrow.pack(fill="x", padx=10, pady=(0, 10))
        self.github_var = tk.StringVar(value="🐙 GitHub: not connected — connect once, Jarvis remembers you")
        try:
            import github_connect as _gh
            _st = _gh.connection_status()
            if _st["connected"]:
                self.github_var.set("🐙 GitHub: connected as " + _st["login"] + " (remembered)")
        except Exception:
            pass
        tk.Label(ghrow, textvariable=self.github_var, bg=BG, fg=MUTE,
                 font=("Consolas", 9), anchor="w").pack(side="left", fill="x", expand=True)
        self._button(ghrow, "🐙 Connect GitHub / My repos", self.open_github).pack(side="right")
        makerrow = tk.Frame(self.root, bg=BG)
        makerrow.pack(fill="x", padx=10, pady=(0, 10))
        tk.Label(makerrow, text="🛠 App maker — take an app apart, re-craft it in your style (only apps you own)",
                 bg=BG, fg=MUTE, font=("Consolas", 9), anchor="w").pack(side="left", fill="x", expand=True)
        self._button(makerrow, "♻️ Re-craft an app", self.recraft_start).pack(side="right")
        self._button(makerrow, "🔍 Take it apart", self.reengineer_start).pack(side="right")

    # ------------------------------------------------------------ chat
    def _append(self, who, text):
        self.chat.configure(state="normal")
        tag = "me" if who == "You" else "jarvis"
        self.chat.insert("end", who + ": ", (tag,))
        self.chat.insert("end", str(text) + "\n\n", ("body",))
        self.chat.see("end")
        self.chat.configure(state="disabled")

    def _send_entry(self):
        text = self.entry.get().strip()
        if not text:
            return
        self.entry.delete(0, "end")
        self.send(text)

    def send(self, text):
        text = str(text or "").strip()
        if not text:
            return
        self._append("You", text)
        try:
            import quick_commands
            reply = quick_commands.handle(text)
        except Exception:
            reply = None
        if reply:
            self._append("Jarvis", reply)
            self._speak(reply)
            self.status_var.set("Ready")
            return
        self.state = "thinking"
        self.status_var.set("Thinking...")
        threading.Thread(target=self._turn, args=(text,), daemon=True).start()

    def _turn(self, text):
        with self.turn_lock:
            try:
                from agent import run_turn

                def emit(kind, value):
                    self.root.after(0, self._on_emit, kind, value)

                run_turn(text, self.history, emit)
            except Exception as exc:
                self.root.after(0, self._append, "Jarvis", "I hit a problem: " + str(exc))
        self.root.after(0, self._turn_done)

    def _on_emit(self, kind, value):
        if kind == "say":
            self._append("Jarvis", value)
            if self.call_pending:
                self.call_reply = (self.call_reply + " " + str(value)).strip()
            self._speak(value)
        else:
            text = str(value)
            if len(text) > 1400:
                text = text[:1400] + "..."
            self._append("Tool", text)

    def _turn_done(self):
        if self.state == "thinking":
            self.state = "calm"
            self.status_var.set("Ready")
        if self.call_pending:
            reply = self.call_reply or "Done."
            self.call_pending = False
            self.call_reply = ""
            self.status_var.set("Call answered - calling your phone back with the answer")
            def call_back():
                try:
                    import phone
                    phone.phone_call(reply[:1500])
                except Exception:
                    pass
            threading.Thread(target=call_back, daemon=True).start()
            self.root.after(9000, self._end_call_banner)

    # ------------------------------------------------------------ calls from the phone
    def _on_call_thread(self, call):
        self.root.after(0, self._on_call, call)

    def _on_call(self, call):
        text = str((call or {}).get("text", "")).strip()
        self.call_var.set("Incoming call from Jarvis on your phone" + ((": " + text[:140]) if text else ""))
        try:
            self.call_banner.pack(fill="x", padx=10, pady=(0, 4), before=self.main_frame)
        except Exception:
            pass
        self._append("Jarvis", "Incoming call from your phone." + ((" " + text) if text else ""))
        self.call_pending = True
        self.call_reply = ""
        self.send(text or "Hi, this is Jarvis on your PC. Tell me what to do.")

    def _end_call_banner(self):
        if not self.call_pending:
            self.call_var.set("")
            try:
                self.call_banner.pack_forget()
            except Exception:
                pass
            if self.state == "calm":
                self.status_var.set("Ready")

    # ------------------------------------------------------------ speech out
    def _speak(self, text):
        if not self.voice_on:
            return
        self.state = "speaking"
        self.status_var.set("Speaking...")

        def work():
            problem = ""
            try:
                import voice
                spoken = voice.speak(str(text)[:2000])
                if not spoken:
                    problem = voice.last_speech_error() or \
                        "no speech engine answered"
            except Exception as exc:
                problem = str(exc)
            self.root.after(0, self._speak_done, problem)

        threading.Thread(target=work, daemon=True).start()

    def _speak_done(self, problem=""):
        if self.state == "speaking":
            self.state = "calm"
            self.status_var.set("Ready")
        if problem:
            # Speech used to fail in total silence (the exception was
            # swallowed and the exe discards its printed output). Say
            # so, in the HUD and in the chat, so it can be fixed.
            self.status_var.set("Voice problem — Jarvis could not speak")
            self._append("Jarvis", "I could not speak that out loud: "
                         + problem + ". My voice settings are in the "
                         "Switch panel; the speech server starts with "
                         "the app.")

    def cycle_voice_style(self):
        """Bear Jarvis -> Anime Bright -> Lilbear Playful (warm, upbeat, sassy).
        The choice is remembered for next time."""
        try:
            import voice
            label = voice.set_voice_style(voice.next_voice_style())
        except Exception:
            label = None
        if label:
            self.voice_style_btn.configure(text="Voice style: " + label)
            self.status_var.set("Voice style: " + label)
            self._append("Jarvis", "Voice style: " + label + ". I will remember that, Solo.")
            self._speak("Hi Solo, this is my " + label + " voice. How do I sound?")

    def toggle_voice(self):
        self.voice_on = not self.voice_on
        self.voice_btn.config(text="Voice: On" if self.voice_on else "Voice: Off")
        self.status_var.set("Voice on" if self.voice_on else "Voice off")

    # ------------------------------------------------------------ speech in
    def _voice_ready(self):
        try:
            import voice
            return voice.available()
        except Exception:
            return False

    def talk(self):
        if self.listening:
            return
        if not self._voice_ready():
            self._append("Jarvis", "I cannot reach a microphone right now. Type your message here and I will answer.")
            return
        self.listening = True
        self.state = "listening"
        self.status_var.set("Listening...")

        def work():
            heard = ""
            try:
                import voice
                heard = voice.listen(timeout=8)
            except Exception:
                heard = ""
            self.root.after(0, self._heard, heard)

        threading.Thread(target=work, daemon=True).start()

    def _heard(self, heard):
        self.listening = False
        if self.state == "listening":
            self.state = "calm"
        heard = str(heard or "").strip()
        if heard:
            self.status_var.set("Ready")
            self.send(heard)
        else:
            self.status_var.set("I did not hear anything. Tap Talk and try again.")

    # ------------------------------------------------------------ phone call
    def start_call(self):
        """Phone-call style like lilbear: continuous voice conversation,
        playful voice, mute / interrupt / end call."""
        if self.call_on:
            return
        if not self._voice_ready():
            self._append("Jarvis", "I cannot reach a microphone for a call. Type here instead.")
            return
        try:
            import voice
            voice.set_voice_style("lilbear")
        except Exception:
            pass
        self.call_on = True
        self.call_muted = False
        self.call_var.set("📞 On call with Jarvis — just talk. Mute / Interrupt / End call anytime.")
        self._append("Jarvis", "Call connected, playful voice on. Just talk to me, Solo.")
        threading.Thread(target=self._call_loop, daemon=True).start()

    def _call_loop(self):
        import voice
        try:
            voice.speak("Hi Solo, it is me! We are on a call now. Just talk to me.")
        except Exception:
            pass
        misses = 0
        while self.call_on:
            if self.call_muted:
                time.sleep(0.4)
                continue
            self.root.after(0, lambda: self.call_var.set("📞 Listening… talk to me, Solo."))
            try:
                heard = voice.listen(timeout=10)
            except Exception:
                heard = ""
            if not self.call_on:
                break
            heard = str(heard or "").strip()
            if not heard:
                misses += 1
                if misses >= 3:
                    misses = 0
                    try:
                        voice.speak("I did not hear you, Solo. I am still here.")
                    except Exception:
                        pass
                continue
            misses = 0
            low = heard.lower()
            if any(w in low for w in ("bye", "goodbye", "end call", "hang up")):
                self.root.after(0, self.end_call)
                break
            self.root.after(0, lambda h=heard: self._append("You", h))
            reply = ""
            try:
                import quick_commands
                reply = quick_commands.system_handle(heard) or quick_commands.handle(heard) or ""
            except Exception:
                reply = ""
            if not reply:
                try:
                    from agent import run_turn
                    chunks = []
                    run_turn(heard, self.history, chunks.append)
                    reply = " ".join(chunks).strip()
                except Exception:
                    reply = "Hehe, my brain hiccuped. Say that again, Solo?"
            if reply and self.call_on:
                self.root.after(0, lambda r=reply: self._append("Jarvis", r))
                try:
                    voice.speak(reply[:1200])
                except Exception:
                    pass
        self.root.after(0, lambda: self.call_var.set(
            "Phone-call style: tap Call Jarvis, then just talk."))

    def toggle_call_mute(self):
        self.call_muted = not self.call_muted
        self.call_mute_btn.configure(text="🎙 Unmute" if self.call_muted else "🔇 Mute")
        self.call_var.set("📞 Muted — Jarvis is waiting quietly." if self.call_muted
                          else "📞 Listening… talk to me, Solo.")

    def interrupt_call(self):
        try:
            import voice
            voice.stop_speaking()
        except Exception:
            pass
        self.call_muted = False
        self.call_var.set("📞 Interrupted — I am listening, Solo.")

    def end_call(self):
        if not self.call_on:
            return
        self.call_on = False
        self.call_muted = False
        try:
            import voice
            voice.stop_speaking()
        except Exception:
            pass
        self.call_var.set("Phone-call style: tap Call Jarvis, then just talk.")
        self._append("Jarvis", "Call ended. Talk soon, Solo!")

    # ------------------------------------------------------------ read screen
    def _screen_text(self):
        """OCR the screen if pytesseract+Pillow are installed; else None."""
        try:
            import pytesseract
            from PIL import ImageGrab
            return pytesseract.image_to_string(ImageGrab.grab()).strip()
        except Exception:
            return None

    def read_screen_aloud(self):
        """Read on-screen text aloud slowly (accessibility, like lilbear)."""
        def work():
            text = self._screen_text()
            if not text:
                msg = ("I cannot read this screen yet, Solo. Desktop screen "
                       "reading needs OCR installed; on your tablet, Jarvis "
                       "Mobile reads screens with Accessibility permission.")
                self.root.after(0, lambda: self._append("Jarvis", msg))
                self._speak(msg)
                return
            clean = " ".join(text.split())[:1200]
            self.root.after(0, lambda: self._append("Jarvis", "Reading your screen: " + clean))
            try:
                import voice
                voice.set_voice_style("lilbear")
                voice.speak("Okay Solo, reading your screen slowly. " + clean)
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()

    def do_what_screen_says(self):
        """Follow a clear on-screen instruction, asking before risky steps."""
        def work():
            import re
            text = self._screen_text() or ""
            m = re.search(r"\b(?:tap|click|press|select|choose|open)\s+"
                          r"(?:the\s+)?([A-Za-z][A-Za-z0-9 ]{0,28}?)(?:\s+button|\s+to\b|[.!?,]|$)",
                          text, re.I)
            if not m:
                msg = "The screen does not tell me a clear step, Solo. I will read it instead."
                self.root.after(0, lambda: self._append("Jarvis", msg))
                self.read_screen_aloud()
                return
            step = m.group(1).strip()
            risky = bool(re.search(r"buy|pay|send|delete|login|password|install",
                                   step, re.I))
            def ask():
                from tkinter import messagebox
                ok = messagebox.askyesno(
                    "Jarvis",
                    'The screen says: "' + step + '".'
                    + (" That looks risky, Solo." if risky else "")
                    + " Should Jarvis do it?")
                if not ok:
                    self._append("Jarvis", "Okay, I will not do that step.")
                    return
                self.send("open " + step)
            self.root.after(0, ask)
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------ cursor buddy / drive
    def hotkey_ask(self):
        """Ctrl+Alt+J: ask Jarvis by voice (screenshot only if you ask)."""
        self.entry.focus_set()
        self.talk()

    def toggle_buddy(self):
        """Red/black bear buddy that sits next to your cursor."""
        if self.buddy_on:
            self.buddy_on = False
            if self.buddy_win is not None:
                try:
                    self.buddy_win.destroy()
                except Exception:
                    pass
                self.buddy_win = None
            self.status_var.set("Cursor buddy off.")
            return
        tk = self.tk
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        try:
            win.attributes("-transparentcolor", "magenta")
            bg = "magenta"
        except Exception:
            bg = "#120202"
        label = tk.Label(win, text="🐻", font=("Segoe UI Emoji", 22), bg=bg, fg="#ff2a2a")
        label.pack()
        self.buddy_win = win
        self.buddy_on = True
        self.status_var.set("Cursor buddy on — it follows your mouse. Ctrl+Alt+J asks Jarvis.")
        self._buddy_follow()

    def _buddy_follow(self):
        if not self.buddy_on or self.buddy_win is None:
            return
        try:
            x = self.root.winfo_pointerx()
            y = self.root.winfo_pointery()
            self.buddy_win.geometry("+%d+%d" % (x + 18, y + 14))
        except Exception:
            pass
        self.root.after(60, self._buddy_follow)

    def _find_on_screen(self, label):
        """OCR-locate a word on screen. Screenshot taken only when asked."""
        try:
            import pytesseract
            from PIL import ImageGrab
            img = ImageGrab.grab()
            data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
            wanted = label.lower().strip()
            for i, word in enumerate(data.get("text", [])):
                if wanted in str(word).lower():
                    return (data["left"][i] + data["width"][i] // 2,
                            data["top"][i] + data["height"][i] // 2,
                            data["left"][i], data["top"][i],
                            data["width"][i], data["height"][i])
        except Exception:
            return None
        return None

    def _annotate(self, box, label):
        """Circle + arrow + label overlay pointing at a screen spot."""
        tk = self.tk
        cx, cy, left, top, w, h = box
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        try:
            win.attributes("-transparentcolor", "magenta")
            bg = "magenta"
        except Exception:
            bg = "#120202"
        size = max(w, h) + 90
        win.geometry("%dx%d+%d+%d" % (size, size, left - 45, top - 45))
        canvas = tk.Canvas(win, width=size, height=size, bg=bg, highlightthickness=0)
        canvas.pack()
        canvas.create_oval(28, 28, size - 28, size - 28, outline="#ff2a2a", width=5)
        canvas.create_line(8, 8, 42, 42, fill="#ff2a2a", width=6, arrow="last")
        canvas.create_text(size // 2, 16, text="🐻 " + label, fill="#ffffff",
                           font=("Consolas", 12, "bold"))
        self.root.after(6000, win.destroy)

    def teach_point(self):
        """Step-by-step teach: point at it, wait for Solo to click."""
        from tkinter import simpledialog
        label = simpledialog.askstring("Jarvis teach", "What should Jarvis point at?")
        if not label:
            return
        def work():
            box = self._find_on_screen(label)
            if not box:
                msg = ("I could not find \u201c" + label + "\u201d on screen, Solo. "
                       "Desktop pointing needs OCR installed; tablet Jarvis points with Accessibility.")
                self.root.after(0, lambda: self._append("Jarvis", msg))
                self._speak(msg)
                return
            self.root.after(0, lambda: self._annotate(box, label))
            msg = "See the red circle, Solo? Click " + label + " when you are ready. I will wait."
            self.root.after(0, lambda: self._append("Jarvis", msg))
            self._speak(msg)
        threading.Thread(target=work, daemon=True).start()

    def walkthrough_start(self):
        """Guided walkthrough: Jarvis speaks one step at a time and points."""
        from tkinter import simpledialog
        task = simpledialog.askstring("Jarvis walkthrough", "What should Jarvis walk you through?")
        if not task:
            return
        def work():
            import walkthrough
            msg = walkthrough.execute_walkthrough({"action": "start", "task": task})
            self.root.after(0, lambda: self._append("Jarvis", msg))
        threading.Thread(target=work, daemon=True).start()

    def reengineer_start(self):
        """Take it apart: describe an app in plain words -> feature blueprint."""
        from tkinter import simpledialog
        name = simpledialog.askstring("Jarvis take it apart", "App name (you can leave this blank):")
        if name is None:
            return
        description = simpledialog.askstring(
            "Jarvis take it apart",
            "Describe the app in plain words — what does it do?\n"
            "(For a file list too, ask Jarvis by voice or chat with the list pasted in.)")
        if description is None:
            return
        def work():
            import reengineer
            msg = reengineer.execute_reengineer(
                {"action": "analyze", "name": name, "description": description})
            self.root.after(0, lambda: self._append("Jarvis", msg))
        threading.Thread(target=work, daemon=True).start()

    def recraft_start(self):
        """Re-craft: pick an APK or source ZIP -> blueprint, then build fresh."""
        from tkinter import filedialog
        path = filedialog.askopenfilename(
            title="Pick an app file to re-craft (only apps you own)",
            filetypes=[("App files", "*.apk *.zip"), ("All files", "*.*")])
        if not path:
            return
        def work():
            import recraft
            msg = recraft.execute_recraft({"action": "inspect", "path": path})
            self.root.after(0, lambda: self._append("Jarvis", msg))
            if msg.startswith("REMAKECRAFT FEATURE BLUEPRINT"):
                self.root.after(0, lambda: self._recraft_offer_build(path))
        threading.Thread(target=work, daemon=True).start()

    def _recraft_offer_build(self, source_path):
        from tkinter import messagebox, simpledialog
        if not messagebox.askyesno("Jarvis re-craft",
                "Blueprint done. Build a fresh app from it now?\n"
                "Only re-craft apps you own or are licensed to study."):
            return
        name = simpledialog.askstring("Jarvis re-craft", "New app name:")
        if not name:
            return
        theme = simpledialog.askstring(
            "Jarvis re-craft",
            "Theme: bear (Bear Red & Black), ocean, forest, sunset, purple, or mono:")
        if theme is None:
            return
        def work():
            import recraft
            msg = recraft.execute_recraft({"action": "build", "path": source_path,
                                           "name": name,
                                           "theme": theme.strip().lower() or "bear"})
            self.root.after(0, lambda: self._append("Jarvis", msg))
        threading.Thread(target=work, daemon=True).start()

    def drive_mode(self):
        """Drive mode: with Solo's OK, Jarvis moves the mouse / types.
        Esc or moving the mouse yourself takes control back instantly."""
        from tkinter import messagebox, simpledialog
        label = simpledialog.askstring("Jarvis drive", "What should Jarvis click? (words on screen)")
        if not label:
            return
        risky = any(w in label.lower() for w in
                    ("buy", "pay", "send", "delete", "login", "password", "install"))
        if not messagebox.askyesno("Jarvis drive",
                'Jarvis will move your mouse and click "' + label + '".'
                + (" That looks risky, Solo." if risky else "")
                + " Esc or moving your mouse takes control back. OK?"):
            self._append("Jarvis", "Okay, I will not drive.")
            return
        def work():
            box = self._find_on_screen(label)
            if not box:
                self.root.after(0, lambda: self._append(
                    "Jarvis", "I could not find that on screen, Solo."))
                return
            try:
                import pyautogui
            except Exception:
                self.root.after(0, lambda: self._append(
                    "Jarvis", "Drive mode needs pyautogui installed on this computer, Solo."))
                return
            self.drive_on = True
            self.root.after(0, lambda: self._annotate(box, label))
            start = pyautogui.position()
            steps = 24
            for i in range(1, steps + 1):
                if not self.drive_on:
                    return
                now = pyautogui.position()
                expected = (start[0] + (box[0] - start[0]) * (i - 1) / steps,
                            start[1] + (box[1] - start[1]) * (i - 1) / steps)
                if i > 2 and (abs(now[0] - expected[0]) > 60 or abs(now[1] - expected[1]) > 60):
                    self.stop_drive("You moved the mouse, Solo — control is yours again.")
                    return
                pyautogui.moveTo(start[0] + (box[0] - start[0]) * i / steps,
                                 start[1] + (box[1] - start[1]) * i / steps, duration=0.03)
            if self.drive_on:
                pyautogui.click()
                self.drive_on = False
                self.root.after(0, lambda: self._append("Jarvis", "Clicked " + label + ", Solo."))
        threading.Thread(target=work, daemon=True).start()

    def stop_drive(self, message):
        if self.drive_on:
            self.drive_on = False
            self._append("Jarvis", message)
            self.status_var.set(message)

    def dictate_type(self):
        """Dictation: talk, Jarvis types it where your cursor is."""
        def work():
            try:
                import voice
                heard = voice.listen(timeout=10)
            except Exception:
                heard = ""
            heard = str(heard or "").strip()
            if not heard:
                self.root.after(0, lambda: self._append("Jarvis", "I did not hear dictation, Solo."))
                return
            try:
                import pyautogui
                pyautogui.typewrite(heard, interval=0.01)
                msg = "Typed: " + heard
            except Exception:
                msg = "Dictation heard: " + heard + " (typing needs pyautogui on this computer)"
            self.root.after(0, lambda: self._append("Jarvis", msg))
        self._append("Jarvis", "Dictation on — click where text should go, then talk.")
        threading.Thread(target=work, daemon=True).start()

    def toggle_autostart(self):
        try:
            import standalone
            msg = standalone.set_autostart(not standalone.autostart_enabled())
        except Exception:
            msg = "Autostart works in the standalone Jarvis app on Windows, Solo."
        self._append("Jarvis", msg)
        self.status_var.set(msg)

    def toggle_hands_free(self):
        if self.hf_var.get():
            if not self._voice_ready():
                self.hf_var.set(False)
                self._append("Jarvis", "I cannot reach a microphone for always-listen. Type here instead.")
                return
            self.hf_on = True
            self._append("Jarvis", "Always listen is on. Say 'Jarvis' and then your request. Turn it off with the box.")
            threading.Thread(target=self._hands_loop, daemon=True).start()
        else:
            self.hf_on = False
            self.status_var.set("Ready")

    def _hands_loop(self):
        try:
            from config import WAKE_WORD
            import voice
        except Exception:
            self.hf_on = False
            return
        while self.hf_on:
            try:
                heard = voice.listen(timeout=15).lower().strip()
            except Exception:
                time.sleep(1)
                continue
            if not self.hf_on:
                break
            if not heard or WAKE_WORD not in heard:
                continue
            command = heard.split(WAKE_WORD, 1)[1].strip(" ,.")
            if not command:
                self.root.after(0, lambda: self.status_var.set("Yes?"))
                try:
                    command = voice.listen(timeout=8).lower().strip()
                except Exception:
                    command = ""
            if command and self.hf_on:
                self.root.after(0, self.send, command)

    # ------------------------------------------------------------ phone link and app
    def _poll_link(self):
        try:
            import config
            if config.TOKEN_FILE.exists():
                token = config.TOKEN_FILE.read_text(encoding="utf-8").strip()
                host = "127.0.0.1"
                try:
                    import server
                    host = server.lan_address()
                except Exception:
                    pass
                url = "http://%s:%d/?token=%s" % (host, config.WEB_PORT, token)
                self.link_url = url
                try:
                    import phone_link
                    status = phone_link.link_status(host, "")
                    self.link_var.set("Phone link (same WiFi): " + status["text"])
                    for req in status["pending"]:
                        if req["requestId"] not in self._link_prompted:
                            self._link_prompted.add(req["requestId"])
                            self._prompt_phone_allow(req)
                except Exception:
                    self.link_var.set("Phone link: " + url)
        except Exception:
            pass
        self.root.after(2000, self._poll_link)

    def _prompt_phone_allow(self, req):
        """PC-side Allow prompt: Solo's one tap lets the phone in.

        Runs on the Tk thread (called from _poll_link). Approving issues
        the remembered session (phone_link -> tablet_link store); denying
        issues nothing. This is the ONLY pairing step on the PC — there
        is no code to read or type anywhere.
        """
        try:
            from tkinter import messagebox
            import phone_link
            allow = messagebox.askyesno(
                "Jarvis — phone connecting",
                (req.get("device") or "Solo's phone") +
                " wants to connect to Jarvis on this computer.\n\n"
                "Allow it? Jarvis will remember this phone, so this is "
                "the only time you tap this (until you Forget it).")
            if allow:
                result = phone_link.approve(req["requestId"])
                msg = result.get("message") or "Phone connected."
            else:
                phone_link.deny(req["requestId"])
                msg = "Okay — that phone was not let in."
            self.status_var.set(msg)
            self._append("Jarvis", msg)
        except Exception:
            pass

    def new_pairing_code(self):
        """Buried fallback only (not shown as a button): a fresh code for
        hand-pairing when discovery is blocked. Remembered phones stay."""
        try:
            import tablet_link
            code = tablet_link.reset_pairing_code()
            self.status_var.set("New fallback pairing code: " + code)
            self._append("Jarvis", "New fallback pairing code: " + code +
                         ". Phones Jarvis already remembers stay connected. "
                         "Use Forget phone to unpair them. Same WiFi only.")
        except Exception:
            pass
        self._poll_link()

    def forget_tablets(self):
        """Revoke every remembered phone pairing (unpair for good)."""
        try:
            import tablet_link
            count = tablet_link.forget_all()
            self.status_var.set("Forgot %d remembered phone(s)." % count)
            self._append("Jarvis", "Forgot %d remembered phone(s). "
                         "They will need to tap Connect and get your Allow "
                         "tap to connect again." % count)
        except Exception:
            pass
        self._poll_link()


    def open_github(self):
        """GitHub window: connect once (remembered), repos, files, branch,
        edit/commit, PR, Actions. Merge/delete always ask Solo first."""
        tk = self.tk
        import github_connect as gh
        from tkinter import messagebox, simpledialog
        win = tk.Toplevel(self.root)
        win.title("Jarvis GitHub — your repos")
        win.configure(bg=BG)
        win.geometry("860x640")
        state = {"repo": "", "branch": "main", "path": "", "sha": "", "prs": []}
        status = tk.StringVar(value="")
        tk.Label(win, textvariable=status, bg=BG, fg=TEXT,
                 font=("Segoe UI", 11, "bold"), wraplength=820, justify="left").pack(
                     anchor="w", padx=14, pady=(12, 4))

        def refresh_status(msg=""):
            st = gh.connection_status()
            base = ("Connected as " + st["login"] + " — remembered, connect once only."
                    if st["connected"] else
                    "Not connected. " + gh.SETUP_STEPS)
            status.set(base + (("\n" + msg) if msg else ""))
            if hasattr(self, "github_var"):
                self.github_var.set("🐙 GitHub: " + (
                    "connected as " + st["login"] + " (remembered)"
                    if st["connected"] else "not connected"))

        def run_bg(fn, done):
            def work():
                try:
                    out = fn()
                    self.root.after(0, lambda: done(out, ""))
                except Exception as exc:
                    self.root.after(0, lambda e=exc: done(None, str(e)))
            threading.Thread(target=work, daemon=True).start()

        def client():
            return gh.GitHubClient.from_saved()

        # connect row: ONE tap. Device flow with the public client id bundled
        # in config.py -- Solo never pastes a token or a client id.
        crow = tk.Frame(win, bg=BG); crow.pack(fill="x", padx=14, pady=4)

        def connect_github():
            if not gh.signin_ready():
                refresh_status(gh.NOT_SET_UP)
                return
            def started(out, err):
                if err:
                    refresh_status(err); return
                webbrowser.open(out["verification_uri"])
                refresh_status("Type this code on GitHub: " + out["user_code"] +
                               " — waiting for you to approve…")
                def poll():
                    import time as _t
                    for _ in range(120):
                        _t.sleep(out["interval"])
                        try:
                            tok = gh.device_flow_poll("", out["device_code"])
                        except Exception as exc:
                            self.root.after(0, lambda e=exc: refresh_status(str(e)))
                            return
                        if tok:
                            res = gh.GitHubClient(tok).connect_and_remember()
                            self.root.after(0, lambda: (refresh_status(
                                "Connected as " + res["login"] + ". Remembered."), load_repos()))
                            return
                    self.root.after(0, lambda: refresh_status(
                        "Sign-in timed out. Tap Connect GitHub to try again."))
                threading.Thread(target=poll, daemon=True).start()
            run_bg(lambda: gh.device_flow_start(), started)

        self._button(crow, "🐙 Connect GitHub", connect_github).pack(side="left", padx=3)
        self._button(crow, "Forget GitHub", lambda: (
            gh.forget_connection(), refresh_status("Forgot GitHub on this PC."))).pack(side="left", padx=3)

        # repos + files
        mid = tk.Frame(win, bg=BG); mid.pack(fill="both", expand=True, padx=14, pady=6)
        repo_list = tk.Listbox(mid, bg=PANEL, fg=TEXT, font=("Consolas", 10), width=34)
        repo_list.pack(side="left", fill="y")
        file_list = tk.Listbox(mid, bg=PANEL, fg=TEXT, font=("Consolas", 10), width=34)
        file_list.pack(side="left", fill="y", padx=6)
        editor = tk.Text(mid, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                         font=("Consolas", 10), wrap="none")
        editor.pack(side="left", fill="both", expand=True)
        repos, files = [], []

        def load_repos():
            def done(out, err):
                nonlocal repos
                if err:
                    refresh_status(err); return
                repos = out
                repo_list.delete(0, "end")
                for r in repos:
                    repo_list.insert("end", r["full_name"] + (" 🔒" if r["private"] else ""))
                refresh_status("%d repos. Tap one to browse its files." % len(repos))
            run_bg(lambda: client().list_repos(), done)

        def browse(path=""):
            def done(out, err):
                nonlocal files
                if err:
                    refresh_status(err); return
                files = out
                file_list.delete(0, "end")
                if path:
                    file_list.insert("end", "⬆ ..")
                for f in files:
                    file_list.insert("end", ("📁 " if f["type"] == "dir" else "📄 ") + f["path"])
                refresh_status(state["repo"] + " @ " + state["branch"] +
                               ("/" + path if path else ""))
            run_bg(lambda: client().list_files(state["repo"], path, state["branch"]), done)

        def on_repo(_e=None):
            sel = repo_list.curselection()
            if not sel:
                return
            r = repos[sel[0]]
            state.update(repo=r["full_name"], branch=r["default_branch"], path="", sha="")
            browse("")

        def on_file(_e=None):
            sel = file_list.curselection()
            if not sel or not state["repo"]:
                return
            label = file_list.get(sel[0])
            if label.startswith("⬆"):
                parent = "/".join(state["path"].split("/")[:-1])
                state["path"] = parent
                browse(parent); return
            f = files[sel[0] - (1 if state["path"] else 0)]
            if f["type"] == "dir":
                state["path"] = f["path"]; browse(f["path"]); return
            def done(out, err):
                if err:
                    refresh_status(err); return
                state.update(path=out["path"], sha=out["sha"])
                editor.delete("1.0", "end"); editor.insert("1.0", out["text"])
                refresh_status("Editing " + out["path"] + " on " + state["branch"] +
                               ". Make a branch first if this is main.")
            run_bg(lambda: client().read_file(state["repo"], f["path"], state["branch"]), done)

        repo_list.bind("<<ListboxSelect>>", on_repo)
        file_list.bind("<<ListboxSelect>>", on_file)

        # actions row
        arow = tk.Frame(win, bg=BG); arow.pack(fill="x", padx=14, pady=(2, 12))

        def need_repo():
            if not state["repo"]:
                refresh_status("Pick a repo first, Solo.")
                return False
            return True

        def make_branch():
            if not need_repo():
                return
            name = simpledialog.askstring("New branch", "Branch name:",
                                          initialvalue="jarvis-fix", parent=win)
            if not name:
                return
            def done(out, err):
                if err:
                    refresh_status(err); return
                state["branch"] = out["branch"]
                refresh_status("Branch " + out["branch"] + " made from " + out["from"] +
                               ". Now edit + commit.")
                browse(state["path"])
            run_bg(lambda: client().create_branch(state["repo"], name, state["branch"]), done)

        def commit():
            if not need_repo() or not state["path"]:
                refresh_status("Open a file first, Solo.")
                return
            if state["branch"] in ("main", "master") and not messagebox.askyesno(
                    "Commit to " + state["branch"] + "?",
                    "This commits straight to " + state["branch"] +
                    ". Safer: make a branch first. Commit anyway?", parent=win):
                return
            msg = simpledialog.askstring("Commit", "Commit message:",
                                         initialvalue="Jarvis update " + state["path"],
                                         parent=win)
            if msg is None:
                return
            text = editor.get("1.0", "end-1c")
            def done(out, err):
                refresh_status(err or ("Committed " + out["path"] + " to " +
                                       out["branch"] + ". Now open a PR."))
            run_bg(lambda: client().commit_file(state["repo"], state["branch"],
                                                state["path"], text, msg,
                                                sha=state["sha"]), done)

        def open_pr():
            if not need_repo():
                return
            title = simpledialog.askstring("Pull request", "PR title:",
                                           initialvalue="Jarvis: " + state["branch"],
                                           parent=win)
            if not title:
                return
            def done(out, err):
                refresh_status(err or ("PR #%s opened: %s" % (out["number"], out["url"])))
            run_bg(lambda: client().open_pull_request(state["repo"], state["branch"],
                                                      title=title), done)

        def actions():
            if not need_repo():
                return
            def done(out, err):
                if err:
                    refresh_status(err); return
                lines = ["%s [%s] %s %s" % (r["name"], r["branch"], r["status"],
                                            r["conclusion"]) for r in out]
                refresh_status("Actions for " + state["repo"] + ":\n" +
                               ("\n".join(lines) or "no runs yet"))
            run_bg(lambda: client().actions_status(state["repo"]), done)

        def merge_pr():
            if not need_repo():
                return
            def listed(out, err):
                if err:
                    refresh_status(err); return
                if not out:
                    refresh_status("No open PRs in " + state["repo"] + "."); return
                pick = simpledialog.askstring(
                    "Merge PR (risky)",
                    "Open PRs:\n" + "\n".join("#%d %s (%s)" % (p["number"], p["title"], p["branch"]) for p in out) +
                    "\n\nType the PR number to merge:", parent=win)
                if not pick:
                    return
                # Ask Solo first, always -- merge is risky.
                if not messagebox.askyesno(
                        "Merge PR #" + pick + "?",
                        "Merge PR #" + pick + " into main in " + state["repo"] +
                        "? This changes your real repo.", parent=win):
                    refresh_status("Merge cancelled. Nothing changed.")
                    return
                def done(res, err2):
                    refresh_status(err2 or ("Merged: " + str(res["merged"]) + " " + res["message"]))
                run_bg(lambda: client().merge_pull_request(
                    state["repo"], int(pick), confirm=True), done)
            run_bg(lambda: client().list_pull_requests(state["repo"]), listed)

        def delete_file():
            if not need_repo() or not state["path"]:
                refresh_status("Open a file first, Solo.")
                return
            # Ask Solo first, always -- delete is risky.
            if not messagebox.askyesno(
                    "Delete file?",
                    "Delete " + state["path"] + " from " + state["repo"] +
                    " (" + state["branch"] + ")?", parent=win):
                refresh_status("Delete cancelled. Nothing changed.")
                return
            def done(out, err):
                refresh_status(err or ("Deleted " + out["deleted"] + "."))
                if not err:
                    browse("")
            run_bg(lambda: client().delete_file(state["repo"], state["branch"],
                                                state["path"], state["sha"],
                                                confirm=True), done)

        for label, fn in (("My repos", load_repos), ("🌿 New branch", make_branch),
                          ("💾 Commit file", commit), ("🔀 Open PR", open_pr),
                          ("⚙ Actions status", actions),
                          ("⚠ Merge PR (asks first)", merge_pr),
                          ("⚠ Delete file (asks first)", delete_file)):
            self._button(arow, label, fn).pack(side="left", padx=3)
        refresh_status()
        if gh.connection_status()["connected"]:
            load_repos()

    def open_settings(self):
        """Settings window inside Jarvis: your name, city, voice, always listen and a Call phone button."""
        tk = self.tk
        win = tk.Toplevel(self.root)
        win.title("Jarvis Settings")
        win.configure(bg=BG)
        win.geometry("420x470")
        tk.Label(win, text="Jarvis Settings", bg=BG, fg=TEXT, font=("Segoe UI", 16, "bold")).pack(pady=(14, 8))
        form = tk.Frame(win, bg=BG)
        form.pack(fill="x", padx=18, pady=(0, 6))
        old_name, old_city = "", ""
        try:
            import assistant
            for line in assistant.recall("").splitlines():
                low = line.lower()
                if "the user's name is " in low:
                    old_name = line.split(" is ", 1)[1].strip()
                elif "the user lives in " in low:
                    old_city = line.split(" lives in ", 1)[1].strip()
        except Exception:
            pass
        tk.Label(form, text="Your name", bg=BG, fg=MUTE, font=("Segoe UI", 10)).pack(anchor="w")
        name_entry = tk.Entry(form, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Segoe UI", 11))
        name_entry.insert(0, old_name)
        name_entry.pack(fill="x", ipady=6, pady=(2, 10))
        tk.Label(form, text="Your city", bg=BG, fg=MUTE, font=("Segoe UI", 10)).pack(anchor="w")
        city_entry = tk.Entry(form, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Segoe UI", 11))
        city_entry.insert(0, old_city)
        city_entry.pack(fill="x", ipady=6, pady=(2, 10))
        voice_var = tk.BooleanVar(value=self.voice_on)
        tk.Checkbutton(form, text="Speak replies out loud", variable=voice_var, bg=BG, fg=TEXT, selectcolor=PANEL,
                       activebackground=BG, activeforeground=TEXT, anchor="w").pack(fill="x", anchor="w")
        hf_var = tk.BooleanVar(value=bool(self.hf_var.get()))
        tk.Checkbutton(form, text="Always listen (say 'Jarvis' then your request)", variable=hf_var, bg=BG, fg=TEXT,
                       selectcolor=PANEL, activebackground=BG, activeforeground=TEXT, anchor="w").pack(fill="x", anchor="w")
        online = False
        try:
            import phone
            online = phone.online()
        except Exception:
            pass
        pc_num, mob_num = "", ""
        try:
            import jarvis_numbers
            pc_num = jarvis_numbers.pc_number()
        except Exception:
            pass
        try:
            import phone
            mob_num = phone.number()
        except Exception:
            pass
        num_text = "Jarvis PC number: " + (pc_num or "not ready") + "\nJarvis Mobile number: " + (mob_num or "connect your phone to see it")
        tk.Label(form, text=num_text, bg=BG, fg=TEXT, font=("Segoe UI", 10), justify="left").pack(anchor="w", pady=(10, 2))
        tk.Label(form, text="These in-app numbers are given to you by themselves. Real phone lines need a paid phone service.",
                 bg=BG, fg=MUTE, font=("Segoe UI", 9), wraplength=380, justify="left").pack(anchor="w", pady=(0, 4))
        tk.Label(form, text="Phone: " + ("connected" if online else "not connected") + "  |  Safety: On",
                 bg=BG, fg=MUTE, font=("Segoe UI", 9), wraplength=380, justify="left").pack(anchor="w", pady=(6, 4))

        def save():
            nm = name_entry.get().strip()
            ct = city_entry.get().strip()
            try:
                import assistant
                if nm:
                    assistant.remember("The user's name is " + nm)
                if ct:
                    assistant.remember("The user lives in " + ct)
            except Exception:
                pass
            if bool(voice_var.get()) != self.voice_on:
                self.toggle_voice()
            if bool(hf_var.get()) != bool(self.hf_var.get()):
                self.hf_var.set(bool(hf_var.get()))
                self.toggle_hands_free()
            win.destroy()
            self.status_var.set("Settings saved")
            self._append("Jarvis", "Settings saved.")

        row = tk.Frame(win, bg=BG)
        row.pack(fill="x", padx=18, pady=12)
        self._button(row, "Save", save, bg=PURPLE, fg=self._t("text")).pack(side="left")
        self._button(row, "Call my phone", lambda: self.call_phone_dialog(win)).pack(side="left", padx=8)
        self._button(row, "Close", win.destroy).pack(side="right")

    def call_phone_dialog(self, parent=None):
        from tkinter import simpledialog
        msg = simpledialog.askstring("Call my phone", "What should Jarvis say on your phone?",
                                     initialvalue="Jarvis is calling you.", parent=parent or self.root)
        if msg is None:
            return
        self.call_phone(msg)

    def call_phone(self, message):
        """Call the phone (in memory only, nothing saved to disk) and speak the message there."""
        message = str(message or "").strip() or "Jarvis is calling you."
        self.status_var.set("Calling your phone...")
        self._append("Jarvis", "Calling your phone: " + message)

        def work():
            result = {}
            try:
                import phone
                result = phone.phone_call(message)
            except Exception as exc:
                result = {"error": str(exc)}
            ok = isinstance(result, dict) and not result.get("error")
            err = result.get("error") if isinstance(result, dict) else ""
            text = "Call sent. Your phone is ringing." if ok else ("Call failed: " + str(err or "the phone did not answer."))
            self.root.after(0, self._call_done, text)

        threading.Thread(target=work, daemon=True).start()

    def _call_done(self, text):
        self.status_var.set("Ready")
        self._append("Jarvis", text)

    def open_switcher(self):
        """The Switch panel: brain, persona and look, in one window.

        The HUD is the fallback window now (the full app window is
        primary), but Solo's switching must exist here too — the same
        switcher.py state and setters the web panel uses, so both
        surfaces agree. Lists load on a thread; every Apply reports
        its result in the status line, never silently.
        """
        tk = self.tk
        win = tk.Toplevel(self.root)
        win.title("Switch — brain, persona, look")
        win.configure(bg=BG)
        status = tk.StringVar(value="Loading the switcher…")
        tk.Label(win, textvariable=status, bg=BG, fg=MUTE,
                 font=("Consolas", 10), wraplength=520, justify="left").pack(
                     fill="x", padx=10, pady=(10, 4))
        body = tk.Frame(win, bg=BG)
        body.pack(fill="both", expand=True, padx=10, pady=6)
        boxes = {}
        for col, (key, title) in enumerate((
                ("persona", "PERSONA"), ("brain", "BRAIN"),
                ("style", "LOOK · COLOURS"), ("design", "LOOK · DESIGN"),
                ("hologram", "LOOK · FACE"))):
            frame = tk.Frame(body, bg=BG)
            frame.grid(row=0, column=col, sticky="nsew", padx=3)
            tk.Label(frame, text=title, bg=BG, fg=self._t("accent2"),
                     font=("Consolas", 9, "bold")).pack(anchor="w")
            lb = tk.Listbox(frame, height=12, width=18, bg=PANEL, fg=TEXT,
                            selectbackground=self._t("active"),
                            font=("Consolas", 9), exportselection=False)
            lb.pack(fill="both", expand=True)
            boxes[key] = lb
        row = tk.Frame(win, bg=BG)
        row.pack(fill="x", padx=10, pady=(2, 4))
        note = tk.StringVar(value="")
        tk.Label(win, textvariable=note, bg=BG, fg=MUTE,
                 font=("Consolas", 9), wraplength=520, justify="left").pack(
                     fill="x", padx=10, pady=(0, 8))
        state_holder = {}

        def pick(lb, ids):
            sel = lb.curselection()
            return ids[sel[0]] if sel and sel[0] < len(ids) else ""

        def apply_result(text):
            status.set(text)
            self.status_var.set(text)
            load()

        def do_persona():
            pid = pick(boxes["persona"], state_holder.get("persona_ids", []))
            if pid:
                import switcher
                apply_result(switcher.set_persona(pid))

        def do_brain():
            cid = pick(boxes["brain"], state_holder.get("brain_ids", []))
            if cid:
                import switcher
                apply_result(switcher.set_brain(
                    state_holder.get("persona_id", ""), cid, ""))

        def do_look():
            import switcher
            msgs = []
            for kind, key in (("style", "style"), ("design", "design"),
                              ("hologram", "hologram")):
                name = pick(boxes[key], state_holder.get(key + "_ids", []))
                if name:
                    msgs.append(switcher.set_look(kind, name))
            if msgs:
                apply_result(" · ".join(msgs))

        def do_voice_test():
            status.set("Jarvis is saying a test line…")

            def work():
                try:
                    import voice
                    result = voice.self_test()
                except Exception as exc:
                    result = "Voice test failed: %s" % exc
                win.after(0, status.set, result)

            threading.Thread(target=work, daemon=True).start()

        self._button(row, "Switch persona", do_persona).pack(side="left", padx=2)
        self._button(row, "Switch brain", do_brain).pack(side="left", padx=2)
        self._button(row, "Switch look", do_look).pack(side="left", padx=2)
        self._button(row, "Hear Jarvis", do_voice_test).pack(side="left", padx=2)
        self._button(row, "Close", win.destroy).pack(side="right", padx=2)

        def load():
            def work():
                try:
                    import switcher
                    state = switcher.panel_state()
                except Exception as exc:
                    win.after(0, status.set,
                              "The switcher could not load: %s" % exc)
                    return

                def fill():
                    state_holder["persona_id"] = state.get("persona_id", "")
                    per = state.get("persona") or {}
                    ids = [p["id"] for p in per.get("list", [])]
                    state_holder["persona_ids"] = ids
                    boxes["persona"].delete(0, "end")
                    for p in per.get("list", []):
                        boxes["persona"].insert(
                            "end", p["name"] + (" ●" if p["id"] == per.get("active") else ""))
                    brain = state.get("brain") or {}
                    bids = [c["id"] for c in brain.get("choices", [])]
                    state_holder["brain_ids"] = bids
                    boxes["brain"].delete(0, "end")
                    for c in brain.get("choices", []):
                        boxes["brain"].insert(
                            "end", c["name"][:24] + ("" if c["available"] else " (off)"))
                    look = state.get("look") or {}
                    cur = look.get("current") or {}
                    for key, field in (("style", "styles"),
                                       ("design", "designs"),
                                       ("hologram", "holograms")):
                        items = look.get(field, [])
                        state_holder[key + "_ids"] = [i["id"] for i in items]
                        boxes[key].delete(0, "end")
                        for i in items:
                            boxes[key].insert(
                                "end", i["label"][:24] + (" ●" if i["id"] == cur.get(key) else ""))
                    shelf = state.get("shelf") or {}
                    picks = shelf.get("picks") or {}
                    status.set("Talking to %s. Brain: %s. Shelf picks: %s."
                               % (state.get("persona_id", "?"),
                                  (brain.get("choice") or {}).get("choice", "?"),
                                  ", ".join("%s→%s" % kv for kv in
                                            sorted(picks.items())) or "none"))
                    note.set("Shelf brains and downloads live in the full "
                             "app's Brains panel. Every persona keeps its "
                             "own brain choice, voice and memory.")

                win.after(0, fill)

            threading.Thread(target=work, daemon=True).start()

        load()

    def open_app(self):
        url = self.link_url
        if not url:
            try:
                import config
                url = "http://127.0.0.1:%d/" % config.WEB_PORT
            except Exception:
                url = "http://127.0.0.1:8765/"
        try:
            import app_window
            launched = app_window.spawn_full_app(url)
        except Exception:
            launched = None
        if not launched:
            self.status_var.set("Could not start the Jarvis app window")
            return
        self.status_var.set("Opened the full Jarvis app in the Jarvis window")

        def watch():
            # A child that dies at once used to fail in total silence:
            # the button said "opened" and no window ever came. Watch
            # for the quick-death case and say so, out loud in the HUD.
            import time
            time.sleep(2.0)
            try:
                code = launched.poll()
            except Exception:
                code = None
            if code is not None:
                self.root.after(
                    0, self.status_var.set,
                    "The Jarvis app window closed right away (exit %s) — "
                    "it could not start on this PC" % code)

        threading.Thread(target=watch, daemon=True).start()

    def copy_link(self):
        if not self.link_url:
            self.status_var.set("The phone link is still starting.")
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(self.link_url)
            self.status_var.set("Phone link copied. Paste it in the Jarvis Mobile app Settings > PC link.")
        except Exception:
            pass

    def _refresh_brain_state(self):
        """Show honestly whether the Lilbear second brain is live, and how.

        Runs in a thread: the check probes Jarvis's own Ollama server, the
        same connection both brains use (see lilbear_brain.connection_status).
        """
        text = "●  LILBEAR BRAIN  READY"
        try:
            import lilbear_brain
            status = lilbear_brain.connection_status()
            if status["engine"] == "ollama":
                text = "●  LILBEAR BRAIN  LIVE · OLLAMA"
            elif status["engine"] == "local model":
                text = "●  LILBEAR BRAIN  LIVE · LOCAL MODEL"
            else:
                text = "●  LILBEAR BRAIN  ONLINE-READY · OFFLINE SKILLS ON"
        except Exception:
            pass
        try:
            self.brain_state_var.set(text)
        except Exception:
            pass

    # ------------------------------------------------------------ animation
    def _animate(self):
        """Smooth glowing orb, like the other Jarvis builds.

        A soft glass orb with a bright core, segmented rings turning
        around it, a tick dial, and a circular waveform that dances
        while Jarvis listens/speaks/thinks. One big state word under it
        (READY / LISTENING / SPEAKING / THINKING) stays easy to read.
        """
        speeds = {"thinking": 0.16, "speaking": 0.11, "listening": 0.09}
        # The design's animation intensity scales every speed (JARVIS-2.0's
        # animation-intensity slider idea): calm designs breathe, energetic
        # ones spin.
        self.phase += speeds.get(self.state, 0.045) * DESIGN.get("motion_speed", 1.0)
        self._tick += 1
        if self._tick % 20 == 1:  # about once a second
            import datetime
            now = datetime.datetime.now()
            self.clock_var.set(now.strftime("%H:%M:%S"))
            self.date_var.set(now.strftime("%A  %d %B %Y"))
            self.session_state_var.set({"calm": "READY", "listening": "LISTENING",
                                        "speaking": "SPEAKING", "thinking": "THINKING"}.get(self.state, "READY"))
            stats = system_stats()
            self.cpu_var.set(gauge_text("CPU", stats["cpu"]))
            self.ram_var.set(gauge_text("RAM", stats["ram"]))
            self.disk_var.set(gauge_text("DISK", stats["disk"]))
            if stats.get("gpu"):
                self.gpu_var.set("GPU  " + stats["gpu"][:26] + (
                    "  %.0f%% VRAM" % stats["gpu_pct"]
                    if stats.get("gpu_pct") is not None else ""))
            else:
                self.gpu_var.set("GPU  —")
            try:
                import tablet_link as _tl
                _phones = _tl.connected_devices()
            except Exception:
                _phones = []
            self.phone_state_var.set("●  PHONE LINK  " + (
                "CONNECTED: " + ", ".join(_phones) if _phones else
                ("LOOKING — NO PHONE FOUND" if self.link_url else "STARTING")))
        c = self.canvas
        W = max(c.winfo_width(), 380)
        H = max(c.winfo_height(), 320)
        frame = render_orb_frame(W, H, self.phase, self.state, theme=self.theme_name)
        c.delete("all")
        if frame is not None:
            try:
                from PIL import ImageTk
                self._orb_photo = ImageTk.PhotoImage(frame)
                c.create_image(0, 0, anchor="nw", image=self._orb_photo)
                self.root.after(50, self._animate)
                return
            except Exception:
                pass
        # Fallback if Pillow is missing: simple smooth circles + word.
        import math
        cx, cy = W / 2, (H - 64) / 2
        R = min(W, H - 64) * 0.285
        for f, col in ((1.6, self._t("deep")), (1.3, self._t("deep")), (1.0, self._t("mid")),
                       (0.7, self._t("accent2")), (0.38, self._t("bright")), (0.2, "#ffffff")):
            r = R * f
            c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=col, outline="")
        for radius_f, spans, _w in orb_ring_segments(self.phase):
            rr = R * radius_f
            for start, end in spans:
                c.create_arc(cx - rr, cy - rr, cx + rr, cy + rr,
                             start=-start, extent=-(end - start),
                             style="arc", outline=self._t("accent2"), width=4)
        word = {"calm": "READY", "listening": "LISTENING",
                "speaking": "SPEAKING", "thinking": "THINKING"}.get(self.state, "READY")
        c.create_text(cx, H - 28, text=word, fill=self._t("text"), font=("Segoe UI", 28, "bold"))
        self.root.after(50, self._animate)


def run():
    import sys
    from pathlib import Path
    enable_crisp_dpi()  # before any window: crisp on scaled Windows displays
    import tkinter as tk
    root = tk.Tk()
    try:  # match Tk font scaling to the real display DPI
        dpi = root.winfo_fpixels("1i")
        if dpi > 0:
            root.tk.call("tk", "scaling", dpi / 72.0)
    except Exception:
        pass
    try:
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        icon = base / "web" / "icon.png"
        if icon.exists():
            img = tk.PhotoImage(file=str(icon))
            root.iconphoto(True, img)
            root._jarvis_icon = img
    except Exception:
        pass
    JarvisWindow(root)
    root.mainloop()
