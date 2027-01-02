"""UI styles: one registry of looks for the whole Jarvis interface.

Solo asked (2026-12-30) for what the newer open-source Jarvis projects
have: many named UI styles, styles that switch by voice, and — the piece
her persona system (PR #42) left as a text note — skins that follow the
active persona. Research: ~/workspace/jarvis-ui-research-2026-12-30.md.
Design notes: docs/UI-STYLES.md.

Before this module, Jarvis had three separate, disagreeing theme sets:
`gui.py` kept 3 themes (Bear / Classic / Violet) in a text file under
~/Jarvis, `web/hologram.html` kept its own copy of the same 3 in browser
localStorage, and the mobile web core had a third set ("neon"). This
module is the single registry they all draw from:

- 11 styles, each an original palette for Solo's Jarvis: the full GUI
  palette (same keys gui.py's THEMES use), per-state orb colours, the
  web page's CSS variables, and a glow strength. Bear Red/Black,
  Classic Cyan and Violet keep the exact values Solo already had;
  Crimson, Gold, Emerald and Mono were written for her next, and
  Magenta Pulse, Cobalt Deep, Solar Flare and Glacier joined them on
  2027-01-01 — more colourways in the same holographic family, asked
  for when the app was found opening in its old pre-registry look.
- One state file, ~/.jarvis/ui_style.json (env override:
  JARVIS_UI_STYLE_STATE) — the same home the personas, Deep Thought
  and learning-memory modules already use.
- Three ways a style gets chosen, in the state's `mode`:
    * "persona" (default): the style follows the active persona —
      Jarvis wears Classic Cyan, Ultron wears Crimson, Friday wears
      Gold, Jocasta wears Violet, Lilbear wears Bear Red/Black.
      Switching persona re-skins the interface (the JAARVIS /
      jarvis-panel idea, our own code). Per-persona overrides are
      remembered (ui_style_for_persona).
    * "manual": Solo picked a style herself ("use crimson style");
      it stays pinned across persona switches until she says
      "follow my persona".
    * "auto": day/night — a day style from 07:00 to 19:00, a night
      style otherwise (ASDprogrammer521's automatic day/night idea).
- A fresh install still opens in Bear Red/Black, Solo's chosen look;
  persona-linking only moves the style when a persona actually changes
  (or when she asks it to follow).
- A second, independent axis: DESIGN profiles (DESIGNS below). A colour
  says what colours; a design says how the interface is shaped —
  corners, edge treatment, typography, button shape, orb ring style,
  background treatment, animation intensity. Six designs combine
  freely with the eleven colours (jarvis-panel mixes colour x font x
  button shape; ashwinsingh2007 layers design styles over colour
  themes; aceFelix adds a per-speaker particle layer; JARVIS-2.0 adds
  animation-intensity sliders). Personas wear designs too
  (PERSONA_DESIGNS): Ultron is angular, Friday is soft, Jocasta is
  galaxy. A design Solo picks herself pins the same way a colour does,
  until "follow my persona".
- A third axis: HOLOGRAM designs (HOLOGRAMS below) — what the orb
  itself is built from: core type (solid / nucleus / galaxy swirl /
  particle sphere / wireframe globe), ring system (the design's own /
  gyroscopic / glyph / single / none), particle treatment, waveform
  form, spin and idle pulse. Seven holograms combine with every
  colour x design (11 x 6 x 7 = 462 looks). Research:
  ~/workspace/jarvis-hologram-research-2026-12-30.md — the three.js
  holo-cores (jarvis-panel), Zenith's 2D-canvas Fibonacci particle
  sphere, Minhen96's shape-morphing particle clouds, Dix01's Neural
  Galaxy, JayDev-27's scrambling glyph rings, Sk8ter2404's wireframe
  globe, all re-engineered as original 2D parameters. Personas have
  signature holograms (PERSONA_HOLOGRAMS): Ultron gets gyroscopic
  rings, Friday the particle sphere, Jocasta the galaxy core. A
  hologram Solo picks pins the same way, until "follow my persona".

Integration, all guarded so nothing here can break the app:
- gui.py merges this registry into its theme cycle at startup and
  reads/writes the shared state (its Theme button cycles every style
  in STYLE_ORDER).
- web/hologram.html loads web/ui_styles.js — a data file this module
  regenerates on every change (write_web_styles) — and merges the same
  registry into its own theme list, so GUI, hologram page and tools
  always agree on one look.
- web/index.html — the app itself, the page the PC window and phones
  actually open — loads web/ui_styles.js too and applies the registry
  look on open (applyUiLook/loadUiStyles there): the flagship fresh
  look is Bear Red/Black x Classic Hologram design x Classic Orb, a
  saved choice wins over the default, and the in-app switcher's Look
  fields (colours / design / face) re-apply it live. Before
  2027-01-01 index.html never loaded the registry at all and opened
  in web/core.js's separate "neon" phone theme — the old app look
  Solo reported. The sixth design, Neo Holo Head, is index.html's own
  holographic head refreshed as a selectable design; the original
  head stays exactly as it was under the other designs.
- personas.py (its own branch) never imports this module; the link is
  the other way: this module reads the persona state file
  (~/.jarvis/persona_state.json) and offers on_persona_changed() for
  any switcher to call. When the personas branch is absent, the style
  tools and voice commands still work on their own.

Original implementation throughout: the style names and palettes here
were written for Solo's Jarvis. Researched projects supplied feature
ideas only (a registry, persona-linked skins, day/night switching) —
never code, CSS or artwork.
"""
import json
import os
import re
import threading
from datetime import datetime
from pathlib import Path

_LOCK = threading.RLock()

DEFAULT_STYLE = "bear"          # Solo's chosen look; a fresh install opens in it.
DAY_START_HOUR = 7              # auto mode: day style 07:00-19:00,
DAY_END_HOUR = 19               # night style otherwise.

# Orb states, named the gui.py way; the web export renames calm->ready.
_ORB_MODES = ("calm", "listening", "speaking", "thinking")

# --------------------------------------------------------------------- styles
# Each style: label, blurb, glow (0..1 glow strength), palette (gui.py
# THEMES keys), orb (per-state core/mid/deep/glow colours), css (the
# hologram page's CSS variables). Bear/Classic/Violet reuse the exact
# values Solo's Jarvis already shipped with; the rest are new.

STYLES = {
    "bear": {
        "label": "🐻 Bear Red/Black",
        "blurb": "Solo's own colours: red and black, like her bears. The default.",
        "glow": 0.8,
        "palette": {
            "bg": "#0a0103", "panel": "#1c0509", "line": "#c81e2b",
            "text": "#fff1f2", "mute": "#f0a6b0", "accent": "#ff2a3c",
            "accent2": "#ff6a5e", "ok": "#ff9a8a", "bright": "#ffd7db",
            "deep": "#4a060d", "mid": "#8f0f1d", "terminal": "#120204",
            "active": "#5c0a14", "send": "#c81e2b", "talk": "#5c0a14",
        },
        "orb": {
            "calm":      {"core": "#ffebec", "mid": "#ff2a3c", "deep": "#4a060d", "glow": "255,60,72", "level": 0.30},
            "listening": {"core": "#fff4e6", "mid": "#ff7a40", "deep": "#501804", "glow": "255,150,80", "level": 0.85},
            "speaking":  {"core": "#fff0f0", "mid": "#ff4650", "deep": "#600812", "glow": "255,110,110", "level": 1.00},
            "thinking":  {"core": "#fce8ff", "mid": "#c83c78", "deep": "#380828", "glow": "230,90,150", "level": 0.60},
        },
        "css": {
            "--bg": "#0a0103", "--panel": "rgba(28,5,9,.86)", "--line": "#c81e2b",
            "--text": "#fff1f2", "--mute": "#f0a6b0", "--accent": "#ff2a3c",
            "--accent2": "#ff6a5e", "--ok": "#ff9a8a", "--bright": "#ffd7db",
            "--deep": "#2a0207", "--mid": "#4a060d", "--terminal": "rgba(18,2,4,.92)",
            "--btn": "rgba(74,6,13,.88)", "--btn-hover": "rgba(160,18,32,.65)",
            "--glow": "rgba(255,42,60,.35)", "--grid": "rgba(255,42,60,.07)",
            "--stage": "rgba(10,1,3,.55)",
        },
    },
    "classic": {
        "label": "Classic Cyan",
        "blurb": "The classic hologram blue — Jarvis's own colour.",
        "glow": 0.8,
        "palette": {
            "bg": "#010a14", "panel": "#03182b", "line": "#1288c4",
            "text": "#eafaff", "mute": "#9fd8f2", "accent": "#19bfff",
            "accent2": "#27c4ff", "ok": "#34e6be", "bright": "#bff1ff",
            "deep": "#04263d", "mid": "#0a6aa8", "terminal": "#020f1c",
            "active": "#0a4a73", "send": "#0a6aa8", "talk": "#0a4a73",
        },
        "orb": {
            "calm":      {"core": "#ebfcff", "mid": "#40c4ff", "deep": "#043460", "glow": "56,200,255", "level": 0.30},
            "listening": {"core": "#f0fff8", "mid": "#34e6be", "deep": "#034642", "glow": "64,240,200", "level": 0.85},
            "speaking":  {"core": "#f5fdff", "mid": "#50cdff", "deep": "#063a78", "glow": "110,220,255", "level": 1.00},
            "thinking":  {"core": "#f8f4ff", "mid": "#9682ff", "deep": "#261c60", "glow": "170,150,255", "level": 0.60},
        },
        "css": {
            "--bg": "#010810", "--panel": "rgba(3,24,43,.82)", "--line": "#1288c4",
            "--text": "#dff6ff", "--mute": "#9fd8f2", "--accent": "#19bfff",
            "--accent2": "#27c4ff", "--ok": "#34e6be", "--bright": "#bff1ff",
            "--deep": "#02182b", "--mid": "#06324d", "--terminal": "rgba(2,15,28,.9)",
            "--btn": "rgba(4,42,70,.85)", "--btn-hover": "rgba(0,110,170,.65)",
            "--glow": "rgba(39,196,255,.35)", "--grid": "rgba(39,196,255,.07)",
            "--stage": "rgba(1,10,20,.55)",
        },
    },
    "crimson": {
        "label": "Crimson",
        "blurb": "Ultron's colour: deep blood-red on near-black, steel-grey when he thinks.",
        "glow": 1.0,
        "palette": {
            "bg": "#0b0102", "panel": "#20040a", "line": "#8f0c1e",
            "text": "#ffeef0", "mute": "#d98a94", "accent": "#cf0f2e",
            "accent2": "#ff4d5e", "ok": "#ff8fa0", "bright": "#ffc9cf",
            "deep": "#3d0208", "mid": "#7a0a18", "terminal": "#140103",
            "active": "#4d0610", "send": "#a30d20", "talk": "#4d0610",
        },
        "orb": {
            "calm":      {"core": "#ffeef0", "mid": "#cf0f2e", "deep": "#3d0208", "glow": "255,60,80", "level": 0.30},
            "listening": {"core": "#fff4eb", "mid": "#ff5a3c", "deep": "#500a04", "glow": "255,130,90", "level": 0.85},
            "speaking":  {"core": "#fff0f0", "mid": "#e61932", "deep": "#5a040c", "glow": "255,90,100", "level": 1.00},
            "thinking":  {"core": "#f0f0f5", "mid": "#9696a5", "deep": "#1e1e26", "glow": "190,190,205", "level": 0.60},
        },
        "css": {
            "--bg": "#0b0102", "--panel": "rgba(32,4,10,.88)", "--line": "#8f0c1e",
            "--text": "#ffeef0", "--mute": "#d98a94", "--accent": "#cf0f2e",
            "--accent2": "#ff4d5e", "--ok": "#ff8fa0", "--bright": "#ffc9cf",
            "--deep": "#26030a", "--mid": "#3d0208", "--terminal": "rgba(20,1,3,.92)",
            "--btn": "rgba(61,2,8,.88)", "--btn-hover": "rgba(143,12,30,.65)",
            "--glow": "rgba(207,15,46,.4)", "--grid": "rgba(207,15,46,.07)",
            "--stage": "rgba(11,1,2,.55)",
        },
    },
    "gold": {
        "label": "Gold",
        "blurb": "Friday's colour: warm amber and gold, friendly as a sunrise.",
        "glow": 0.8,
        "palette": {
            "bg": "#0d0701", "panel": "#241703", "line": "#b97f10",
            "text": "#fff6e0", "mute": "#e0c084", "accent": "#ffb020",
            "accent2": "#ffd166", "ok": "#ffe29a", "bright": "#ffedb8",
            "deep": "#33200a", "mid": "#8a5a10", "terminal": "#170e02",
            "active": "#4d3205", "send": "#b97f10", "talk": "#4d3205",
        },
        "orb": {
            "calm":      {"core": "#fff8e6", "mid": "#ffb020", "deep": "#33200a", "glow": "255,200,90", "level": 0.30},
            "listening": {"core": "#fffaf0", "mid": "#ffcd50", "deep": "#463005", "glow": "255,220,130", "level": 0.85},
            "speaking":  {"core": "#fff6e1", "mid": "#ffbe28", "deep": "#553205", "glow": "255,215,120", "level": 1.00},
            "thinking":  {"core": "#fff0e6", "mid": "#f0965a", "deep": "#46230f", "glow": "250,190,140", "level": 0.60},
        },
        "css": {
            "--bg": "#0d0701", "--panel": "rgba(36,23,3,.86)", "--line": "#b97f10",
            "--text": "#fff6e0", "--mute": "#e0c084", "--accent": "#ffb020",
            "--accent2": "#ffd166", "--ok": "#ffe29a", "--bright": "#ffedb8",
            "--deep": "#241703", "--mid": "#33200a", "--terminal": "rgba(23,14,2,.92)",
            "--btn": "rgba(51,32,10,.88)", "--btn-hover": "rgba(138,90,16,.6)",
            "--glow": "rgba(255,176,32,.35)", "--grid": "rgba(255,176,32,.07)",
            "--stage": "rgba(13,7,1,.55)",
        },
    },
    "emerald": {
        "label": "Emerald",
        "blurb": "Deep green hologram, calm and clean.",
        "glow": 0.75,
        "palette": {
            "bg": "#01100a", "panel": "#03231a", "line": "#0f9d6c",
            "text": "#eafff5", "mute": "#8fd8bc", "accent": "#17e68f",
            "accent2": "#3ef2ae", "ok": "#a7ffd9", "bright": "#d2ffe9",
            "deep": "#06382a", "mid": "#0a6e4a", "terminal": "#02120c",
            "active": "#07402c", "send": "#0f9d6c", "talk": "#07402c",
        },
        "orb": {
            "calm":      {"core": "#ebfff5", "mid": "#17e68f", "deep": "#06382a", "glow": "60,240,180", "level": 0.30},
            "listening": {"core": "#f0fffa", "mid": "#3cffbe", "deep": "#044632", "glow": "110,255,205", "level": 0.85},
            "speaking":  {"core": "#f5fffa", "mid": "#28f0a0", "deep": "#085037", "glow": "130,255,200", "level": 1.00},
            "thinking":  {"core": "#f0f8ff", "mid": "#6eaaff", "deep": "#19284f", "glow": "160,200,255", "level": 0.60},
        },
        "css": {
            "--bg": "#01100a", "--panel": "rgba(3,35,26,.86)", "--line": "#0f9d6c",
            "--text": "#eafff5", "--mute": "#8fd8bc", "--accent": "#17e68f",
            "--accent2": "#3ef2ae", "--ok": "#a7ffd9", "--bright": "#d2ffe9",
            "--deep": "#04231a", "--mid": "#06382a", "--terminal": "rgba(2,18,12,.92)",
            "--btn": "rgba(6,56,42,.88)", "--btn-hover": "rgba(15,157,108,.6)",
            "--glow": "rgba(23,230,143,.32)", "--grid": "rgba(23,230,143,.07)",
            "--stage": "rgba(1,16,10,.55)",
        },
    },
    "violet": {
        "label": "Violet",
        "blurb": "Jocasta's colour: violet and lavender, cool and bookish.",
        "glow": 0.85,
        "palette": {
            "bg": "#0d0318", "panel": "#1d0a33", "line": "#8b5cf6",
            "text": "#f5efff", "mute": "#c4aef0", "accent": "#a855f7",
            "accent2": "#c084fc", "ok": "#e9b8ff", "bright": "#e9d5ff",
            "deep": "#2e1065", "mid": "#6d28d9", "terminal": "#140826",
            "active": "#4c1d95", "send": "#7c3aed", "talk": "#4c1d95",
        },
        "orb": {
            "calm":      {"core": "#f8f0ff", "mid": "#a855f7", "deep": "#2e1065", "glow": "192,132,252", "level": 0.30},
            "listening": {"core": "#fff0fc", "mid": "#e879f9", "deep": "#4a044e", "glow": "240,171,252", "level": 0.85},
            "speaking":  {"core": "#f5f3ff", "mid": "#8b5cf6", "deep": "#3b0764", "glow": "196,181,253", "level": 1.00},
            "thinking":  {"core": "#eef2ff", "mid": "#6366f1", "deep": "#1e1b4b", "glow": "165,180,252", "level": 0.60},
        },
        "css": {
            "--bg": "#0d0318", "--panel": "rgba(29,10,51,.86)", "--line": "#8b5cf6",
            "--text": "#f5efff", "--mute": "#c4aef0", "--accent": "#a855f7",
            "--accent2": "#c084fc", "--ok": "#e9b8ff", "--bright": "#e9d5ff",
            "--deep": "#1a0533", "--mid": "#2e1065", "--terminal": "rgba(20,8,38,.92)",
            "--btn": "rgba(46,16,101,.88)", "--btn-hover": "rgba(124,58,237,.6)",
            "--glow": "rgba(168,85,247,.35)", "--grid": "rgba(168,85,247,.08)",
            "--stage": "rgba(13,3,24,.55)",
        },
    },
    "mono": {
        "label": "Mono",
        "blurb": "Minimal black and white. No colour, no fuss, all contrast.",
        "glow": 0.35,
        "palette": {
            "bg": "#070707", "panel": "#161616", "line": "#5a5a5a",
            "text": "#f5f5f5", "mute": "#a8a8a8", "accent": "#e8e8e8",
            "accent2": "#c9c9c9", "ok": "#ffffff", "bright": "#ffffff",
            "deep": "#1c1c1c", "mid": "#3a3a3a", "terminal": "#0d0d0d",
            "active": "#2e2e2e", "send": "#4a4a4a", "talk": "#2e2e2e",
        },
        "orb": {
            "calm":      {"core": "#fafafa", "mid": "#d2d2d2", "deep": "#1c1c1c", "glow": "235,235,235", "level": 0.25},
            "listening": {"core": "#ffffff", "mid": "#ebebeb", "deep": "#282828", "glow": "255,255,255", "level": 0.70},
            "speaking":  {"core": "#ffffff", "mid": "#f5f5f5", "deep": "#303030", "glow": "255,255,255", "level": 0.90},
            "thinking":  {"core": "#f5f5fa", "mid": "#b4b4be", "deep": "#202026", "glow": "215,215,225", "level": 0.50},
        },
        "css": {
            "--bg": "#070707", "--panel": "rgba(22,22,22,.88)", "--line": "#5a5a5a",
            "--text": "#f5f5f5", "--mute": "#a8a8a8", "--accent": "#e8e8e8",
            "--accent2": "#c9c9c9", "--ok": "#ffffff", "--bright": "#ffffff",
            "--deep": "#111111", "--mid": "#1c1c1c", "--terminal": "rgba(13,13,13,.94)",
            "--btn": "rgba(40,40,40,.9)", "--btn-hover": "rgba(90,90,90,.6)",
            "--glow": "rgba(230,230,230,.18)", "--grid": "rgba(230,230,230,.05)",
            "--stage": "rgba(7,7,7,.55)",
        },
    },
    # Four more colourways in the same holographic family (2027-01-01,
    # Solo's ask when the app was found opening in its old look): real
    # registry styles with full palettes and orb states, so they ride
    # every axis — GUI cycle, hologram page, the app's switcher, voice.
    "magenta": {
        "label": "Magenta Pulse",
        "blurb": "Hot magenta neon — the hologram in pink light.",
        "glow": 0.85,
        "palette": {
            "bg": "#12020e", "panel": "#26051c", "line": "#d626b8",
            "text": "#fff0fa", "mute": "#f0a6dd", "accent": "#ff3fd4",
            "accent2": "#ff7ae6", "ok": "#ffb8ec", "bright": "#ffd7f4",
            "deep": "#4a0538", "mid": "#8f0f6d", "terminal": "#12020d",
            "active": "#5c0a47", "send": "#c2189e", "talk": "#5c0a47",
        },
        "orb": {
            "calm":      {"core": "#fff0fa", "mid": "#ff4fd8", "deep": "#4a0538", "glow": "255,90,210", "level": 0.30},
            "listening": {"core": "#fff6ec", "mid": "#ff8a7a", "deep": "#50182a", "glow": "255,150,130", "level": 0.85},
            "speaking":  {"core": "#fff0fa", "mid": "#ff5ee0", "deep": "#600848", "glow": "255,120,220", "level": 1.00},
            "thinking":  {"core": "#f2efff", "mid": "#a78bfa", "deep": "#2a1060", "glow": "180,150,255", "level": 0.60},
        },
        "css": {
            "--bg": "#12020e", "--panel": "rgba(38,5,28,.86)", "--line": "#d626b8",
            "--text": "#fff0fa", "--mute": "#f0a6dd", "--accent": "#ff3fd4",
            "--accent2": "#ff7ae6", "--ok": "#ffb8ec", "--bright": "#ffd7f4",
            "--deep": "#2a031e", "--mid": "#4a0538", "--terminal": "rgba(18,2,13,.92)",
            "--btn": "rgba(74,5,56,.88)", "--btn-hover": "rgba(194,24,158,.6)",
            "--glow": "rgba(255,63,212,.35)", "--grid": "rgba(255,63,212,.07)",
            "--stage": "rgba(18,2,14,.55)",
        },
    },
    "cobalt": {
        "label": "Cobalt Deep",
        "blurb": "Deep royal blue — the hologram sunk in ocean light.",
        "glow": 0.8,
        "palette": {
            "bg": "#02061a", "panel": "#050f33", "line": "#2b50c8",
            "text": "#eef4ff", "mute": "#a6b8f0", "accent": "#4f7dff",
            "accent2": "#7aa2ff", "ok": "#34e6be", "bright": "#cfdeff",
            "deep": "#04104a", "mid": "#0f2a8f", "terminal": "#02040f",
            "active": "#0a1e5c", "send": "#2b50c8", "talk": "#0a1e5c",
        },
        "orb": {
            "calm":      {"core": "#eef4ff", "mid": "#5e8bff", "deep": "#04104a", "glow": "100,150,255", "level": 0.30},
            "listening": {"core": "#eafffa", "mid": "#4fd8c8", "deep": "#043a3d", "glow": "90,230,210", "level": 0.85},
            "speaking":  {"core": "#f2f7ff", "mid": "#6ea8ff", "deep": "#061a66", "glow": "130,180,255", "level": 1.00},
            "thinking":  {"core": "#f4f0ff", "mid": "#9a7bff", "deep": "#1c1060", "glow": "170,150,255", "level": 0.60},
        },
        "css": {
            "--bg": "#02061a", "--panel": "rgba(5,15,51,.86)", "--line": "#2b50c8",
            "--text": "#eef4ff", "--mute": "#a6b8f0", "--accent": "#4f7dff",
            "--accent2": "#7aa2ff", "--ok": "#34e6be", "--bright": "#cfdeff",
            "--deep": "#030a29", "--mid": "#04104a", "--terminal": "rgba(2,4,15,.92)",
            "--btn": "rgba(6,20,74,.88)", "--btn-hover": "rgba(43,80,200,.6)",
            "--glow": "rgba(79,125,255,.35)", "--grid": "rgba(79,125,255,.07)",
            "--stage": "rgba(2,6,26,.55)",
        },
    },
    "solar": {
        "label": "Solar Flare",
        "blurb": "Orange flare — the hologram lit like a sunset.",
        "glow": 0.85,
        "palette": {
            "bg": "#140802", "panel": "#2b1203", "line": "#c85a12",
            "text": "#fff6ec", "mute": "#f0c4a6", "accent": "#ff7a2a",
            "accent2": "#ffb05e", "ok": "#ffd23d", "bright": "#ffe3c2",
            "deep": "#4a1c04", "mid": "#8f420f", "terminal": "#120602",
            "active": "#5c2a0a", "send": "#c85a12", "talk": "#5c2a0a",
        },
        "orb": {
            "calm":      {"core": "#fff6ec", "mid": "#ff8a3d", "deep": "#4a1c04", "glow": "255,150,80", "level": 0.30},
            "listening": {"core": "#fffbec", "mid": "#ffd23d", "deep": "#4a3404", "glow": "255,210,90", "level": 0.85},
            "speaking":  {"core": "#fff4ec", "mid": "#ff6a3d", "deep": "#601f08", "glow": "255,120,80", "level": 1.00},
            "thinking":  {"core": "#fff0f2", "mid": "#ff5e7a", "deep": "#4a0a24", "glow": "255,110,140", "level": 0.60},
        },
        "css": {
            "--bg": "#140802", "--panel": "rgba(43,18,3,.86)", "--line": "#c85a12",
            "--text": "#fff6ec", "--mute": "#f0c4a6", "--accent": "#ff7a2a",
            "--accent2": "#ffb05e", "--ok": "#ffd23d", "--bright": "#ffe3c2",
            "--deep": "#2b1002", "--mid": "#4a1c04", "--terminal": "rgba(18,6,2,.92)",
            "--btn": "rgba(74,28,4,.88)", "--btn-hover": "rgba(200,90,18,.6)",
            "--glow": "rgba(255,122,42,.35)", "--grid": "rgba(255,122,42,.07)",
            "--stage": "rgba(20,8,2,.55)",
        },
    },
    "glacier": {
        "label": "Glacier",
        "blurb": "Pale ice light — the coolest, quietest hologram.",
        "glow": 0.55,
        "palette": {
            "bg": "#04141c", "panel": "#082633", "line": "#5eb8d6",
            "text": "#f2fcff", "mute": "#a8d4e6", "accent": "#a5ecff",
            "accent2": "#d8f7ff", "ok": "#a5ffd8", "bright": "#ffffff",
            "deep": "#0a2e3d", "mid": "#175a73", "terminal": "#04141a",
            "active": "#0d3d52", "send": "#2b86ab", "talk": "#0d3d52",
        },
        "orb": {
            "calm":      {"core": "#ffffff", "mid": "#a5ecff", "deep": "#0a2e3d", "glow": "180,240,255", "level": 0.25},
            "listening": {"core": "#f2fffa", "mid": "#a5ffd8", "deep": "#0a3d2e", "glow": "170,255,220", "level": 0.80},
            "speaking":  {"core": "#ffffff", "mid": "#c8f4ff", "deep": "#0d3d52", "glow": "200,245,255", "level": 0.95},
            "thinking":  {"core": "#f5f8ff", "mid": "#c8d8ff", "deep": "#16264d", "glow": "200,220,255", "level": 0.55},
        },
        "css": {
            "--bg": "#04141c", "--panel": "rgba(8,38,51,.86)", "--line": "#5eb8d6",
            "--text": "#f2fcff", "--mute": "#a8d4e6", "--accent": "#a5ecff",
            "--accent2": "#d8f7ff", "--ok": "#a5ffd8", "--bright": "#ffffff",
            "--deep": "#06222e", "--mid": "#0a2e3d", "--terminal": "rgba(4,20,26,.92)",
            "--btn": "rgba(13,61,82,.88)", "--btn-hover": "rgba(43,134,171,.55)",
            "--glow": "rgba(165,236,255,.3)", "--grid": "rgba(165,236,255,.06)",
            "--stage": "rgba(4,20,28,.55)",
        },
    },
    # Solo's colour combinations (2027-01-01): "different colors of
    # the UI — like red and black, and orange and black, and purple
    # and black, and gold and black, and silver and black. Blue and
    # gold. Different type of color combinations that it's
    # unimaginable for Jarvis." Red and black is the Bear anchor
    # above; these are the rest of her list, each its own full
    # treatment on true black, plus four more pairings in the same
    # spirit (Rose/Black, Teal and Gold, Aurora, Peacock).
    "ember": {
        "label": "Ember Orange/Black",
        "blurb": "Burnt orange embers on true black — Solo's orange and black.",
        "glow": 0.9,
        "palette": {
            "bg": "#050200", "panel": "#1c0d02", "line": "#b34a08",
            "text": "#fff3e8", "mute": "#e8b48f", "accent": "#ff6a1a",
            "accent2": "#ffa03d", "ok": "#ffd23d", "bright": "#ffdfc2",
            "deep": "#381a03", "mid": "#7a3405", "terminal": "#0d0501",
            "active": "#57260a", "send": "#b34a08", "talk": "#57260a",
        },
        "orb": {
            "calm":      {"core": "#fff3e6", "mid": "#ff7a26", "deep": "#381a03", "glow": "255,130,50", "level": 0.30},
            "listening": {"core": "#fff8ec", "mid": "#ffb03d", "deep": "#463005", "glow": "255,190,90", "level": 0.85},
            "speaking":  {"core": "#fff2e6", "mid": "#ff5a1a", "deep": "#571f03", "glow": "255,110,50", "level": 1.00},
            "thinking":  {"core": "#f2efff", "mid": "#a78bfa", "deep": "#24104a", "glow": "175,145,255", "level": 0.60},
        },
        "css": {
            "--bg": "#050200", "--panel": "rgba(28,13,2,.88)", "--line": "#b34a08",
            "--text": "#fff3e8", "--mute": "#e8b48f", "--accent": "#ff6a1a",
            "--accent2": "#ffa03d", "--ok": "#ffd23d", "--bright": "#ffdfc2",
            "--deep": "#200e01", "--mid": "#381a03", "--terminal": "rgba(13,5,1,.92)",
            "--btn": "rgba(56,26,3,.88)", "--btn-hover": "rgba(179,74,8,.6)",
            "--glow": "rgba(255,106,26,.35)", "--grid": "rgba(255,106,26,.07)",
            "--stage": "rgba(5,2,0,.55)",
        },
    },
    "royal": {
        "label": "Royal Purple/Black",
        "blurb": "Jewel royal purple on true black — Solo's purple and black.",
        "glow": 0.9,
        "palette": {
            "bg": "#05010d", "panel": "#150529", "line": "#7c2bd6",
            "text": "#f6efff", "mute": "#c2a3ec", "accent": "#9d3dff",
            "accent2": "#c07dff", "ok": "#e3b8ff", "bright": "#ecd9ff",
            "deep": "#2a0a52", "mid": "#571a9e", "terminal": "#0a0218",
            "active": "#3d1166", "send": "#7c2bd6", "talk": "#3d1166",
        },
        "orb": {
            "calm":      {"core": "#f8efff", "mid": "#9d4dff", "deep": "#2a0a52", "glow": "170,100,255", "level": 0.30},
            "listening": {"core": "#fff0fa", "mid": "#e879f9", "deep": "#4a044e", "glow": "240,171,252", "level": 0.85},
            "speaking":  {"core": "#f6efff", "mid": "#8b3dff", "deep": "#380a66", "glow": "165,110,255", "level": 1.00},
            "thinking":  {"core": "#eef4ff", "mid": "#6ea8ff", "deep": "#0f2452", "glow": "140,180,255", "level": 0.60},
        },
        "css": {
            "--bg": "#05010d", "--panel": "rgba(21,5,41,.88)", "--line": "#7c2bd6",
            "--text": "#f6efff", "--mute": "#c2a3ec", "--accent": "#9d3dff",
            "--accent2": "#c07dff", "--ok": "#e3b8ff", "--bright": "#ecd9ff",
            "--deep": "#17052e", "--mid": "#2a0a52", "--terminal": "rgba(10,2,24,.92)",
            "--btn": "rgba(42,10,82,.88)", "--btn-hover": "rgba(124,43,214,.6)",
            "--glow": "rgba(157,61,255,.35)", "--grid": "rgba(157,61,255,.08)",
            "--stage": "rgba(5,1,13,.55)",
        },
    },
    "gilded": {
        "label": "Gilded Gold/Black",
        "blurb": "Metallic gold leaf on true black — Solo's gold and black.",
        "glow": 0.85,
        "palette": {
            "bg": "#050400", "panel": "#1a1502", "line": "#a8860a",
            "text": "#fffae0", "mute": "#ddc37a", "accent": "#ffd21f",
            "accent2": "#ffe97a", "ok": "#fff3b0", "bright": "#fffbd1",
            "deep": "#2e2403", "mid": "#75600c", "terminal": "#0d0a01",
            "active": "#4a3d05", "send": "#a8860a", "talk": "#4a3d05",
        },
        "orb": {
            "calm":      {"core": "#fffce8", "mid": "#ffd21f", "deep": "#2e2403", "glow": "255,215,80", "level": 0.30},
            "listening": {"core": "#fffef5", "mid": "#ffe97a", "deep": "#40360a", "glow": "255,235,150", "level": 0.85},
            "speaking":  {"core": "#fffbe8", "mid": "#ffcf0d", "deep": "#4a3a04", "glow": "255,220,90", "level": 1.00},
            "thinking":  {"core": "#f4f0ff", "mid": "#9a8cff", "deep": "#1e1a4d", "glow": "170,160,255", "level": 0.60},
        },
        "css": {
            "--bg": "#050400", "--panel": "rgba(26,21,2,.88)", "--line": "#a8860a",
            "--text": "#fffae0", "--mute": "#ddc37a", "--accent": "#ffd21f",
            "--accent2": "#ffe97a", "--ok": "#fff3b0", "--bright": "#fffbd1",
            "--deep": "#171204", "--mid": "#2e2403", "--terminal": "rgba(13,10,1,.92)",
            "--btn": "rgba(46,36,3,.88)", "--btn-hover": "rgba(168,134,10,.6)",
            "--glow": "rgba(255,210,31,.35)", "--grid": "rgba(255,210,31,.07)",
            "--stage": "rgba(5,4,0,.55)",
        },
    },
    "silver": {
        "label": "Silver/Black",
        "blurb": "Polished chrome silver on true black — Solo's silver and black.",
        "glow": 0.5,
        "palette": {
            "bg": "#040405", "panel": "#141518", "line": "#7d8590",
            "text": "#f7f9fb", "mute": "#b9c0c9", "accent": "#d7dee8",
            "accent2": "#f2f6fb", "ok": "#c8ffe9", "bright": "#ffffff",
            "deep": "#1d2126", "mid": "#4c545e", "terminal": "#0a0b0c",
            "active": "#2c3138", "send": "#7d8590", "talk": "#2c3138",
        },
        "orb": {
            "calm":      {"core": "#ffffff", "mid": "#d7dee8", "deep": "#1d2126", "glow": "225,235,245", "level": 0.28},
            "listening": {"core": "#f2fffa", "mid": "#a5ffd8", "deep": "#0d2e24", "glow": "180,255,220", "level": 0.80},
            "speaking":  {"core": "#ffffff", "mid": "#e8eef5", "deep": "#262c33", "glow": "240,246,252", "level": 0.95},
            "thinking":  {"core": "#f2f5ff", "mid": "#aebfff", "deep": "#1a2440", "glow": "185,205,255", "level": 0.55},
        },
        "css": {
            "--bg": "#040405", "--panel": "rgba(20,21,24,.88)", "--line": "#7d8590",
            "--text": "#f7f9fb", "--mute": "#b9c0c9", "--accent": "#d7dee8",
            "--accent2": "#f2f6fb", "--ok": "#c8ffe9", "--bright": "#ffffff",
            "--deep": "#101214", "--mid": "#1d2126", "--terminal": "rgba(10,11,12,.94)",
            "--btn": "rgba(29,33,38,.9)", "--btn-hover": "rgba(125,133,144,.55)",
            "--glow": "rgba(215,222,232,.3)", "--grid": "rgba(215,222,232,.06)",
            "--stage": "rgba(4,4,5,.55)",
        },
    },
    "bluegold": {
        "label": "Blue and Gold",
        "blurb": "Deep royal blue with gold light — Solo's blue and gold.",
        "glow": 0.85,
        "palette": {
            "bg": "#02081c", "panel": "#04122e", "line": "#2b50c8",
            "text": "#eef4ff", "mute": "#a3b8e8", "accent": "#4f7dff",
            "accent2": "#ffcf3d", "ok": "#ffe97a", "bright": "#d6e4ff",
            "deep": "#04103a", "mid": "#0f2a7a", "terminal": "#02040f",
            "active": "#0a1e52", "send": "#2b50c8", "talk": "#0a1e52",
        },
        "orb": {
            "calm":      {"core": "#eef4ff", "mid": "#5e8bff", "deep": "#04103a", "glow": "100,150,255", "level": 0.30},
            "listening": {"core": "#fffbe8", "mid": "#ffcf3d", "deep": "#40300a", "glow": "255,215,100", "level": 0.85},
            "speaking":  {"core": "#fff6d6", "mid": "#ffb020", "deep": "#4a3204", "glow": "255,200,80", "level": 1.00},
            "thinking":  {"core": "#eef4ff", "mid": "#7aa2ff", "deep": "#0a1c52", "glow": "130,170,255", "level": 0.60},
        },
        "css": {
            "--bg": "#02081c", "--panel": "rgba(4,18,46,.87)", "--line": "#2b50c8",
            "--text": "#eef4ff", "--mute": "#a3b8e8", "--accent": "#4f7dff",
            "--accent2": "#ffcf3d", "--ok": "#ffe97a", "--bright": "#d6e4ff",
            "--deep": "#030c26", "--mid": "#04103a", "--terminal": "rgba(2,4,15,.92)",
            "--btn": "rgba(6,20,64,.88)", "--btn-hover": "rgba(43,80,200,.6)",
            "--glow": "rgba(120,160,255,.35)", "--grid": "rgba(140,170,255,.08)",
            "--stage": "rgba(2,8,28,.55)",
        },
    },
    "rose": {
        "label": "Rose/Black",
        "blurb": "Rose pink on true black — softer than neon, warmer than red.",
        "glow": 0.85,
        "palette": {
            "bg": "#0d0207", "panel": "#24040f", "line": "#c22a54",
            "text": "#fff0f3", "mute": "#eda3b5", "accent": "#ff4d6d",
            "accent2": "#ff8fa3", "ok": "#ffc2d1", "bright": "#ffe0e6",
            "deep": "#42081a", "mid": "#851233", "terminal": "#12030a",
            "active": "#59091f", "send": "#c22a54", "talk": "#59091f",
        },
        "orb": {
            "calm":      {"core": "#fff0f3", "mid": "#ff5c7a", "deep": "#42081a", "glow": "255,110,140", "level": 0.30},
            "listening": {"core": "#fff6ec", "mid": "#ffb03d", "deep": "#463005", "glow": "255,190,100", "level": 0.85},
            "speaking":  {"core": "#fff0f2", "mid": "#ff4d6d", "deep": "#59091f", "glow": "255,100,130", "level": 1.00},
            "thinking":  {"core": "#f4f0ff", "mid": "#9a8cff", "deep": "#241a4d", "glow": "170,160,255", "level": 0.60},
        },
        "css": {
            "--bg": "#0d0207", "--panel": "rgba(36,4,15,.87)", "--line": "#c22a54",
            "--text": "#fff0f3", "--mute": "#eda3b5", "--accent": "#ff4d6d",
            "--accent2": "#ff8fa3", "--ok": "#ffc2d1", "--bright": "#ffe0e6",
            "--deep": "#29040f", "--mid": "#42081a", "--terminal": "rgba(18,3,10,.92)",
            "--btn": "rgba(66,8,26,.88)", "--btn-hover": "rgba(194,42,84,.6)",
            "--glow": "rgba(255,77,109,.35)", "--grid": "rgba(255,77,109,.07)",
            "--stage": "rgba(13,2,7,.55)",
        },
    },
    "tealgold": {
        "label": "Teal and Gold",
        "blurb": "Deep teal water with gold light on it.",
        "glow": 0.8,
        "palette": {
            "bg": "#01140f", "panel": "#03231c", "line": "#0f8a75",
            "text": "#eafffa", "mute": "#93d8c8", "accent": "#1fd6b5",
            "accent2": "#ffcf3d", "ok": "#ffe97a", "bright": "#d2fff2",
            "deep": "#06382c", "mid": "#0a6e57", "terminal": "#02120d",
            "active": "#07402f", "send": "#0f8a75", "talk": "#07402f",
        },
        "orb": {
            "calm":      {"core": "#ebfffa", "mid": "#1fd6b5", "deep": "#06382c", "glow": "70,235,200", "level": 0.30},
            "listening": {"core": "#fffbe8", "mid": "#ffcf3d", "deep": "#40300a", "glow": "255,215,100", "level": 0.85},
            "speaking":  {"core": "#f2fffa", "mid": "#2fe8c0", "deep": "#07402f", "glow": "110,255,215", "level": 1.00},
            "thinking":  {"core": "#eef4ff", "mid": "#6ea8ff", "deep": "#14264d", "glow": "140,180,255", "level": 0.60},
        },
        "css": {
            "--bg": "#01140f", "--panel": "rgba(3,35,28,.87)", "--line": "#0f8a75",
            "--text": "#eafffa", "--mute": "#93d8c8", "--accent": "#1fd6b5",
            "--accent2": "#ffcf3d", "--ok": "#ffe97a", "--bright": "#d2fff2",
            "--deep": "#04231b", "--mid": "#06382c", "--terminal": "rgba(2,18,13,.92)",
            "--btn": "rgba(6,56,44,.88)", "--btn-hover": "rgba(15,138,117,.6)",
            "--glow": "rgba(31,214,181,.33)", "--grid": "rgba(31,214,181,.07)",
            "--stage": "rgba(1,20,15,.55)",
        },
    },
    "aurora": {
        "label": "Aurora",
        "blurb": "Northern lights on black — green fire, violet edges.",
        "glow": 0.8,
        "palette": {
            "bg": "#020d0a", "panel": "#041f18", "line": "#1fa37a",
            "text": "#eafff6", "mute": "#9adbbd", "accent": "#3dffb0",
            "accent2": "#b78cff", "ok": "#a5ffd8", "bright": "#dcffef",
            "deep": "#06382a", "mid": "#0f6e4a", "terminal": "#02120d",
            "active": "#0a4030", "send": "#1fa37a", "talk": "#0a4030",
        },
        "orb": {
            "calm":      {"core": "#ebfff5", "mid": "#3dffb0", "deep": "#06382a", "glow": "90,255,180", "level": 0.30},
            "listening": {"core": "#f0f8ff", "mid": "#6ee7ff", "deep": "#0a2e4a", "glow": "130,225,255", "level": 0.85},
            "speaking":  {"core": "#f5fff8", "mid": "#4dff9e", "deep": "#07402a", "glow": "120,255,170", "level": 1.00},
            "thinking":  {"core": "#f8f0ff", "mid": "#b78cff", "deep": "#2a1060", "glow": "190,150,255", "level": 0.60},
        },
        "css": {
            "--bg": "#020d0a", "--panel": "rgba(4,31,24,.87)", "--line": "#1fa37a",
            "--text": "#eafff6", "--mute": "#9adbbd", "--accent": "#3dffb0",
            "--accent2": "#b78cff", "--ok": "#a5ffd8", "--bright": "#dcffef",
            "--deep": "#031f16", "--mid": "#06382a", "--terminal": "rgba(2,18,13,.92)",
            "--btn": "rgba(6,56,42,.88)", "--btn-hover": "rgba(31,163,122,.6)",
            "--glow": "rgba(61,255,176,.3)", "--grid": "rgba(61,255,176,.07)",
            "--stage": "rgba(2,13,10,.55)",
        },
    },
    "peacock": {
        "label": "Peacock",
        "blurb": "Iridescent peacock light — teal, blue and green in one feather.",
        "glow": 0.8,
        "palette": {
            "bg": "#010d14", "panel": "#03202e", "line": "#0e7d9c",
            "text": "#eafcff", "mute": "#93cbdd", "accent": "#19c2e6",
            "accent2": "#2fe8a8", "ok": "#a5ffe9", "bright": "#d2f7ff",
            "deep": "#06303d", "mid": "#0a5a73", "terminal": "#02141c",
            "active": "#073f52", "send": "#0e7d9c", "talk": "#073f52",
        },
        "orb": {
            "calm":      {"core": "#ebfcff", "mid": "#19c2e6", "deep": "#06303d", "glow": "70,210,245", "level": 0.30},
            "listening": {"core": "#ebfff5", "mid": "#2fe8a8", "deep": "#06382a", "glow": "100,245,190", "level": 0.85},
            "speaking":  {"core": "#f2fcff", "mid": "#33ccff", "deep": "#073a52", "glow": "110,220,255", "level": 1.00},
            "thinking":  {"core": "#f4f0ff", "mid": "#9a7bff", "deep": "#1e1060", "glow": "170,150,255", "level": 0.60},
        },
        "css": {
            "--bg": "#010d14", "--panel": "rgba(3,32,46,.87)", "--line": "#0e7d9c",
            "--text": "#eafcff", "--mute": "#93cbdd", "--accent": "#19c2e6",
            "--accent2": "#2fe8a8", "--ok": "#a5ffe9", "--bright": "#d2f7ff",
            "--deep": "#021a24", "--mid": "#06303d", "--terminal": "rgba(2,20,28,.92)",
            "--btn": "rgba(6,48,61,.88)", "--btn-hover": "rgba(14,125,156,.6)",
            "--glow": "rgba(25,194,230,.33)", "--grid": "rgba(25,194,230,.07)",
            "--stage": "rgba(1,13,20,.55)",
        },
    },
    "stark": {
        "label": "Stark Reactor",
        "blurb": "Tony's Jarvis: reactor cyan-blue on deep blue-black, "
                 "bright as an arc reactor core — the film look, in "
                 "Solo's own palette.",
        "glow": 0.95,
        "palette": {
            "bg": "#010812", "panel": "#02182e", "line": "#1595cc",
            "text": "#eafcff", "mute": "#93d4f2", "accent": "#33ccff",
            "accent2": "#99f0ff", "ok": "#a5ffe9", "bright": "#d9f9ff",
            "deep": "#03304d", "mid": "#0a5f8f", "terminal": "#010a14",
            "active": "#074a73", "send": "#0a6aa8", "talk": "#074a73",
        },
        "orb": {
            "calm":      {"core": "#f2fdff", "mid": "#38c8ff", "deep": "#03304d", "glow": "80,210,255", "level": 0.30},
            "listening": {"core": "#f2fffb", "mid": "#3dffd8", "deep": "#03453f", "glow": "90,255,215", "level": 0.85},
            "speaking":  {"core": "#ffffff", "mid": "#54d8ff", "deep": "#064a7a", "glow": "130,225,255", "level": 1.00},
            "thinking":  {"core": "#f4f8ff", "mid": "#7aa8ff", "deep": "#122a5e", "glow": "140,175,255", "level": 0.60},
        },
        "css": {
            "--bg": "#010812", "--panel": "rgba(2,24,46,.86)", "--line": "#1595cc",
            "--text": "#eafcff", "--mute": "#93d4f2", "--accent": "#33ccff",
            "--accent2": "#99f0ff", "--ok": "#a5ffe9", "--bright": "#d9f9ff",
            "--deep": "#02182e", "--mid": "#03304d", "--terminal": "rgba(1,10,20,.92)",
            "--btn": "rgba(3,48,77,.88)", "--btn-hover": "rgba(10,95,143,.6)",
            "--glow": "rgba(51,204,255,.4)", "--grid": "rgba(51,204,255,.08)",
            "--stage": "rgba(1,8,18,.55)",
        },
    },
}

STYLE_ORDER = ["bear", "classic", "crimson", "gold", "emerald", "violet",
               "mono", "magenta", "cobalt", "solar", "glacier",
               "ember", "royal", "gilded", "silver", "bluegold",
               "rose", "tealgold", "aurora", "peacock", "stark"]

# Which style each persona wears. The persona registry (PR #42) only
# carried a free-text "accent" note; this map is the applied version.
PERSONA_STYLES = {
    "jarvis": "classic",
    "ultron": "crimson",
    "friday": "gold",
    "jocasta": "violet",
    "lilbear": "bear",
    # The found roster (feat/jarvis-more-personas): each persona's own
    # declared accent from its personas/<id>.json file.
    "edith": "emerald",
    "vision": "classic",
    "karen": "gold",
    "oracle": "violet",
    "gecko": "emerald",
    "veronica": "crimson",
    "forge": "mono",
    "heimdall": "gold",
    "agata": "violet",
    # Research personas (2026-12-31): their declared accents.
    "wren": "gold",
    "sage": "emerald",
    "nona": "violet",
    # Blip (2027-01-01): the drone companion's declared accent.
    "blip": "gold",
    # Ada & Maya (2027-01-01, persona sweep): declared accents.
    "ada": "violet",
    # Maya declares emerald, a style the registry really has. (Her first
    # sweep entry declared the word "teal", which is only an alias for
    # emerald — the re-grounded persona declares the real style.)
    "maya": "emerald",
    # Stark (2027-01-01, Solo's ask): the inventor wears his own
    # reactor style — the pairing Solo asked for.
    "stark": "stark",
    # Hitachi (2027-01-02, Solo's ask): the day-keeper wears Solo's
    # own Bear Red/Black — its declared accent in its JSON file.
    "hitachi": "bear",
    # Sasuke (2027-01-02, Solo's ask): the anime game maker declares
    # violet, like the galaxy he wears.
    "sasuke": "violet",
}

# --------------------------------------------------------------------- designs
# A colour style says WHAT colours the interface wears; a design says
# HOW it is shaped: corner treatment, border/glow treatment, typography,
# button shape, orb ring style, background treatment and animation
# intensity. The axes combine freely — 7 colours x 5 designs — the way
# jarvis-panel mixes colour x font x button style and ashwinsingh2007
# layers its design styles (corners/shadows/type) over colour themes.
# Each design carries: the shape vocabulary (corners/edge/button/
# orb_ring/background/motion), safe local font stacks (web + tkinter),
# and the web design variables the hologram page applies on top of the
# colour style's variables. All values are original to this registry;
# the researched projects supplied the idea of the axes, nothing else.

DEFAULT_DESIGN = "hologram"

# The hologram page's blueprint-grid backdrop, shared by the two grid
# designs (it references the colour style's own CSS variables).
_GRID_BGIMG = (
    "linear-gradient(var(--grid) 1px, transparent 1px), "
    "linear-gradient(90deg, var(--grid) 1px, transparent 1px), "
    "radial-gradient(circle at 50% 42%, var(--mid) 0, var(--deep) 46%, var(--bg) 78%)")
_PLAIN_BGIMG = (
    "radial-gradient(circle at 50% 42%, var(--mid) 0, "
    "var(--deep) 52%, var(--bg) 85%)")

DESIGNS = {
    "hologram": {
        "label": "Classic Hologram",
        "blurb": "The original Jarvis design: square panels, a soft neon "
                 "halo, segmented reactor rings over a blueprint grid.",
        "source": "Solo's own interface, written down as a design — the "
                  "baseline the other designs vary from.",
        "corners": "square", "edge": "halo", "button": "square",
        "orb_ring": "segmented", "background": "grid",
        "motion": "standard", "motion_speed": 1.0,
        "font_display": '"Segoe UI", Arial, sans-serif',
        "font_body": 'Consolas, "Segoe UI", monospace',
        "font_gui": ("Segoe UI", "Consolas"),
        "css": {
            "--radius": "0px", "--btn-radius": "0px", "--btn-clip": "none",
            "--font-display": '"Segoe UI", Arial, sans-serif',
            "--font-body": 'Consolas, "Segoe UI", monospace',
            "--panel-shadow": "none",
            "--btn-shadow": "0 0 12px var(--glow)",
            "--tracking": "8px", "--grid-size": "42px",
            "--bgimg": _GRID_BGIMG,
            "--bgsize": "42px 42px, 42px 42px, 100% 100%",
        },
    },
    "angular": {
        "label": "Angular Tech",
        "blurb": "Chamfered corners, hard neon edges, monospace type, a "
                 "finer grid and faster rings — a machine's design.",
        "source": "ashwinsingh2007/J.A.R.V.I.S — its design-style axis "
                  "(Terminal/Cyberpunk change corners, shadows and type, "
                  "not just colour) — plus jarvis-panel's shaped buttons.",
        "corners": "chamfered", "edge": "hard", "button": "chamfered",
        "orb_ring": "segmented", "background": "grid",
        "motion": "energetic", "motion_speed": 1.6,
        "font_display": 'Consolas, "Lucida Console", monospace',
        "font_body": 'Consolas, "Lucida Console", monospace',
        "font_gui": ("Consolas", "Consolas"),
        "css": {
            "--radius": "0px", "--btn-radius": "0px",
            "--btn-clip": "polygon(12px 0, 100% 0, 100% calc(100% - 12px), "
                          "calc(100% - 12px) 100%, 0 100%, 0 12px)",
            "--font-display": 'Consolas, "Lucida Console", monospace',
            "--font-body": 'Consolas, "Lucida Console", monospace',
            "--panel-shadow": "3px 3px 0 rgba(0,0,0,.5), 0 0 10px var(--glow)",
            "--btn-shadow": "0 0 8px var(--glow)",
            "--tracking": "12px", "--grid-size": "26px",
            "--bgimg": _GRID_BGIMG,
            "--bgsize": "26px 26px, 26px 26px, 100% 100%",
        },
    },
    "soft": {
        "label": "Soft Orb",
        "blurb": "Big soft corners, a diffuse halo, pill buttons, one "
                 "smooth ring and no grid — calm and friendly.",
        "source": "ashwinsingh2007's Neumorphic design style (soft "
                  "shadows layered over colour) and jarvis-panel's warm, "
                  "persona-first FRIDAY.",
        "corners": "soft", "edge": "halo", "button": "pill",
        "orb_ring": "single", "background": "plain",
        "motion": "calm", "motion_speed": 0.55,
        "font_display": '"Segoe UI", Arial, sans-serif',
        "font_body": '"Segoe UI", Arial, sans-serif',
        "font_gui": ("Segoe UI", "Segoe UI"),
        "css": {
            "--radius": "22px", "--btn-radius": "999px", "--btn-clip": "none",
            "--font-display": '"Segoe UI", Arial, sans-serif',
            "--font-body": '"Segoe UI", Arial, sans-serif',
            "--panel-shadow": "0 10px 30px rgba(0,0,0,.45), 0 0 24px var(--glow)",
            "--btn-shadow": "0 6px 18px rgba(0,0,0,.4), 0 0 14px var(--glow)",
            "--tracking": "4px", "--grid-size": "42px",
            "--bgimg": _PLAIN_BGIMG,
            "--bgsize": "100% 100%",
        },
    },
    "workbench": {
        "label": "Workbench",
        "blurb": "Dense and practical: small corners, flat panels, twin "
                 "rings, and an ambient particle field in the speaker's "
                 "own colour.",
        "source": "aceFelix/jarvis — its workbench skins and the "
                  "per-speaker ambient particle layer that floats over "
                  "the desk.",
        "corners": "rounded", "edge": "flat", "button": "flat",
        "orb_ring": "double", "background": "particles",
        "motion": "standard", "motion_speed": 1.0,
        "font_display": 'Consolas, "Lucida Console", monospace',
        "font_body": 'Consolas, "Segoe UI", monospace',
        "font_gui": ("Consolas", "Consolas"),
        "css": {
            "--radius": "6px", "--btn-radius": "3px", "--btn-clip": "none",
            "--font-display": 'Consolas, "Lucida Console", monospace',
            "--font-body": 'Consolas, "Segoe UI", monospace',
            "--panel-shadow": "0 2px 8px rgba(0,0,0,.4)",
            "--btn-shadow": "none",
            "--tracking": "3px", "--grid-size": "24px",
            "--bgimg": "radial-gradient(circle, var(--grid) 1.6px, "
                       "transparent 1.7px), " + _PLAIN_BGIMG,
            "--bgsize": "24px 24px, 100% 100%",
        },
    },
    "galaxy": {
        "label": "Galaxy",
        "blurb": "Layered panel rings and a particle halo over a deep "
                 "nebula backdrop — the interface as a star map.",
        "source": "Dix01/JARVIS — its Neural Galaxy view and the "
                  "parallax-depth HUD feel (depth faked with layers "
                  "here, not mouse tracking).",
        "corners": "rounded", "edge": "layered", "button": "rounded",
        "orb_ring": "particles", "background": "nebula",
        "motion": "calm", "motion_speed": 0.7,
        "font_display": '"Segoe UI", Arial, sans-serif',
        "font_body": '"Segoe UI", Consolas, sans-serif',
        "font_gui": ("Segoe UI", "Segoe UI"),
        "css": {
            "--radius": "16px", "--btn-radius": "12px", "--btn-clip": "none",
            "--font-display": '"Segoe UI", Arial, sans-serif',
            "--font-body": '"Segoe UI", Consolas, sans-serif',
            "--panel-shadow": "0 0 0 1px var(--line), 0 0 0 5px rgba(0,0,0,.35), "
                              "0 0 26px var(--glow), inset 0 0 22px rgba(0,0,0,.35)",
            "--btn-shadow": "0 0 16px var(--glow)",
            "--tracking": "10px", "--grid-size": "42px",
            "--bgimg": "radial-gradient(circle at 22% 26%, var(--mid) 0, "
                       "transparent 46%), radial-gradient(circle at 79% 72%, "
                       "var(--deep) 0, transparent 55%), " + _PLAIN_BGIMG,
            "--bgsize": "100% 100%, 100% 100%, 100% 100%",
        },
    },
    "neohead": {
        "label": "Neo Holo Head",
        "blurb": "The holographic head, refreshed: double counter-"
                 "turning rings, a particle halo and a brighter scan "
                 "sweep over rounded glass panels — the new face of "
                 "the hologram, beside the classic head it grew from.",
        "source": "Solo's own holographic head in web/index.html, "
                  "rebuilt as its own design on 2027-01-01 at her "
                  "request ('keep the head, add it as a newer UI'). "
                  "The original head is untouched: it is still the "
                  "face every other design wears.",
        "corners": "rounded", "edge": "halo", "button": "pill",
        "orb_ring": "double", "background": "nebula",
        "motion": "standard", "motion_speed": 1.15,
        "font_display": '"Segoe UI", Arial, sans-serif',
        "font_body": '"Segoe UI", Consolas, sans-serif',
        "font_gui": ("Segoe UI", "Segoe UI"),
        "css": {
            "--radius": "16px", "--btn-radius": "999px", "--btn-clip": "none",
            "--font-display": '"Segoe UI", Arial, sans-serif',
            "--font-body": '"Segoe UI", Consolas, sans-serif',
            "--panel-shadow": "0 12px 34px rgba(0,0,0,.5), 0 0 28px var(--glow)",
            "--btn-shadow": "0 0 18px var(--glow)",
            "--tracking": "5px", "--grid-size": "42px",
            "--bgimg": "radial-gradient(circle at 50% 28%, var(--mid) 0, "
                       "transparent 55%), radial-gradient(circle at 82% 78%, "
                       "var(--deep) 0, transparent 52%), " + _PLAIN_BGIMG,
            "--bgsize": "100% 100%, 100% 100%, 100% 100%",
        },
    },
}

DESIGN_ORDER = ["hologram", "angular", "soft", "workbench", "galaxy",
                "neohead"]

# Which design each persona wears (colour map is PERSONA_STYLES above).
PERSONA_DESIGNS = {
    "jarvis": "hologram",
    "ultron": "angular",
    "friday": "soft",
    "jocasta": "galaxy",
    "lilbear": "hologram",
    # The found roster: each persona's declared design from its JSON file.
    "edith": "angular",
    "vision": "workbench",
    "karen": "hologram",
    "oracle": "workbench",
    "gecko": "workbench",
    "veronica": "soft",
    "forge": "angular",
    "heimdall": "galaxy",
    "agata": "soft",
    # Research personas (2026-12-31): their declared designs.
    "wren": "soft",
    "sage": "hologram",
    "nona": "soft",
    # Blip (2027-01-01): the drone companion's declared design.
    "blip": "soft",
    # Ada & Maya (2027-01-01, persona sweep): declared designs.
    "ada": "workbench",
    "maya": "soft",
    # Stark (2027-01-01, Solo's ask): the inventor wears the classic
    # hologram design under his reactor colours.
    "stark": "hologram",
    # Hitachi & Sasuke (2027-01-02): the classic hologram design,
    # like Jarvis.
    "hitachi": "hologram",
    "sasuke": "hologram",
}

_DESIGN_ALIASES = {
    "classic hologram": "hologram", "hologram": "hologram",
    "angular tech": "angular", "angular": "angular",
    "soft orb": "soft", "soft": "soft",
    "workbench": "workbench",
    "neural galaxy": "galaxy", "galaxy": "galaxy",
    "neo holo head": "neohead", "neo head": "neohead",
    "new holo head": "neohead",
}
_DESIGN_ALIAS_KEYS = sorted(_DESIGN_ALIASES, key=len, reverse=True)
# Design names distinctive enough to claim a "... style/theme/look"
# sentence too. Bare "hologram"/"soft" are NOT here: "hologram blue"
# is a colour alias, so those two only switch designs when the word
# "design" is said.
_DISTINCTIVE_DESIGN_ALIASES = (
    "classic hologram", "angular tech", "soft orb", "neural galaxy",
    "workbench", "galaxy", "angular", "neo holo head", "neo head",
)

# -------------------------------------------------------------------- holograms
# A colour says what colours; a design says how the interface is
# shaped; a HOLOGRAM says what the orb itself is built from: its core
# (solid gradient sphere / small nucleus / galaxy swirl / a ball of
# particles / a wireframe globe), its ring system (the design's own /
# three tilted gyroscopic rings / a ring of glyphs / one plain ring /
# none), its particle treatment, the form its voice waveform takes,
# how fast it spins and how strongly it breathes at idle. Seventeen
# holograms combine with every colour x design. The constructions are
# re-engineered from the researched projects (see
# jarvis-hologram-research-2026-12-30.md) as original 2D parameters —
# her renderers are a canvas and a PIL frame painter, no WebGL — and
# each entry names the project whose idea it draws on.
#
# Each entry also carries a "face": what the app page's stage draws.
# "orb" faces are ORBS — the form Jarvis has always opened with on the
# hologram page (web/hologram.html) — "head" faces wear the same
# constructions around the holographic head the app page grew, and
# "hybrid" is a face living inside an orb. The first seven entries
# predate the field and are the head faces (the payload exports "head"
# for them); the orb family was added 2027-01-01 at Solo's word —
# "the original Jarvis has always been an orb" — with the Original
# Jarvis Orb as the default face and every orb form a named,
# switchable entry beside the head faces, never instead of them.

HOLOGRAMS = {
    "classic": {
        "label": "Classic Orb",
        "core": "solid", "rings": "design", "particles": "none",
        "waveform": "bars", "spin": 1.0, "pulse": 0.5,
        "blurb": "The smooth glass orb with swirling energy inside and "
                 "the design's own rings — the hologram Jarvis ships with.",
        "source": "Solo's existing orb; the reactor family in Dix01/JARVIS "
                  "and Amara (canvas rings + pulsating core).",
    },
    "gyroscope": {
        "label": "Gyroscope Rings",
        "core": "solid", "rings": "gyroscope", "particles": "none",
        "waveform": "ring", "spin": 1.25, "pulse": 0.4,
        "blurb": "Three rings tilted on different axes precess around "
                 "the orb like a gyroscope; the voice draws one rippling ring.",
        "source": "jarvis-panel's three.js holo-core (rings/satellites as "
                  "geometry); Zenith Amethyst's rotating ellipses.",
    },
    "particle": {
        "label": "Particle Sphere",
        "core": "particles", "rings": "none", "particles": "sphere",
        "waveform": "bars", "spin": 0.8, "pulse": 0.7,
        "blurb": "The ball itself is hundreds of points on a Fibonacci "
                 "sphere, turning slowly, with the voice bars as an EQ halo.",
        "source": "Zenith's Arc skin (Fibonacci particle sphere + EQ halo, "
                  "2D canvas); Minhen96's shape-morphing particle clouds.",
    },
    "galaxy": {
        "label": "Galaxy Core",
        "core": "galaxy", "rings": "single", "particles": "field",
        "waveform": "bars", "spin": 0.9, "pulse": 0.5,
        "blurb": "A spiral galaxy for a core — three arms of stars "
                 "wheeling around a bright centre, dust drifting beyond.",
        "source": "Dix01's Neural Galaxy; Minhen96's Galaxy particle shape.",
    },
    "waveform": {
        "label": "Waveform Ring",
        "core": "nucleus", "rings": "single", "particles": "none",
        "waveform": "ring", "spin": 0.6, "pulse": 0.85,
        "blurb": "A small bright nucleus, and the voice itself drawn as "
                 "one closed rippling ring — the quietest, most vocal look.",
        "source": "Amara's mic-level rings; ASDprogrammer521's voice ring "
                  "around the model.",
    },
    "glyph": {
        "label": "Glyph Halo",
        "core": "solid", "rings": "glyph", "particles": "halo",
        "waveform": "bars", "spin": 0.7, "pulse": 0.5,
        "blurb": "A ring of glyphs turns slowly around the orb — and "
                 "scrambles, faster and faster, while Jarvis is thinking.",
        "source": "JayDev-27's Signal look (glyphs scramble in rings "
                  "while thinking).",
    },
    "globe": {
        "label": "Wireframe Globe",
        "core": "wireframe", "rings": "single", "particles": "halo",
        "waveform": "none", "spin": 0.7, "pulse": 0.35,
        "blurb": "No solid ball at all — a rotating wireframe globe of "
                 "latitude and longitude lines, with orbiting nodes.",
        "source": "Sk8ter2404's holographic wireframe globe; the layered "
                  "wireframe shells in zeus-orb-ui and Jarvis_Ironman.",
    },
    # ------------------------------------------------ the orb family
    # Added 2027-01-01 at Solo's word: the original Jarvis is an ORB,
    # and the orb forms belong in the app as named faces of their own —
    # beside the head faces above, never instead of them. Each orb
    # face below wears one researched construction (the same parameter
    # sets the hologram page and the PIL painter draw as orbs), plus
    # two forms the research named that the first seven lacked: the
    # Saturn particle orb (Minhen96's morph shapes) and the Orb Face
    # hybrid (a face living in the orb, Solo's own ask).
    "orb": {
        "label": "Original Jarvis Orb",
        "core": "solid", "rings": "design", "particles": "none",
        "waveform": "bars", "spin": 1.0, "pulse": 0.5,
        "face": "orb",
        "blurb": "The original Jarvis: a smooth glass orb with swirling "
                 "energy inside and the design's own reactor rings — "
                 "the look Jarvis has always opened with, kept as a "
                 "named face Solo can always pick by name.",
        "source": "Solo's original orb (web/hologram.html); the reactor "
                  "family in Dix01/JARVIS and Amara. Made the default "
                  "face 2027-01-01 at Solo's verdict: 'the original "
                  "Jarvis has always been an orb.'",
    },
    "orbgyro": {
        "label": "Gyro Orb",
        "core": "solid", "rings": "gyroscope", "particles": "none",
        "waveform": "ring", "spin": 1.25, "pulse": 0.4,
        "face": "orb",
        "blurb": "The glass orb inside three tilted, precessing "
                 "gyroscope rings, the voice drawn as one rippling "
                 "ring — the Gyroscope Rings construction worn by an "
                 "orb instead of the head.",
        "source": "jarvis-panel's three.js holo-core; Zenith Amethyst's "
                  "rotating ellipses — the orb-faced twin of Gyroscope "
                  "Rings.",
    },
    "orbparticle": {
        "label": "Particle Orb",
        "core": "particles", "rings": "none", "particles": "sphere",
        "waveform": "bars", "spin": 0.8, "pulse": 0.7,
        "face": "orb",
        "blurb": "The orb is hundreds of points on a Fibonacci sphere, "
                 "turning slowly, with the voice bars as an EQ halo — "
                 "Particle Sphere as a true orb.",
        "source": "Zenith's Arc skin (Fibonacci particle sphere + EQ "
                  "halo, 2D canvas); Minhen96's shape-morphing particle "
                  "clouds.",
    },
    "orbgalaxy": {
        "label": "Galaxy Orb",
        "core": "galaxy", "rings": "single", "particles": "field",
        "waveform": "bars", "spin": 0.9, "pulse": 0.5,
        "face": "orb",
        "blurb": "A spiral galaxy wheeling inside the orb's place — "
                 "three arms of stars around a bright centre, dust "
                 "drifting beyond one plain ring.",
        "source": "Dix01's Neural Galaxy; Minhen96's Galaxy particle "
                  "shape — the orb-faced twin of Galaxy Core.",
    },
    "orbwave": {
        "label": "Voice Orb",
        "core": "nucleus", "rings": "single", "particles": "none",
        "waveform": "ring", "spin": 0.6, "pulse": 0.85,
        "face": "orb",
        "blurb": "A small bright nucleus of an orb, and the voice "
                 "itself drawn as one closed rippling ring around it — "
                 "the quietest orb, all voice.",
        "source": "Amara's mic-level rings; ASDprogrammer521's voice "
                  "ring — the orb-faced twin of Waveform Ring.",
    },
    "orbglyph": {
        "label": "Glyph Orb",
        "core": "solid", "rings": "glyph", "particles": "halo",
        "waveform": "bars", "spin": 0.7, "pulse": 0.5,
        "face": "orb",
        "blurb": "The glass orb inside a turning ring of glyphs that "
                 "scrambles, faster and faster, while Jarvis is "
                 "thinking — Glyph Halo worn by an orb.",
        "source": "JayDev-27's Signal look — the orb-faced twin of "
                  "Glyph Halo.",
    },
    "orbglobe": {
        "label": "Globe Orb",
        "core": "wireframe", "rings": "single", "particles": "halo",
        "waveform": "none", "spin": 0.7, "pulse": 0.35,
        "face": "orb",
        "blurb": "A rotating wireframe globe of latitude and longitude "
                 "lines with orbiting nodes — the Wireframe Globe as "
                 "the orb itself, no head.",
        "source": "Sk8ter2404's holographic wireframe globe; the "
                  "layered wireframe shells in zeus-orb-ui and "
                  "Jarvis_Ironman.",
    },
    "orbsaturn": {
        "label": "Saturn Orb",
        "core": "particles", "rings": "saturn", "particles": "sphere",
        "waveform": "bars", "spin": 0.8, "pulse": 0.6,
        "face": "orb",
        "blurb": "A particle sphere wearing one wide, flat tilted "
                 "ring — a little Saturn of light, unmistakably still "
                 "an orb.",
        "source": "Minhen96/Jarvis-Holographic-interface — its Saturn "
                  "morph shape (particle sphere + flat ring), "
                  "re-engineered as a fixed orb form.",
    },
    "orbface": {
        "label": "Orb Face",
        "core": "solid", "rings": "design", "particles": "none",
        "waveform": "bars", "spin": 1.0, "pulse": 0.55,
        "face": "hybrid",
        "blurb": "A face living in the orb: eyes and a mouth drawn on "
                 "the glass of the Original Jarvis Orb, inside its "
                 "reactor rings — an orb that is also a face.",
        "source": "Solo's direction 2027-01-01: 'an actual different "
                  "type of orb but it's also a face but it's also "
                  "orb.' The researched cousin is ASDprogrammer521's "
                  "voice ring around the model.",
    },
    "orbhead": {
        "label": "3D Model Head",
        "core": "solid", "rings": "design", "particles": "none",
        "waveform": "bars", "spin": 1.0, "pulse": 0.5,
        "face": "orbhead",
        "blurb": "The 3D-model head: Jarvis's wireframe holographic "
                 "head — the model the app has always drawn — as a "
                 "face you switch into. Its mouth moves while Jarvis "
                 "speaks, it turns and looks toward you, and it is a "
                 "woman's head when the voice is a woman's, a man's "
                 "when the voice is a man's.",
        "source": "Solo's direction 2027-01-01: 'make it where it also "
                  "has an orb head — eyes and ears and a mouth that "
                  "actually moves, rigged to move, it actually sees "
                  "you, turns its head — different gender of head: "
                  "woman if the voice is a woman, male if it looks "
                  "like a male head.' Her verdict the same day on the "
                  "first drawing (a face inside the glass orb): 'Make "
                  "it just like that 3D model one that you had of the "
                  "head that you recently had, but it's an option to "
                  "switch into. The one that you have that's not look "
                  "quite right.' — so this face renders through the "
                  "model head's own drawing path, wearing the rig.",
    },
    "holohead": {
        "label": "Hololucent Head",
        "core": "wireframe", "rings": "design", "particles": "halo",
        "waveform": "bars", "spin": 1.0, "pulse": 0.5,
        "face": "holohead",
        "blurb": "The 3D-model head rendered hololucent — holographic "
                 "and translucent: a denser wireframe mesh, a glassier "
                 "see-through face, an echo of light around the "
                 "outline, dust drifting around it. It keeps the model "
                 "head's rig: its mouth moves while Jarvis speaks, it "
                 "turns and looks toward you, and it is a woman's "
                 "head when the voice is a woman's, a man's when the "
                 "voice is a man's.",
        "source": "Solo's word and direction 2027-01-01: 'Make a "
                  "Hololucent graphic head for Jarvis that you can "
                  "switch from the orb to the head... Hololucent just "
                  "like the other UI designs.' AbuZar-Ansarii/Jarvis "
                  "switches between an arc-reactor core and a "
                  "translucent 3D hologram bust with an audio-reactive "
                  "aura; ASDprogrammer521's voice ring rides around "
                  "its 3D model. Ideas only — the drawing is the app's "
                  "own model head in a translucent treatment.",
    },
    "holorings": {
        "label": "Hololucent Rings",
        "core": "rings", "rings": "none", "particles": "halo",
        "waveform": "bars", "spin": 0.8, "pulse": 0.55,
        "face": "holoform",
        "blurb": "A hololucent design with no face at all: tilted "
                 "translucent rings of light turning on different "
                 "axes, see-through where they cross, dust drifting "
                 "around them, the voice drawn as bars of light "
                 "around the form.",
        "source": "Solo's direction 2027-01-01 (hololucent designs "
                  "beside the orb and the head). aceFelix/jarvis's "
                  "translucent arc-reactor particle layer floats "
                  "mid-screen and pulses with the speaker; Zenith "
                  "Amethyst's rotating ellipses; Amara's glassmorphic "
                  "overlay. Ideas only, original drawing.",
    },
    "holowaves": {
        "label": "Hololucent Waves",
        "core": "waves", "rings": "none", "particles": "none",
        "waveform": "ring", "spin": 1.0, "pulse": 0.55,
        "face": "holoform",
        "blurb": "A hololucent design of pure sound: concentric "
                 "translucent waves rippling out from a bright heart "
                 "of light — the voice travelling through glass.",
        "source": "Solo's direction 2027-01-01 (hololucent designs). "
                  "Amara's mic-driven rings and ASDprogrammer521's "
                  "voice ring — the waveform drawn as closed rippling "
                  "circles. Ideas only, original drawing.",
    },
    "holovoice": {
        "label": "Hollow Voice",
        "core": "waves", "rings": "none", "particles": "none",
        "waveform": "bars", "spin": 1.0, "pulse": 0.6,
        "face": "voice",
        "blurb": "No orb, no head — a hollow: just the voice itself, "
                 "made visible as a band of light that breathes when "
                 "Jarvis is quiet and dances while he speaks.",
        "source": "Solo's direction 2027-01-01: 'it doesn't even have "
                  "to be an orb — it could just be a hollow, a voice "
                  "that speaks, that's Hololucent just like the other "
                  "UI designs.' ElevenLabs' UI visuals replace the "
                  "avatar with a live waveform or bar visualizer; "
                  "slaviboy/SiriAnimation's horizontal band is a "
                  "flowing ribbon of light with a bright centre. "
                  "Ideas only, original drawing.",
    },
    "reactor": {
        "label": "Reactor Rings",
        "core": "solid", "rings": "reactor", "particles": "halo",
        "waveform": "none", "spin": 1.15, "pulse": 0.55,
        "face": "orb",
        "blurb": "Tony's Jarvis, as an orb: concentric segmented "
                 "rings and rotating dial arcs around a bright "
                 "reactor core, a fine tick dial outside them, every "
                 "ring turning at its own speed — the film's "
                 "arc-reactor instrument, drawn fresh.",
        "source": "Solo's direction 2027-01-01: 'add a version that "
                  "looks like Tony's Jarvis.' The Iron Man films' "
                  "J.A.R.V.I.S. interface — cyan-blue translucent "
                  "hologram, segmented rings and dial arcs around a "
                  "glowing core — is the design inspiration only: "
                  "the palette, the ring parameters and every line "
                  "of drawing code are original to this project. "
                  "No Marvel assets, logos or artwork. Pairs with "
                  "the Stark Reactor colour style.",
    },
    "bearface": {
        "label": "Lilbear Hologram",
        "core": "solid", "rings": "none", "particles": "halo",
        "waveform": "none", "spin": 1.0, "pulse": 0.5,
        "face": "bear",
        "blurb": "The little bear herself: Solo's holographic bear — "
                 "round ears, red-and-black dreads, glasses and hoops, "
                 "drawn in light over her projector base. The Bear "
                 "UI's own face, and the face of the Bear Red/Black "
                 "default look.",
        "source": "Solo's direction 2027-01-02: the holographic bear "
                  "picture she shared 2027-01-01 (red-and-black bear, "
                  "dreads in a ponytail, glasses, hoops, scan-line "
                  "hologram on a projector base) 'must be IN Jarvis, "
                  "in the Bear UI — the little bear UI.' Drawn fresh "
                  "in the app's own renderer from that reference; "
                  "original drawing code, no copied artwork.",
    },
    "eye": {
        "label": "Hitachi Eye",
        "core": "rings", "rings": "none", "particles": "halo",
        "waveform": "none", "spin": 0.9, "pulse": 0.6,
        "face": "eye",
        "blurb": "Hitachi's own eye: a red-and-black holographic eye "
                 "— almond outline in light, an iris of concentric "
                 "HUD rings, a glowing orb for a pupil, light-ray "
                 "lashes — watching from over its projector base. "
                 "It follows your pointer and blinks.",
        "source": "Solo's direction 2027-01-02: 'make our own eye "
                  "shaped character that Jarvises use' — her approved "
                  "design (red/black holographic eye, ring iris, "
                  "orb-core pupil, ray lashes, projector base) drawn "
                  "fresh in the app's own renderer. An original "
                  "design: no tomoe or anime-eye symbols, no "
                  "character art, nothing copied.",
    },
}

HOLOGRAM_ORDER = ["orb", "bearface", "classic", "orbgyro", "gyroscope",
                  "orbparticle", "particle", "orbgalaxy", "galaxy",
                  "orbwave", "waveform", "orbglyph", "glyph",
                  "orbglobe", "globe", "orbsaturn", "orbface",
                  "orbhead", "holohead", "holorings", "holowaves",
                  "holovoice", "reactor", "eye"]
# The default face of the Bear Red/Black default look is the little
# bear herself (Solo, 2027-01-02). The Original Jarvis Orb stays a
# first-class switchable face, first in the picker after the bear.
DEFAULT_HOLOGRAM = "bearface"

# Which gender of head the Orb Head face draws for each persona —
# it follows the persona's VOICE, as Solo directed ("woman if the
# voice is a woman, male if it looks like a male head"). Grounded in
# the repo's own voice data: voice.py prefers a feminine system voice
# for lilbear by name; personas.py and docs/PERSONAS.md use "his" for
# Ultron and Gecko, "she/her" for Jocasta, Sage and Lilbear; the app
# calls Jarvis "he"; the rest follow the persona's established
# identity in docs/PERSONAS.md (FRIDAY, EDITH, Karen, Veronica, Agata,
# Ada, Maya, Nona, Wren and Oracle are women; Vision, Heimdall and
# Forge are men). Blip, a drone companion with no gendered voice in
# any source, is deliberately unlisted: the renderer's fallback
# (the app's picked voice style, else Jarvis's own "man") decides.
PERSONA_VOICE_GENDERS = {
    "jarvis": "man", "ultron": "man", "friday": "woman",
    "jocasta": "woman", "lilbear": "woman",
    "edith": "woman", "vision": "man", "karen": "woman",
    "oracle": "woman", "gecko": "man", "veronica": "woman",
    "forge": "man", "heimdall": "man", "agata": "woman",
    "wren": "woman", "sage": "woman", "nona": "woman",
    "ada": "woman", "maya": "woman", "stark": "man",
}

# Which hologram each persona wears (colour map PERSONA_STYLES,
# design map PERSONA_DESIGNS).
PERSONA_HOLOGRAMS = {
    "jarvis": "classic",
    "ultron": "gyroscope",
    "friday": "particle",
    "jocasta": "galaxy",
    # Lilbear wears her own face now (2027-01-02): the holographic
    # bear Solo put into the Bear UI.
    "lilbear": "bearface",
    # The found roster: each persona's declared hologram from its JSON file.
    "edith": "glyph",
    "vision": "globe",
    "karen": "waveform",
    "oracle": "gyroscope",
    "gecko": "classic",
    "veronica": "waveform",
    "forge": "gyroscope",
    "heimdall": "globe",
    "agata": "particle",
    # Research personas (2026-12-31): their declared holograms.
    "wren": "waveform",
    "sage": "classic",
    "nona": "particle",
    # Blip (2027-01-01): the drone companion's declared hologram.
    "blip": "particle",
    # Ada & Maya (2027-01-01, persona sweep): declared holograms.
    "ada": "waveform",
    "maya": "waveform",
    # Stark (2027-01-01, Solo's ask): the inventor's face is the
    # Reactor Rings — his style's own face.
    "stark": "reactor",
    # Hitachi (2027-01-02, Solo's ask): the day-keeper's face is its
    # own eye — the original eye character Solo approved.
    "hitachi": "eye",
    # Sasuke (2027-01-02, Solo's ask): the anime game maker wears
    # the Galaxy Orb — his declared hologram in his JSON file.
    "sasuke": "orbgalaxy",
}

_HOLOGRAM_ALIASES = {
    "classic orb": "classic",
    "gyroscope rings": "gyroscope", "gyroscope": "gyroscope",
    "gyro rings": "gyroscope", "gyro": "gyroscope",
    "particle sphere": "particle", "particles": "particle",
    "galaxy core": "galaxy", "galaxy hologram": "galaxy",
    "waveform ring": "waveform",
    "glyph halo": "glyph", "glyph ring": "glyph", "glyphs": "glyph",
    "wireframe globe": "globe", "globe": "globe",
    "wireframe": "globe",
    # The orb family (2027-01-01): every orb answers to its own name.
    "original jarvis orb": "orb", "original orb": "orb",
    "jarvis orb": "orb",
    "gyro orb": "orbgyro", "gyroscope orb": "orbgyro",
    "particle orb": "orbparticle",
    "galaxy orb": "orbgalaxy",
    "voice orb": "orbwave", "voice ring orb": "orbwave",
    "glyph orb": "orbglyph",
    "globe orb": "orbglobe", "wireframe orb": "orbglobe",
    "saturn orb": "orbsaturn", "saturn": "orbsaturn",
    "orb face": "orbface", "face orb": "orbface",
    "orb head": "orbhead", "head orb": "orbhead",
    "3d model head": "orbhead", "model head": "orbhead",
    "3d head": "orbhead",
    "hololucent head": "holohead", "translucent head": "holohead",
    "hololucent rings": "holorings",
    "hololucent waves": "holowaves",
    "hollow voice": "holovoice", "voice only": "holovoice",
    "just the voice": "holovoice",
    # The reactor face (2027-01-01): Tony's Jarvis as an orb face.
    "reactor rings": "reactor", "reactor ring": "reactor",
    "stark reactor rings": "reactor",
    # The little bear's own face (2027-01-02): Solo's holographic bear.
    "lilbear hologram": "bearface", "lilbear": "bearface",
    "little bear": "bearface", "bear face": "bearface",
    "bear hologram": "bearface",
    # Hitachi's eye (2027-01-02): the day-keeper's signature face.
    "hitachi eye": "eye", "watching eye": "eye", "the eye": "eye",
}
_HOLOGRAM_ALIAS_KEYS = sorted(_HOLOGRAM_ALIASES, key=len, reverse=True)
# Hologram names distinctive enough to claim a "use ..." sentence
# without the word "hologram". Bare "galaxy"/"classic" are NOT here:
# "galaxy" is a design name and "classic" a colour name, so those two
# holograms are only claimed when "hologram" is said ("use galaxy
# hologram", "use classic orb").
_DISTINCTIVE_HOLOGRAM_ALIASES = (
    "classic orb", "gyroscope rings", "gyroscope", "gyro rings", "gyro",
    "particle sphere", "particles", "galaxy core", "waveform ring",
    "glyph halo", "glyph ring", "glyphs", "wireframe globe", "globe",
    "wireframe",
    "original jarvis orb", "original orb", "jarvis orb", "gyro orb",
    "gyroscope orb", "particle orb", "galaxy orb", "voice orb",
    "voice ring orb", "glyph orb", "globe orb", "wireframe orb",
    "saturn orb", "saturn", "orb face", "face orb",
    "orb head", "head orb",
    "hololucent head", "translucent head", "hololucent rings",
    "hololucent waves", "hollow voice",
    "reactor rings", "stark reactor rings",
)

# Friendly words Solo might say -> style id. Longest phrases first so
# "red and black" wins over "red".
_ALIASES = {
    "bear red black": "bear", "red and black": "bear", "bear": "bear",
    "classic cyan": "classic", "classic blue": "classic", "classic": "classic",
    "cyan": "classic", "blue": "classic", "hologram blue": "classic",
    "crimson": "crimson", "ultron": "crimson", "blood red": "crimson",
    "dark red": "crimson",
    "magenta pulse": "magenta", "magenta": "magenta", "hot pink": "magenta",
    "pink": "magenta",
    "cobalt deep": "cobalt", "cobalt": "cobalt", "deep blue": "cobalt",
    "solar flare": "solar", "solar": "solar", "orange": "solar",
    "glacier": "glacier", "ice blue": "glacier", "frost": "glacier",
    "ember": "ember", "orange and black": "ember", "ember orange": "ember",
    "royal": "royal", "royal purple": "royal", "purple and black": "royal",
    "gilded": "gilded", "gilded gold": "gilded", "gold and black": "gilded",
    "silver": "silver", "silver and black": "silver", "chrome": "silver",
    "blue and gold": "bluegold", "blue gold": "bluegold",
    "rose": "rose", "rose and black": "rose",
    "teal and gold": "tealgold", "teal gold": "tealgold",
    "aurora": "aurora", "northern lights": "aurora",
    "peacock": "peacock",
    # Stark Reactor (2027-01-01): Tony's Jarvis colour. The long
    # phrases ride first so "reactor blue" never lands on Classic
    # Cyan's bare "blue"; bare "stark" and the label fragment in
    # STYLES resolve the rest. handle_command strips apostrophes,
    # so the spoken "tony's" arrives as "tony s" — both are listed.
    "stark reactor": "stark", "tony jarvis": "stark",
    "tony's jarvis": "stark", "tony s jarvis": "stark",
    "tonys jarvis": "stark", "tony stark": "stark",
    "reactor blue": "stark", "stark": "stark",
    "gold": "gold", "amber": "gold", "warm": "gold", "friday": "gold",
    "emerald": "emerald", "green": "emerald", "teal": "emerald",
    "violet": "violet", "purple": "violet", "jocasta": "violet",
    "mono": "mono", "minimal": "mono", "black and white": "mono",
    "monochrome": "mono", "grey": "mono", "gray": "mono",
}
_ALIAS_KEYS = sorted(_ALIASES, key=len, reverse=True)

_PERSONA_NAMES = ("jarvis", "ultron", "friday", "jocasta", "lilbear")


def resolve_style(name):
    """A style id from an id, label fragment or friendly alias. None if unknown."""
    key = re.sub(r"\s+", " ", str(name or "").strip().lower())
    if not key:
        return None
    if key in STYLES:
        return key
    if key in _ALIASES:
        return _ALIASES[key]
    for alias in _ALIAS_KEYS:
        if alias in key:
            return _ALIASES[alias]
    for sid, style in STYLES.items():
        if key in style["label"].lower():
            return sid
    return None


def resolve_design(name):
    """A design id from an id, label fragment or friendly alias. None if unknown."""
    key = re.sub(r"\s+", " ", str(name or "").strip().lower())
    if not key:
        return None
    if key in DESIGNS:
        return key
    if key in _DESIGN_ALIASES:
        return _DESIGN_ALIASES[key]
    for alias in _DESIGN_ALIAS_KEYS:
        if alias in key:
            return _DESIGN_ALIASES[alias]
    for did, design in DESIGNS.items():
        if key in design["label"].lower():
            return did
    return None


def resolve_hologram(name):
    """A hologram id from an id, label fragment or friendly alias. None if unknown."""
    key = re.sub(r"\s+", " ", str(name or "").strip().lower())
    if not key:
        return None
    if key in HOLOGRAMS:
        return key
    if key in _HOLOGRAM_ALIASES:
        return _HOLOGRAM_ALIASES[key]
    for alias in _HOLOGRAM_ALIAS_KEYS:
        if alias in key:
            return _HOLOGRAM_ALIASES[alias]
    for hid, hologram in HOLOGRAMS.items():
        if key in hologram["label"].lower():
            return hid
    return None


def resolve_persona(name):
    """A persona id from a name/alias. None if unknown."""
    key = str(name or "").strip().lower()
    if key in _PERSONA_NAMES:
        return key
    if key in ("lil bear", "bear"):
        return "lilbear"
    # The full roster resolves by id too (2027-01-02): every persona
    # is built in, so every persona in the look maps must be
    # reachable here — Hitachi and Sasuke included, not just the
    # first five.
    if key in PERSONA_HOLOGRAMS:
        return key
    return None


# ----------------------------------------------------------------------- state

def state_path():
    override = (os.environ.get("JARVIS_UI_STYLE_STATE") or "").strip()
    if override:
        return Path(override)
    return Path.home() / ".jarvis" / "ui_style.json"


def _default_state():
    return {
        "mode": "persona",          # persona | manual | auto
        "style": DEFAULT_STYLE,     # last applied style
        "persona": "jarvis",        # last persona seen
        "persona_styles": {},       # per-persona overrides {persona: style}
        "day_style": "classic",
        "night_style": "bear",
        "design": DEFAULT_DESIGN,   # last applied design
        "design_manual": False,     # Solo pinned a design herself
        "persona_designs": {},      # per-persona overrides {persona: design}
        "hologram": DEFAULT_HOLOGRAM,  # last applied hologram
        "hologram_manual": False,   # Solo pinned a hologram herself
        "persona_holograms": {},    # per-persona overrides {persona: hologram}
    }


def _load_state():
    state = _default_state()
    try:
        raw = json.loads(state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return state
    if isinstance(raw, dict):
        for key in state:
            if key in raw:
                state[key] = raw[key]
    if state["mode"] not in ("persona", "manual", "auto"):
        state["mode"] = "persona"
    if state["style"] not in STYLES:
        state["style"] = DEFAULT_STYLE
    if not isinstance(state["persona_styles"], dict):
        state["persona_styles"] = {}
    state["persona_styles"] = {
        p: s for p, s in state["persona_styles"].items() if s in STYLES}
    for key in ("day_style", "night_style"):
        if state[key] not in STYLES:
            state[key] = _default_state()[key]
    if state["design"] not in DESIGNS:
        state["design"] = DEFAULT_DESIGN
    state["design_manual"] = bool(state["design_manual"])
    if not isinstance(state["persona_designs"], dict):
        state["persona_designs"] = {}
    state["persona_designs"] = {
        p: d for p, d in state["persona_designs"].items() if d in DESIGNS}
    if state["hologram"] not in HOLOGRAMS:
        state["hologram"] = DEFAULT_HOLOGRAM
    state["hologram_manual"] = bool(state["hologram_manual"])
    if not isinstance(state["persona_holograms"], dict):
        state["persona_holograms"] = {}
    state["persona_holograms"] = {
        p: h for p, h in state["persona_holograms"].items() if h in HOLOGRAMS}
    return state


def _save_state(state):
    try:
        path = state_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
        tmp.replace(path)
        return True
    except OSError:
        return False


# ------------------------------------------------------------------- personas

def _persona_state_path():
    override = (os.environ.get("JARVIS_PERSONA_STATE") or "").strip()
    if override:
        return Path(override)
    return Path.home() / ".jarvis" / "persona_state.json"


def active_persona():
    """The persona Jarvis is currently wearing, best effort.

    Reads the personas module's own state file (PR #42) when it exists;
    falls back to the last persona this module saw, then "jarvis".
    Never raises.
    """
    try:
        raw = json.loads(_persona_state_path().read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            for key in ("persona", "active_persona", "active", "current", "id"):
                value = raw.get(key)
                if isinstance(value, str) and resolve_persona(value):
                    return resolve_persona(value)
    except (OSError, ValueError):
        pass
    with _LOCK:
        return _load_state()["persona"]


def style_for_persona(persona, state=None):
    """The style a persona wears: Solo's override first, then the map."""
    pid = resolve_persona(persona) or "jarvis"
    state = state if state is not None else _load_state()
    override = state["persona_styles"].get(pid)
    if override in STYLES:
        return override
    return PERSONA_STYLES.get(pid, DEFAULT_STYLE)


def design_for_persona(persona, state=None):
    """The design a persona wears: Solo's override first, then the map."""
    pid = resolve_persona(persona) or "jarvis"
    state = state if state is not None else _load_state()
    override = state["persona_designs"].get(pid)
    if override in DESIGNS:
        return override
    return PERSONA_DESIGNS.get(pid, DEFAULT_DESIGN)


def hologram_for_persona(persona, state=None):
    """The hologram a persona wears: Solo's override first, then the map."""
    pid = resolve_persona(persona) or "jarvis"
    state = state if state is not None else _load_state()
    override = state["persona_holograms"].get(pid)
    if override in HOLOGRAMS:
        return override
    return PERSONA_HOLOGRAMS.get(pid, DEFAULT_HOLOGRAM)


# ------------------------------------------------------------------ choosing

def current_style(now=None):
    """The style in effect right now, honouring the state's mode."""
    with _LOCK:
        state = _load_state()
        if state["mode"] == "auto":
            hour = (now or datetime.now()).hour
            return state["day_style"] if DAY_START_HOUR <= hour < DAY_END_HOUR \
                else state["night_style"]
        return state["style"]


def current():
    """Full picture: style + design, mode, persona, persona's own look."""
    with _LOCK:
        state = _load_state()
        sid = current_style()
        persona = active_persona()
        return {
            "style": sid,
            "label": STYLES[sid]["label"],
            "mode": state["mode"],
            "persona": persona,
            "persona_style": style_for_persona(persona, state),
            "design": state["design"],
            "design_label": DESIGNS[state["design"]]["label"],
            "persona_design": design_for_persona(persona, state),
            "hologram": state["hologram"],
            "hologram_label": HOLOGRAMS[state["hologram"]]["label"],
            "persona_hologram": hologram_for_persona(persona, state),
        }


def _describe(sid, state):
    label = STYLES[sid]["label"]
    design_label = DESIGNS[state["design"]]["label"]
    hologram_label = HOLOGRAMS[state["hologram"]]["label"]
    if state["mode"] == "manual":
        why = "you picked it yourself, so it stays until you say 'follow my persona'"
    elif state["mode"] == "auto":
        why = "it follows the time of day (day 7am-7pm, night otherwise)"
    else:
        why = f"it follows your persona ({state['persona']} wears it)"
    return (f"Interface style: {label}, in the {design_label} design, "
            f"with the {hologram_label} hologram. {why.capitalize()}.")


# ------------------------------------------------------------------- designs

def current_design():
    """The design in effect right now (designs have no day/night mode)."""
    with _LOCK:
        return _load_state()["design"]


def current_design_profile():
    """The full design profile dict for the design in effect."""
    return DESIGNS[current_design()]


def set_design(name, *, manual=True):
    """Apply a design by id/alias. Returns the design dict, or None.

    A design Solo asks for by name pins (design_manual) until she says
    "follow my persona" — the same rule colours follow.
    """
    did = resolve_design(name)
    if did is None:
        return None
    with _LOCK:
        state = _load_state()
        state["design"] = did
        if manual:
            state["design_manual"] = True
        _save_state(state)
    write_web_styles()
    return DESIGNS[did]


def set_persona_design(persona, design):
    """Remember a different design for one persona. Returns design id or None."""
    pid = resolve_persona(persona)
    did = resolve_design(design)
    if pid is None or did is None:
        return None
    with _LOCK:
        state = _load_state()
        state["persona_designs"][pid] = did
        if (state["mode"] == "persona" and not state["design_manual"]
                and state["persona"] == pid):
            state["design"] = did
        _save_state(state)
    write_web_styles()
    return did


# ------------------------------------------------------------------ holograms

def current_hologram():
    """The hologram in effect right now (holograms have no day/night mode)."""
    with _LOCK:
        return _load_state()["hologram"]


def current_hologram_profile():
    """The full hologram profile dict for the hologram in effect."""
    return HOLOGRAMS[current_hologram()]


def set_hologram(name, *, manual=True):
    """Apply a hologram by id/alias. Returns the hologram dict, or None.

    A hologram Solo asks for by name pins (hologram_manual) until she
    says "follow my persona" — the same rule colours and designs follow.
    """
    hid = resolve_hologram(name)
    if hid is None:
        return None
    with _LOCK:
        state = _load_state()
        state["hologram"] = hid
        if manual:
            state["hologram_manual"] = True
        _save_state(state)
    write_web_styles()
    return HOLOGRAMS[hid]


def set_persona_hologram(persona, hologram):
    """Remember a different hologram for one persona. Returns hologram id or None."""
    pid = resolve_persona(persona)
    hid = resolve_hologram(hologram)
    if pid is None or hid is None:
        return None
    with _LOCK:
        state = _load_state()
        state["persona_holograms"][pid] = hid
        if (state["mode"] == "persona" and not state["hologram_manual"]
                and state["persona"] == pid):
            state["hologram"] = hid
        _save_state(state)
    write_web_styles()
    return hid


def set_style(name, *, manual=True):
    """Apply a style by id/alias. Returns the style dict, or None if unknown.

    A style Solo asks for by name pins the look (mode "manual") until
    she asks to follow her persona again. Internal callers (the GUI's
    theme button) pass manual=True too — a click is a choice.
    """
    sid = resolve_style(name)
    if sid is None:
        return None
    with _LOCK:
        state = _load_state()
        state["style"] = sid
        if manual:
            state["mode"] = "manual"
        _save_state(state)
    write_web_styles()
    return STYLES[sid]


def record_external_choice(name):
    """Record a style chosen somewhere else (the GUI theme button)."""
    return set_style(name, manual=True)


def follow_persona():
    """Mode back to persona-linked; applies the active persona's look now.

    Applies the persona's colour style, its design AND its hologram,
    and clears any design or hologram Solo pinned by hand.
    """
    with _LOCK:
        state = _load_state()
        state["mode"] = "persona"
        state["persona"] = active_persona()
        state["style"] = style_for_persona(state["persona"], state)
        state["design_manual"] = False
        state["design"] = design_for_persona(state["persona"], state)
        state["hologram_manual"] = False
        state["hologram"] = hologram_for_persona(state["persona"], state)
        _save_state(state)
        sid = state["style"]
    write_web_styles()
    return STYLES[sid]


def follow_time(day=None, night=None):
    """Auto day/night mode. Optional new day/night styles by name/alias."""
    with _LOCK:
        state = _load_state()
        state["mode"] = "auto"
        if day is not None:
            sid = resolve_style(day)
            if sid is None:
                return None
            state["day_style"] = sid
        if night is not None:
            sid = resolve_style(night)
            if sid is None:
                return None
            state["night_style"] = sid
        _save_state(state)
    write_web_styles()
    return STYLES[current_style()]


def on_persona_changed(persona):
    """Hook for persona switchers: record the persona, re-skin if linked.

    Returns the newly applied style id, or None when the mode is manual
    or auto (a persona switch never overrides Solo's own pinned style).
    """
    pid = resolve_persona(persona)
    if pid is None:
        return None
    applied = None
    with _LOCK:
        state = _load_state()
        state["persona"] = pid
        if state["mode"] == "persona":
            state["style"] = style_for_persona(pid, state)
            applied = state["style"]
            if not state["design_manual"]:
                state["design"] = design_for_persona(pid, state)
            if not state["hologram_manual"]:
                state["hologram"] = hologram_for_persona(pid, state)
        _save_state(state)
    if applied:
        write_web_styles()
    return applied


def sync_from_persona_state():
    """Apply the persona link if the personas module switched without us.

    Returns the applied style id when a persona change was picked up,
    else None. Cheap and safe to call on startup or before answering
    "what style is this".
    """
    persona = active_persona()
    with _LOCK:
        seen = _load_state()["persona"]
    if persona != seen:
        return on_persona_changed(persona)
    return None


def set_persona_style(persona, style):
    """Remember a different style for one persona. Returns style id or None."""
    pid = resolve_persona(persona)
    sid = resolve_style(style)
    if pid is None or sid is None:
        return None
    with _LOCK:
        state = _load_state()
        state["persona_styles"][pid] = sid
        if state["mode"] == "persona" and state["persona"] == pid:
            state["style"] = sid
        _save_state(state)
    write_web_styles()
    return sid


# ------------------------------------------------------------------ web export

def web_payload():
    """The registry as the hologram page consumes it (JSON-safe)."""
    styles = {}
    for sid in STYLE_ORDER:
        style = STYLES[sid]
        orb = {}
        for mode in _ORB_MODES:
            entry = style["orb"][mode]
            web_mode = "ready" if mode == "calm" else mode
            orb[web_mode] = [entry["core"], entry["mid"], entry["deep"], entry["glow"]]
        styles[sid] = {
            "label": style["label"], "glow": style["glow"],
            "css": dict(style["css"]), "orb": orb,
        }
    designs = {}
    for did in DESIGN_ORDER:
        design = DESIGNS[did]
        designs[did] = {
            "label": design["label"], "blurb": design["blurb"],
            "corners": design["corners"], "edge": design["edge"],
            "button": design["button"], "ring": design["orb_ring"],
            "background": design["background"], "motion": design["motion"],
            "motion_speed": design["motion_speed"],
            "font_display": design["font_display"],
            "font_body": design["font_body"],
            "css": dict(design["css"]),
        }
    holograms = {}
    for hid in HOLOGRAM_ORDER:
        hologram = HOLOGRAMS[hid]
        holograms[hid] = {
            "label": hologram["label"], "blurb": hologram["blurb"],
            "core": hologram["core"], "rings": hologram["rings"],
            "particles": hologram["particles"],
            "waveform": hologram["waveform"],
            "spin": hologram["spin"], "pulse": hologram["pulse"],
            # What the app page's stage draws: "orb" / "hybrid" faces
            # are drawn as orbs; the first seven entries predate the
            # field and are the head faces.
            "face": hologram.get("face", "head"),
        }
    with _LOCK:
        state = _load_state()
    persona_styles = {pid: style_for_persona(pid, state) for pid in _PERSONA_NAMES}
    persona_designs = {pid: design_for_persona(pid, state) for pid in _PERSONA_NAMES}
    persona_holograms = {pid: hologram_for_persona(pid, state)
                         for pid in _PERSONA_NAMES}
    persona_voice_genders = {pid: PERSONA_VOICE_GENDERS[pid]
                             for pid in PERSONA_HOLOGRAMS
                             if pid in PERSONA_VOICE_GENDERS}
    return {
        "styles": styles,
        "order": list(STYLE_ORDER),
        "personaStyles": persona_styles,
        "designs": designs,
        "designOrder": list(DESIGN_ORDER),
        "personaDesigns": persona_designs,
        "holograms": holograms,
        "hologramOrder": list(HOLOGRAM_ORDER),
        "personaHolograms": persona_holograms,
        "personaVoiceGenders": persona_voice_genders,
        "state": {"mode": state["mode"], "style": current_style(),
                  "persona": state["persona"], "design": state["design"],
                  "hologram": state["hologram"]},
    }


def write_web_styles(path=None):
    """Regenerate web/ui_styles.js so the hologram page matches. Never fatal."""
    try:
        target = Path(path) if path else Path(__file__).resolve().parent / "web" / "ui_styles.js"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            "/* Generated by ui_styles.py — the single style registry.\n"
            "   Do not edit by hand; change styles in ui_styles.py. */\n"
            "window.JARVIS_UI_STYLES = " + json.dumps(web_payload(), indent=2) + ";\n",
            encoding="utf-8")
        return True
    except OSError:
        return False


# --------------------------------------------------------------- voice phrases

def handle_command(text):
    """Deterministic style phrases for quick_commands. Reply or None.

    Works with no model reachable, like the persona switch phrases.
    Deliberately ignores "voice style ..." — that is voice.py's turf.
    """
    t = " " + re.sub(r"[^a-z0-9 ]", " ", str(text or "").lower()).strip() + " "
    t = re.sub(r"\s+", " ", t)
    if " voice style " in t or " voice styles " in t:
        return None
    with _LOCK:
        state = _load_state()

    if any(p in t for p in (" follow my persona ", " follow the persona ",
                            " match my persona ", " style follow persona ",
                            " follow persona ")):
        style = follow_persona()
        now = current()
        return (f"Style now follows your persona — {now['persona']} "
                f"is wearing {style['label']}, in the "
                f"{now['design_label']} design, with the "
                f"{now['hologram_label']} hologram.")
    if any(p in t for p in (" auto style ", " style by time ", " day night style ",
                            " automatic style ")):
        style = follow_time()
        return (f"Style now follows the time of day. Right now that is "
                f"{style['label']}.")
    if any(p in t for p in (" what style ", " which style ", " current style ",
                            " what is the style ", " what look ", " which look ")):
        sync_from_persona_state()
        return _describe(current_style(), _load_state())
    if any(p in t for p in (" list styles ", " what styles ", " show styles ",
                            " style list ")):
        names = ", ".join(STYLES[sid]["label"] for sid in STYLE_ORDER)
        return f"Styles: {names}. Say 'use' and a name, like 'use crimson style'."
    if any(p in t for p in (" what design ", " which design ",
                            " current design ", " what is the design ")):
        design = DESIGNS[current_design()]
        return f"Design: {design['label']} — {design['blurb']}"
    if any(p in t for p in (" list designs ", " what designs ",
                            " show designs ", " design list ")):
        names = ", ".join(DESIGNS[d]["label"] for d in DESIGN_ORDER)
        return (f"Designs: {names}. Say 'use' and a name with 'design', "
                f"like 'use angular tech design'.")
    if any(p in t for p in (" what hologram ", " which hologram ",
                            " current hologram ", " what is the hologram ")):
        hologram = HOLOGRAMS[current_hologram()]
        return f"Hologram: {hologram['label']} — {hologram['blurb']}"
    if any(p in t for p in (" list holograms ", " what holograms ",
                            " show holograms ", " hologram list ")):
        names = ", ".join(HOLOGRAMS[h]["label"] for h in HOLOGRAM_ORDER)
        return (f"Holograms: {names}. Say 'use' and a name with "
                f"'hologram', like 'use galaxy hologram'.")
    if " hologram " in t:
        # A hologram was named outright ("use galaxy hologram"). Only a
        # resolved hologram alias acts — "hologram blue style" names no
        # hologram alias and falls through to the colour phrases, and
        # "classic hologram" stays with the design of that name.
        for alias in _HOLOGRAM_ALIAS_KEYS:
            if f" {alias} " in t or t.strip().startswith(alias):
                found = set_hologram(alias)
                if found is None:
                    return None
                return (f"Hologram set to {found['label']}. It stays until "
                        f"you say 'follow my persona'.")
    if " design " in t:
        # A design was named outright ("use galaxy design"). Only a
        # resolved design alias acts — "design a food level" and other
        # design-a-thing commands have no alias and fall through.
        for alias in _DESIGN_ALIAS_KEYS:
            if f" {alias} " in t or t.strip().startswith(alias):
                found = set_design(alias)
                if found is None:
                    return None
                return (f"Design set to {found['label']}. It stays until "
                        f"you say 'follow my persona'.")
    if t.strip().split(" ", 1)[0] in ("use", "set", "switch", "pick", "choose"):
        # Hologram names are distinctive enough to claim a bare command
        # ("use particle sphere") with no trigger word at all — no
        # colour or design shares these names.
        for alias in _DISTINCTIVE_HOLOGRAM_ALIASES:
            if f" {alias} " in t:
                found = set_hologram(alias)
                if found is None:
                    return None
                return (f"Hologram set to {found['label']}. It stays until "
                        f"you say 'follow my persona'.")
    if " style " in t or " theme " in t or " look " in t:
        # Distinctive hologram names claim these sentences first ("use
        # particle sphere look"); they collide with no colour or design
        # name. Bare "galaxy"/"classic" are not hologram claims here.
        for alias in _DISTINCTIVE_HOLOGRAM_ALIASES:
            if f" {alias} " in t or t.strip().startswith(alias):
                found = set_hologram(alias)
                if found is None:
                    return None
                return (f"Hologram set to {found['label']}. It stays until "
                        f"you say 'follow my persona'.")
        # Distinctive design names claim these sentences first ("use
        # galaxy style"); bare "hologram"/"soft" do not, so colour
        # phrases like "hologram blue style" still set a colour.
        for alias in _DISTINCTIVE_DESIGN_ALIASES:
            if f" {alias} " in t or t.strip().startswith(alias):
                found = set_design(alias)
                if found is None:
                    return None
                return (f"Design set to {found['label']}. It stays until "
                        f"you say 'follow my persona'.")
        # A style was mentioned with a style/theme/look word: treat the
        # friendliest alias in the sentence as the request.
        for alias in _ALIAS_KEYS:
            if f" {alias} " in t or t.strip().startswith(alias):
                if set_style(alias) is None:
                    return None
                sid = _ALIASES[alias]
                return f"Style set to {STYLES[sid]['label']}. It stays until you say 'follow my persona'."
    return None


# ----------------------------------------------------------------------- tools

def _tool_set(style=""):
    """Set the interface style (orb + HUD colours), or cycle to the next one."""
    if not str(style).strip():
        order = STYLE_ORDER
        sid = order[(order.index(current_style()) + 1) % len(order)]
        set_style(sid)
        return f"Style cycled to {STYLES[sid]['label']}."
    found = set_style(style)
    if found is None:
        names = ", ".join(STYLES[s]["label"] for s in STYLE_ORDER)
        return f"I don't know a style called '{style}'. Styles: {names}."
    return (f"Interface style set to {found['label']}. It stays pinned "
            f"until you say 'follow my persona'.")


def _tool_current():
    """Say which UI style is active and why (persona, pinned, or day/night)."""
    sync_from_persona_state()
    return _describe(current_style(), _load_state())


def _tool_list():
    """List every UI style and design, and which persona wears which."""
    lines = ["UI styles:"]
    for sid in STYLE_ORDER:
        wearers = [p for p in _PERSONA_NAMES if style_for_persona(p) == sid]
        who = f" — worn by {', '.join(wearers)}" if wearers else ""
        lines.append(f"- {STYLES[sid]['label']} ({sid}): {STYLES[sid]['blurb']}{who}")
    lines.append("")
    lines.append("UI designs (the shape — they combine with every colour):")
    for did in DESIGN_ORDER:
        wearers = [p for p in _PERSONA_NAMES if design_for_persona(p) == did]
        who = f" — worn by {', '.join(wearers)}" if wearers else ""
        lines.append(f"- {DESIGNS[did]['label']} ({did}): {DESIGNS[did]['blurb']}{who}")
    lines.append(f"Current design: {DESIGNS[current_design()]['label']}.")
    lines.append("")
    lines.append("UI holograms (what the orb is built from — they combine "
                 "with every colour and design):")
    for hid in HOLOGRAM_ORDER:
        wearers = [p for p in _PERSONA_NAMES if hologram_for_persona(p) == hid]
        who = f" — worn by {', '.join(wearers)}" if wearers else ""
        lines.append(f"- {HOLOGRAMS[hid]['label']} ({hid}): "
                     f"{HOLOGRAMS[hid]['blurb']}{who}")
    lines.append(f"Current hologram: {HOLOGRAMS[current_hologram()]['label']}.")
    return "\n".join(lines)


def _tool_design_set(design=""):
    """Set the interface design (corners, type, orb rings, motion), or cycle it."""
    if not str(design).strip():
        order = DESIGN_ORDER
        did = order[(order.index(current_design()) + 1) % len(order)]
        set_design(did)
        return f"Design cycled to {DESIGNS[did]['label']}."
    found = set_design(design)
    if found is None:
        names = ", ".join(DESIGNS[d]["label"] for d in DESIGN_ORDER)
        return f"I don't know a design called '{design}'. Designs: {names}."
    return (f"Interface design set to {found['label']}. It stays pinned "
            f"until you say 'follow my persona'.")


def _tool_design_for_persona(persona="", design=""):
    """Show or set the design one persona wears ('jarvis', 'ultron', 'friday', 'jocasta', 'lilbear')."""
    pid = resolve_persona(persona)
    if pid is None:
        return ("Name a persona: jarvis, ultron, friday, jocasta or lilbear. "
                f"Right now: " + ", ".join(
                    f"{p} wears the {DESIGNS[design_for_persona(p)]['label']} design"
                    for p in _PERSONA_NAMES) + ".")
    if not str(design).strip():
        return f"{pid.capitalize()} wears the {DESIGNS[design_for_persona(pid)]['label']} design."
    did = set_persona_design(pid, design)
    if did is None:
        return f"I don't know a design called '{design}'."
    return f"{pid.capitalize()} now wears the {DESIGNS[did]['label']} design."


def _tool_follow_persona():
    """Make the interface style follow the active persona again."""
    style = follow_persona()
    return (f"Style now follows your persona — {current()['persona']} "
            f"is wearing {style['label']}.")


def _tool_for_persona(persona="", style=""):
    """Show or set the style one persona wears ('jarvis', 'ultron', 'friday', 'jocasta', 'lilbear')."""
    pid = resolve_persona(persona)
    if pid is None:
        return ("Name a persona: jarvis, ultron, friday, jocasta or lilbear. "
                f"Right now: " + ", ".join(
                    f"{p} wears {STYLES[style_for_persona(p)]['label']}"
                    for p in _PERSONA_NAMES) + ".")
    if not str(style).strip():
        return f"{pid.capitalize()} wears {STYLES[style_for_persona(pid)]['label']}."
    sid = set_persona_style(pid, style)
    if sid is None:
        return f"I don't know a style called '{style}'."
    return f"{pid.capitalize()} now wears {STYLES[sid]['label']}."


def _tool_hologram_set(hologram=""):
    """Set the hologram (what the orb is built from), or cycle to the next one."""
    if not str(hologram).strip():
        order = HOLOGRAM_ORDER
        hid = order[(order.index(current_hologram()) + 1) % len(order)]
        set_hologram(hid)
        return f"Hologram cycled to {HOLOGRAMS[hid]['label']}."
    found = set_hologram(hologram)
    if found is None:
        names = ", ".join(HOLOGRAMS[h]["label"] for h in HOLOGRAM_ORDER)
        return f"I don't know a hologram called '{hologram}'. Holograms: {names}."
    return (f"Hologram set to {found['label']}. It stays pinned "
            f"until you say 'follow my persona'.")


def _tool_hologram_for_persona(persona="", hologram=""):
    """Show or set the hologram one persona wears ('jarvis', 'ultron', 'friday', 'jocasta', 'lilbear')."""
    pid = resolve_persona(persona)
    if pid is None:
        return ("Name a persona: jarvis, ultron, friday, jocasta or lilbear. "
                f"Right now: " + ", ".join(
                    f"{p} wears the {HOLOGRAMS[hologram_for_persona(p)]['label']} hologram"
                    for p in _PERSONA_NAMES) + ".")
    if not str(hologram).strip():
        return (f"{pid.capitalize()} wears the "
                f"{HOLOGRAMS[hologram_for_persona(pid)]['label']} hologram.")
    hid = set_persona_hologram(pid, hologram)
    if hid is None:
        return f"I don't know a hologram called '{hologram}'."
    return f"{pid.capitalize()} now wears the {HOLOGRAMS[hid]['label']} hologram."


TOOLS = {
    "ui_style_set": _tool_set,
    "ui_style_current": _tool_current,
    "ui_style_list": _tool_list,
    "ui_style_follow_persona": _tool_follow_persona,
    "ui_style_for_persona": _tool_for_persona,
    "ui_design_set": _tool_design_set,
    "ui_design_for_persona": _tool_design_for_persona,
    "ui_hologram_set": _tool_hologram_set,
    "ui_hologram_for_persona": _tool_hologram_for_persona,
}
