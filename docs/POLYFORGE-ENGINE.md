# The Jarvis Engine — PolyForge inside Jarvis

Solo's ask, 2026-12-25: put PolyForge inside Jarvis, so Jarvis becomes its
own game engine — *"where it builds the world, it builds the level, it
builds the game, exactly as you describe it, with all the different
features"* — a whole, workable game, addable to The Bear Den Store,
installable straight onto the phone or the computer, and buildable from the
phone and the computer both.

This PR is stacked on the designer upgrade (PR #20): it branches off
`feat/designer-upgrade` and its PR base is `feat/designer-upgrade`, as
planned. (Solo merged #20 into `main` the same day this was built; the
branch is kept as this PR's base per the original stacking plan — after
this merges, the branch goes to `main` the same way PR #19 carried #18.)
Nothing here is merged until Solo says so.

---

## The core rule: it builds exactly what you describe

Solo's words: *"Make it where it builds exactly what you want it to build,
exactly what you're describing. It takes ideas that you say and makes it a
real actual game. Not just showing you a randomness when you try to test and
build the game — it actually shows you what you said the game should be."*

The old designer rolled dice (layouts rolled from scenery-name lists). The
engine does the opposite:

1. **Everything named drives the build.** Theme, place, characters,
   features, colours, mood — if the description names it, it is in the spec,
   and the spec is what gets built. Where the description is silent,
   sensible defaults fill in; where it speaks, nothing is substituted.
2. **The description checklist.** Every build produces a checklist from the
   description — one line per named thing — and verifies the finished game
   against it. The report says, in plain words, **present**, or **missing
   and why**. A build that misses named things is *not* reported as done.
3. **The true preview.** The game Solo tests is the real built project
   (`play/index.html` in the game's project folder) — never a random sample
   or a stand-in. Even small things are deterministic: the feature layer's
   coin positions come from a hash of the game's own name, so the same
   description builds the same game every time.
4. **Refusals are said out loud.** Online/multiplayer games and in-game
   payments are things Jarvis never builds (they need servers, accounts and
   money handling). If a description names one, the checklist reports it as
   refused, with the reason — it is never quietly swapped for something else.

Say it like this (voice, phone, or computer):

- *"Engine picture: a candy runner where a bear collects coins in a pine
  forest"* — makes the concept picture first (redo it until it's right).
- *"Build my game: a candy runner where a bear collects coins in a pine
  forest, on my phone"* — runs the whole chain and delivers it.
- *"Engine status"* — reads back the last build's checklist report.

## The pipeline (engine_pipeline.py)

`build_my_game(project, description, target)` runs:

1. **Concept picture** — the approved picture from the designer upgrade
   (same prompt + same seed everywhere, so the phone preview and the
   computer build are the same picture). Its real colours become the
   palette. No picture yet? The palette comes from the colour words in the
   description, and the report says so.
2. **World / level design** — `designer_upgrade` builds the level from that
   palette: layered scenery (background, middle, foreground), the theme the
   description names, phone and PC profiles.
3. **Models** — every named thing with a forge recipe (tree, house, tower,
   rocket, car, robot, mushroom, lamp…) is forged in PolyForge mode and
   saved as GLB/OBJ/STL in `models/`, and copied into the game folder. A
   named skin ("fire", "rainbow"…) makes a 25-skin set from the project's
   texture when one exists.
4. **Assembly** — the playable game page is built from the game maker's
   template for the described kind, with the concept picture inside as title
   art, the design data beside it (`play/design.json`), the forged models in
   `play/assets/models/`, and the feature layer for the named features.
5. **Checklist + whole-game gate** (below).
6. **Store pack** — `bear-den-entry.json` (below).
7. **Delivery** — phone / computer / store only (below).

### The whole-game gate

Solo's rule: the output must be a **whole, workable game**, not a fragment.
Before anything is called done, the gate checks: the game page exists; it
is complete HTML; it is a real game, not a stub (size); the game's name is
on it; it has the win/lose screen with its Play again button (the
start → play → end → restart loop every template carries); and the design
data travels with it. **If a check fails, the game is partial and the
report says which check failed.** The store entry only says "Playable"
when the gate passes *and* the checklist is clean.

### Feature honesty

Named features map onto what the game maker really has:

| Feature | How it's covered |
| --- | --- |
| Score | Native — every template shows a score |
| Coins, timer, lives, power-ups | The engine **feature layer**: light but real mechanics laid over any template — tap-to-collect coins (all 12 = a win message), a live countdown timer, hearts, a ⭐ power button with a timed power state |
| Enemies, jumping | Native to the templates that have them (shooter; platformer/runner). Asked for in another kind → reported missing, with the reason |
| Swimming, boss battles, racing laps, flying, pet companions | **No real support yet** — reported missing with the reason, never faked |
| Multiplayer / online, in-game payments | **Refused**, out loud (Jarvis's standing safety rules) |
| Kinds with no desktop template (top-down, quiz, racing, maze) | The design and models are still made; assembly is reported missing — no substitute kind is silently built |

## PolyForge mode (polyforge.py)

A port of PolyForge-3D's approach (the Kotlin app is **not** modified) into
Python, extending `model_forge.py`'s recipes:

- **Blueprints of the same 9 primitives** PolyForge's `MeshBuilder` uses —
  box, sphere, cylinder, cone, torus, capsule, prism, pyramid, icosahedron —
  each generating UVs, with PolyForge's DetailLevel segment multipliers
  (low 1×, stylized 2×, high 3×). Parts carry position, Euler-degree
  rotation and scale, transformed the way `MeshBuilder.compile` does it
  (scale → rotate → translate, normals corrected by the inverse scale).
- **Materials in MaterialSpec shape** — colour, metallic, roughness,
  emissive — plus an optional PNG texture applied by UV, the
  `CustomTextureMap` equivalent.
- **UV atlas unwrap** — a faithful port of `UvUnwrapEngine`: groups packed
  into a padded grid, all four of PolyForge's methods (smart box atlas,
  planar, cylindrical, spherical). One honest simplification: the
  icosahedron's UVs are a simple per-face planar projection.
- **Vertex painting** at the data level (a colour per vertex, exported as
  `COLOR_0`).
- **Exports** following `ModelExporter`: OBJ + MTL (now with `vt`/`vn` and
  texture maps), **GLB binary with embedded PNG textures and
  TEXCOORD_0** (pure-Python packing), and binary STL.

Tools: `forge_blueprint`, `forge_custom_model` (explicit blueprint JSON —
this is how the pipeline and the brain build exact models),
`paint_model`, `unwrap_model`.

## Skin recolor engine (skin_recolor.py)

A faithful port of the UV Scan Skin Maker's engine (the same one being
ported into PolyForge itself; the UV app is **not** modified): per-pixel
HSL recoloring of **fur pixels only** (saturation > 0.11, lightness
0.14–0.90), preserving the white/black **eye islands** untouched; all **25
named palettes** transcribed with their exact numbers, including the
Rainbow Prism sweep. `make_skin_set` makes all 25 from any texture in a
project; working size caps at 1024 px, like the original.

## Builder / remodel games (games.py + design_map)

A new kind in the game maker's library: **builder** — games where the
player sits and builds/remodels maps and rooms. Paint walls, furniture and
decorations from the palette, save the map on the device, then switch to
walk mode and walk your room (reach the door to finish).

And the designer's **map mode**: describe a map — *"a room with a table,
two chairs and a bed, door on the left"* — and `design_map` produces
exactly that map as playable data: the named pieces, in the order named,
with the counts named, placed deterministically (same words → same map,
every time), walls all round, the door on the named side. The map is
injected into the builder game, so the game Solo opens *is* the described
map. The checklist counts the pieces in the grid against the words.

## Bear Den Store pack

Every build writes **`bear-den-entry.json`** next to the game, in the
standalone store's exact catalog format (checked against
`bear-den-games-store/catalog.json`): `id, name, emoji, category, status,
price "FREE", desc, repo, download, web, version, android`. Status is
"Playable" only for a whole game with a clean checklist; otherwise
"In Progress" — the store never over-promises either.

**To list a game in the standalone Bear Den Store:** copy the entry object
into the `games` array of the store's `catalog.json` (and its two synced
copies in the store app assets and web catalog), fill in `repo`/`download`/
`web` once the project is published to GitHub, and rebuild the store —
that rebuild is a separate job and is *not* done here. Jarvis Mobile's own
internal store keeps auto-adding created games the way it already does;
this entry is for the standalone store.

## Delivery: the game installs itself (almost)

The build request names the target — *"on my phone"*, *"on the computer"*,
or *"store only"*:

- **Phone (Android).** The game is packaged as an installable APK with
  Jarvis's existing `apk_builder` (the game shell + Jarvis game key, APK
  Signature Scheme v2 — the same packaging Solo's other Jarvis games use).
  The phone downloads it from the paired computer over the existing
  tablet↔computer link (new session-checked route `GET /api/tablet/apk`,
  and a `pcDownloadApk` bridge + a locked-down `ApkProvider` in the mobile
  app), then **Android shows its own Install prompt — that tap is always
  Solo's.** Jarvis automates everything up to the tap, never instead of
  it. First time, Android asks Solo to allow installs for Jarvis; the app
  walks through that once.
- **Computer (Windows).** The whole game folder is delivered into a
  **Games** folder in Solo's home folder, with a `Play <Name>.bat`
  launcher and a README — double-click and play.
- **Store only.** Nothing is sent anywhere; the store entry waits next to
  the game.

The build report always ends with the delivery lines in plain words:
**built / packaged / delivered / what still needs Solo's tap.**

## Godot asset pack (godot_pack.py)

`export_godot_pack` bundles a built game for a real engine: `godot-pack/`
with a minimal Godot 4 `project.godot`, the forged models as GLB (Godot
imports GLB natively), the concept art, and the design data, plus a README
explaining where everything goes. This is the honest shape of "Jarvis is a
game engine": **Jarvis is the automated studio — describe, picture, design,
forge, assemble, deliver. For the biggest 3D worlds, Godot is the stage,
and Jarvis feeds it finished assets.** Jarvis does not replace a real
engine runtime like Godot, and this doc won't pretend otherwise.

## Phone and computer

The engine's front door works from **both**:

- **Computer Jarvis** runs the full build (above) — voice or typed, via the
  `build_my_game` tool and the *"build my game: …"* quick command.
- **Mobile Jarvis** has a real **Game Engine panel** (in the Code view):
  describe the game by voice or typing → **Make the picture** (the computer
  makes it; the phone shows the *same* picture — same prompt, same
  deterministic seed) → **Redo the picture** until it's right → pick where
  the game goes → **Build my game** (the paired computer builds it over the
  existing pairing link) → **Build status / checklist** reads the report
  back → **Get my game on this phone** downloads the APK and opens
  Android's install prompt. Nothing in the panel is a stub: every button
  rides the real pairing link, the real pipeline, and the real APK route.

Honest limits of the phone flow:

- The heavy build runs on the **paired computer** (the phone sends the
  words; the computer's Jarvis does the work) — that matches how Jarvis
  already splits phone and computer, and the phone must be paired and on
  the same WiFi.
- A long build can outlast the phone link's 20-second answer window; the
  panel says "still building" and the **Build status / checklist** button
  fetches the finished report. Nothing is lost.
- The tablet link's standing safety list refuses commands containing words
  like *install*, *delete*, *pay* or *login* — a game description using one
  of those words gets refused by the link (as all tablet commands are);
  rewording the description fixes it. This is the link's existing rule, not
  a new one.
- The 2D template pages show the concept picture and carry the forged
  models as game assets (`play/assets/models/`); playing *with* the 3D
  models in real 3D is what the Godot pack (or the human3d/3D templates)
  is for. The report never claims otherwise.

## Tests

`tests/test_polyforge_engine.py` (desktop: primitives/UVs, transforms,
atlas non-overlap, GLB round-trip at the byte level, STL/OBJ, the fur/eye
recolor rules, all 25 palettes, description parsing, checklist reporting,
store-entry shape, exact deterministic maps) and new cases in
`mobile/tests/mobile.test.js` (the engine panel, the download bridge, the
provider, the manifest entries) are **written but not executed** — the
jarvis repo has no test CI (only `build-exe.yml`), and this work was
authored through the GitHub connector without running code, the same
honesty as PRs #18 and #20. Run them once before merging:

```
python -m pytest tests/test_polyforge_engine.py
cd mobile && node --test tests/mobile.test.js
```

First real use may still shake out a bug or two — the PR says so, and the
build report's plain-words checklist is designed to surface problems
instead of hiding them.
