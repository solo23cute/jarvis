# Designer upgrade — picture first, then the level

Solo's complaint, in Solo's words: the level designer "is not really
designing the worlds as what they supposed to look like as you describe
them", and the designs were low quality on phones and computer. This upgrade
fixes the flow, not just the numbers.

## The new flow

1. **Describe it.** Solo says or types what the world looks like
   ("a snowy pine forest with a frozen pond").
2. **Picture first.** Jarvis makes a real concept picture of that world
   with the free Pollinations image service (`concept_art.py` — the same
   free, keyless provider family Jarvis already uses for chat text in
   `free_brain.py`, and the image service Clicker used). Jarvis reads the
   picture's dominant colours back out of the actual image file.
3. **Approve or redo.** Solo looks at the picture. "Redo the picture"
   makes another take with a new seed. *Nothing is built until Solo likes
   the picture.*
4. **Design from the picture.** `designer_upgrade.py` builds the level from
   the picture's spec: the extracted palette as real hex colours, the
   theme's scenery arranged in **three layers** (background, midground,
   foreground) with denser detail, for **phone and computer** targets. Both
   targets get the full layered look; the phone profile only caps how many
   detail pieces show at once so it stays smooth.
5. **Place the picture in the game.** `build_picture_game` copies the
   approved picture into the generated game as its title art (or backdrop),
   so the picture Solo approved is inside the game itself, and the design
   data (palette + layers) ships next to it as `design.json`.

Voice path: "design a picture level of …", "redo the picture",
"make a game from …" (quick_commands.py). Tool path: `concept_image`,
`design_picture_level`, `redo_concept_picture`, `build_picture_game`.

## Backwards compatible

`enrich_level` only **adds** fields (`palette_hex`, `art`, `layers`,
`target`, `design_source`) to the levels `level_designer.py` already made.
Every old field stays, the fairness check still runs, and old exports and
loaders keep working.

## 3D models — model_forge.py

Before: the only 3D in Jarvis was a flat-shaded raycast maze and the
MakeHuman people. Now `make_3d_model` forges small **multi-part** models —
a castle tower is a base, battlements, a roof, a door and a glowing window,
each part with its own material (colour + finish: matte, gloss, metal,
glow) — and exports standard **OBJ + MTL** files (plus a JSON spec) that
Blender, Godot or PolyForge can open. Recipes: tree, tower, house, rocket,
car, robot, mushroom, lamp. Colour words in the request recolour the main
parts ("a red castle tower").

## Idea to game — idea_to_game.py

`game_from_idea` takes a plain description — Solo's own idea, or the summary
of a Re-engineer-style blueprint — and drafts an **original** game: a fresh
name (checked so it shares no distinctive word with the source), mechanics
recombined from Jarvis's own mechanic library with a twist, an art
direction from Jarvis's own themes, original characters. `start_idea_game`
writes the design into a project and builds its first playable page.

**Ideas and inspiration only — never copies.** No other app's code, art,
music, levels or names are used, and the design says so in its own text.

## Honest limits

- Picture quality is whatever the **free** image service gives; it can be
  busy or slow, and its errors are reported in plain words (busy / offline /
  trouble), like the free chat brain. If no picture can be fetched, the
  designer falls back to a palette built from Solo's own colour words, so
  designing never fully blocks.
- Levels match the approved picture as **design data** — palette, zones,
  mood, layered scenery — not as pixel-perfect copies of the picture.
- Forged 3D models are clean, simple low-poly props, not photo-real
  sculptures.
- The concept picture is placed in the game as title art / backdrop. The
  in-game scenery is drawn from the design data, not from the picture's
  pixels.

## Tests

`tests/test_designer_upgrade.py` covers the pure logic (palette bucketing,
prompt/URL building, level enrichment keeping old fields, additive image
injection, multi-part model export, original-name checking). The jarvis
repo has **no test CI** (only the exe build workflow), so these tests were
**written but not executed** for this PR. Run them on a PC with:

    python -m pytest tests/test_designer_upgrade.py
