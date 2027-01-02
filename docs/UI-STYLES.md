# UI Styles — one registry of looks, skins that follow the persona

Solo asked for what the newer open-source Jarvis projects have (research:
`~/workspace/jarvis-ui-research-2026-12-30.md`): many named UI styles,
style switching by voice, and skins that change with the persona — the
JAARVIS / jarvis-panel idea. Then she asked for the projects' full
**design styles** and their **holograms** re-engineered in as well
(hologram research: `~/workspace/jarvis-hologram-research-2026-12-30.md`).
This is that system, built originally for Solo's Jarvis
(`ui_styles.py`): three independent axes — **colour styles** (20) ×
**design profiles** (6) × **hologram designs** (22) = 2772 combined
looks. (It was 7 × 5 × 7 = 245 until 2027-01-01, when four new
colourways — Magenta Pulse, Cobalt Deep, Solar Flare, Glacier — and
the Neo Holo Head design were added, and the app itself was wired to
the registry: `web/index.html` had never loaded `ui_styles.js` and
opened in the mobile web core's separate "neon" theme — the old app
look. It now applies the registry look on open, flagship first, and
the in-app switcher's Look fields — colours, design and face —
re-apply it live. Later that day, at Solo's verdict on the previews —
"that's not the style that I had Jarvis in; the original Jarvis has
always been an orb" — the hologram axis grew an **orb family**: nine
orb faces and the Orb Head, added on top of the original seven head
faces (nothing removed), and the flagship's face became the
**Original Jarvis Orb** — the red-and-black holographic orb of the
original red UI, which is also the base everything else layers on:
the original colours, designs and faces are all still present and
switchable. When Solo saw the first Orb Head drawing — a face inside
the glass orb — her verdict was that it did not look right: the head
option had to be "just like that 3D model one that you had of the
head" — the wireframe model head the app itself draws. The Orb Head
entry (now labelled **3D Model Head**) therefore renders through the
model head's own drawing path, wearing the rig built for it (gaze,
gender), and the face-in-the-orb drawing was removed. Later still,
Solo asked for a **hololucent** family — her word for holographic +
translucent — and for many more colour combinations: nine new
colour styles (her list: Ember Orange/Black, Royal Purple/Black,
Gilded Gold/Black, Silver/Black, Blue and Gold; plus Rose/Black,
Teal and Gold, Aurora and Peacock in the same spirit) and four
hololucent holograms — the **Hololucent Head** (the model head in a
translucent treatment, rig and all), two abstract hololucent
designs (**Hololucent Rings**, **Hololucent Waves**) and the
**Hollow Voice**: no orb, no head, just the speaking voice as a
band of light.) Last of all that day, Solo asked for "a version
that looks like Tony's Jarvis": the **Stark Reactor** colour style
(reactor cyan-blue, the brightest blue in the registry) and the
**Reactor Rings** face — concentric segmented rings and rotating
dial arcs around a bright core, a fine tick dial outside them,
every ring turning at its own speed. The films' J.A.R.V.I.S.
interface is the design inspiration only; palette, parameters and
drawing code are original, with no Marvel assets or artwork.
Feature ideas came from the research; no code,
CSS or artwork was taken from any other project.

## What was wrong before

Three theme sets that never agreed:

- `gui.py` had 3 themes (Bear / Classic / Violet), saved to a text file
  under `~/Jarvis`, changed only by the header Theme button.
- `web/hologram.html` had its own copy of the same 3 themes, saved in
  the browser's localStorage.
- The mobile web core had a third, unrelated set (default "neon").

And the persona system (PR #42) gave every persona an `accent` — a
free-text colour note ("crimson", "teal") that nothing ever applied.
Personas changed voice and prompt; the interface never changed with
them. That is the gap this build closes.

## The registry

`ui_styles.py` is the single source of truth. Eleven styles, each with:

- a **GUI palette** (the exact keys `gui.py`'s themes use),
- **orb colours** for all four states (calm / listening / speaking /
  thinking),
- the **hologram page's CSS variables**,
- a **glow strength**.

| Style | Look | Who wears it |
|---|---|---|
| 🐻 **Bear Red/Black** (`bear`) | Solo's own red and black — unchanged values | Lilbear; the fresh-install default |
| **Classic Cyan** (`classic`) | The classic hologram blue — unchanged values | Jarvis |
| **Crimson** (`crimson`) | Deep blood-red, steel-grey thinking state | Ultron |
| **Gold** (`gold`) | Warm amber and gold | Friday |
| **Emerald** (`emerald`) | Deep green hologram | — |
| **Violet** (`violet`) | Violet and lavender — unchanged values | Jocasta |
| **Mono** (`mono`) | Minimal black and white, low glow | — |

One state file: `~/.jarvis/ui_style.json` (override:
`JARVIS_UI_STYLE_STATE`) — the same home as the persona state, Deep
Thought state and learning memory.

## How a style gets chosen — the three modes

The state carries a `mode`:

- **`persona`** (default): the style follows the active persona, per
  the table above. Switching persona re-skins the interface at once.
  Per-persona overrides are remembered ("Friday wears emerald") and win
  over the table.
- **`manual`**: Solo picked a style herself. It stays pinned across
  persona switches — her word beats the persona's — until she says
  "follow my persona".
- **`auto`**: day/night. A day style from 07:00 to 19:00, a night style
  otherwise (defaults: Classic Cyan by day, Bear by night).

A fresh install opens in **Bear Red/Black**, Solo's chosen look;
persona-linking only moves the style when a persona actually changes
or when she asks it to follow.

## Switching

- **Voice (deterministic, works with no model reachable)** — wired into
  `quick_commands.handle`: "use crimson style", "change theme to gold",
  "what style is this", "list styles", "follow my persona",
  "auto style"; designs: "use angular tech design", "what design is
  this", "list designs"; holograms: "use galaxy hologram",
  "use particle sphere", "what hologram is this", "list holograms".
  ("Voice style …" is deliberately ignored — that is `voice.py`'s
  phrase, not this module's. Phrase collisions are resolved on
  purpose: "hologram blue" stays a colour, "classic hologram" stays
  the design of that name, bare "galaxy" with "style" stays the Galaxy
  design — the hologram answers to "galaxy hologram" / "galaxy core".)
- **Tools** (both brains): `ui_style_set` (empty = cycle),
  `ui_style_current`, `ui_style_list`, `ui_style_follow_persona`,
  `ui_style_for_persona`, `ui_design_set`, `ui_design_for_persona`,
  `ui_hologram_set`, `ui_hologram_for_persona`.
- **Buttons**: the GUI header Theme button and the hologram page's
  Theme button cycle all seven styles; the hologram page also has
  Design and Hologram buttons cycling those axes.

## Design profiles — the shape axis

A colour says *what colours*; a **design** says *how it is shaped*.
Five profiles in `ui_styles.DESIGNS`, each a full shape vocabulary:
corner treatment, border/glow treatment, typography (safe local font
stacks), button shape, orb ring style, background treatment, and
animation intensity (motion + a speed multiplier the renderers apply
to their clocks). They combine freely with every colour — the way
jarvis-panel mixes colour × font × button style and ashwinsingh2007
layers its 7 design styles over its colour themes.

| Design | Shape language | Draws on |
|---|---|---|
| **Classic Hologram** (`hologram`) | Square corners, hard neon edge, segmented reactor rings, blueprint grid, standard motion — the shipped look, unchanged | Solo's existing interface |
| **Angular Tech** (`angular`) | Chamfered corners and buttons, hard offset shadows, fine dense grid, monospace type, energetic motion | ashwinsingh2007's design styles (corner/shadow/type variants) |
| **Soft Orb** (`soft`) | Big rounded corners, soft halo glow, pill buttons, one smooth orb ring, plain background, calm slow motion | jarvis-panel's softer button/font mixes |
| **Workbench** (`workbench`) | Small rounding, flat 1px edges, two thin orb rings, dot-field background, dense information feel | aceFelix's workbench skins |
| **Galaxy** (`galaxy`) | Layered glowing rings of borders, particle-halo orb, nebula background, standard motion | Dix01's Neural Galaxy depth; aceFelix's per-speaker particle layer |

Personas wear designs too (`PERSONA_DESIGNS`): Jarvis → Classic
Hologram, Ultron → Angular Tech, Friday → Soft Orb, Jocasta → Galaxy,
Lilbear → Classic Hologram. A design Solo picks herself pins
(`design_manual`) exactly like a colour, until "follow my persona";
in manual colour mode a persona switch moves neither axis. The GUI
applies the design's orb ring style, fonts and motion speed
(`gui.DESIGN`, refreshed with the theme); the hologram page applies
the design's CSS variables (`--radius`, `--btn-clip`, `--font-*`,
shadows, tracking, grid) and its orb ring style.

## Hologram designs — what the orb is built from

The third axis: **holograms** in `ui_styles.HOLOGRAMS` — the orb's own
construction, researched across the old and new projects in
`~/workspace/jarvis-hologram-research-2026-12-30.md` and re-engineered
as original parameters for her two renderers (the 2D canvas page and
the desktop PIL orb — no WebGL; Zenith's project proves the 2D route
carries all of these). Each hologram is a core type, a ring system, a
particle treatment, a waveform form, a spin and an idle pulse:

| Hologram | Construction | Idea drawn from |
|---|---|---|
| **Classic Orb** (`classic`) | Solid glass orb, swirl arcs, the *design's* rings, waveform bars | Solo's existing orb; Dix01 / Amara reactor family |
| **Gyroscope Rings** (`gyroscope`) | Solid orb inside three tilted, precessing rings; voice as a rippling ring | jarvis-panel's three.js holo-core; Zenith Amethyst's rotating ellipses |
| **Particle Sphere** (`particle`) | The ball is 240 points on a Fibonacci sphere; EQ bars as a halo | Zenith's Arc skin; Minhen96's shape-morphing particle clouds |
| **Galaxy Core** (`galaxy`) | Three-arm spiral of stars for a core, dust field, one ring | Dix01's Neural Galaxy; Minhen96's Galaxy shape |
| **Waveform Ring** (`waveform`) | Small nucleus with orbiting electrons; the voice drawn as one closed rippling ring | Amara's mic-level rings; ASDprogrammer521's voice ring |
| **Glyph Halo** (`glyph`) | Solid orb, reactor blocks, a ring of glyphs that **scrambles while thinking**, particle halo | JayDev-27's Signal glyph rings |
| **Wireframe Globe** (`globe`) | No fill — a rotating lat/long wireframe globe with orbiting nodes | Sk8ter2404's holographic globe; zeus-orb-ui / Jarvis_Ironman wireframe shells |

### The face field — orbs, heads, and the Orb Head

Every hologram also carries a **`face`**: what the app page's stage
actually draws. The seven originals are **head** faces — the
holographic head wearing their constructions around it. The
2027-01-01 orb family are **orb** faces: the same constructions
drawn as orbs, the way `web/hologram.html` and the PIL painter have
always drawn them — **Original Jarvis Orb** (`orb`, the default:
solid glass orb, the design's reactor rings, voice bars), **Gyro
Orb**, **Particle Orb**, **Galaxy Orb**, **Voice Orb** (nucleus +
voice ring), **Glyph Orb**, **Globe Orb**, and **Saturn Orb**
(`orbsaturn` — Minhen96's Saturn morph shape: a particle sphere in
one wide flat ring, the one researched orb form the first seven
lacked). **Orb Face** (`orbface`, face `hybrid`) is a simple living
face drawn on the glass of the Original Jarvis Orb. **Orb Head**
(`orbhead`, face `orbhead`, labelled **3D Model Head**) is the
3D-model head itself — the wireframe holographic head the app has
always drawn for the head faces (the silhouette, the
latitude/longitude contours, the scanline sweep; this entry carries
the Classic Orb's own parameter set) — offered as a face you switch
into, wearing a rig the model head does not natively have: the head
rigged to turn and its eyes to look toward the **pointer** (the
always-available gaze source; the page has no camera gaze path, and
the feature does not wait on one), and its gender following the
voice, drawn in the model's own wireframe language (a ponytail for
a woman — hair swept back to a gathered band, the tail falling
beside the neck; a short shaped style and firmer jaw for a man) — the
app's picked voice style first
(its preferred-voice words literally say "female"/"male"), then the
active persona's voice gender from `PERSONA_VOICE_GENDERS` in
`ui_styles.py`, a map grounded in the repo's own voice data
(voice.py's feminine-voice preference for lilbear; the pronouns
personas.py and this doc use for Ultron, Gecko, Jocasta, Sage and
Lilbear; the personas' established identities for the rest; Blip,
a drone with no gendered voice anywhere, is deliberately unlisted
and falls back to the voice-style rule, then to Jarvis's own
"man"). The desktop GUI's PIL painter draws the orb family with the
same parameter sets (the Original Jarvis Orb, Orb Face and Orb Head
wear the classic composition there — their faces are web-canvas
drawings).

The **hololucent family** (Solo's word: holographic + translucent)
closes the list. **Hololucent Head** (`holohead`, face `holohead`)
is the 3D-model head rendered hololucent — a denser wireframe mesh
(core `wireframe`), a glassier see-through silhouette fill, a light
echo around the outline and halo dust — wearing the same rig as the
3D Model Head (pointer gaze, voice gender) on the same drawing
path.

The model head itself was refined at Solo's word (2027-01-01,
"make the head more like a human head and the hair more human"):
human proportions in the same wireframe language — a wider skull,
jaw angles and a flatter chin, a nostril hint, a neck and shoulder
line — and hair drawn as real styles: a woman's **ponytail**
(swept back to a gathered band, the tail falling beside the neck
with its own strand lines) and a man's **short cut** (close cap,
clean hairline with a slight temple recession, strand grain,
sideburns). The two rigged heads (3D Model Head and Hololucent
Head) also carry the **lilbear-reference treatment**, from Solo's
holographic bust portrait of lilbear — her portrait and her chosen
design reference for the head work: a volumetric inner glow in the
active style's colour, fine horizontal scan lines across the whole
form (hair included), a cool rim light and projector under-light,
expressive eyes (iris ring and catchlight), and the bust floating
over light beams on a glowing projector base with concentric
rings. The treatment borrows the portrait's hologram treatment,
depth, hair volume and presentation — the Jarvis heads stay
human; no bear features are borrowed. Honest ceiling: this is a
holographic wireframe head, so "realistic" here means
human-shaped and human-haired within that style — not a
photographic person. **Hololucent Rings** (`holorings`) and **Hololucent Waves**
(`holowaves`, both face `holoform`) are abstract translucent
designs with no face at all: tilted glass rings turning on
different axes, and concentric waves rippling like sound through
glass, drawn by `drawHoloForm`. **Hollow Voice** (`holovoice`,
face `voice`) is the hollow Solo asked for — "it doesn't even have
to be an orb — it could just be a hollow, a voice that speaks":
three translucent wave ribbons and a bright centre over the
voice's EQ ring, drawn by `drawHollowVoice`, breathing with the
same state-driven voice energy as the orbs. On mobile the switcher
lists every face from the same registry; the mobile HUD's own
canvas draws its orb, as it already did for the head faces.

**Reactor Rings** (`reactor`, face `orb`) closes the list: Tony's
Jarvis as an orb — a solid bright core inside concentric
segmented rings and dial arcs that turn at different speeds, a
fine 120-tick dial and readout pips outside them (a new
`reactor` ring system in both canvas renderers and the PIL
painter, drawn by `orbReactorRings` / `drawReactorRings`). It
pairs with the **Stark Reactor** colour style, the brightest
cyan-blue in the registry; either half can be worn without the
other. The Iron Man films' interface is the inspiration only —
palette, parameters and drawing code are original.

Persona signatures (`PERSONA_HOLOGRAMS`): Jarvis → Classic Orb,
**Ultron → Gyroscope Rings**, **Friday → Particle Sphere**,
**Jocasta → Galaxy Core**, Lilbear → Classic Orb. Same rules as the
other axes: per-persona overrides are remembered, a hologram Solo
picks pins (`hologram_manual`) until "follow my persona", and a
manual colour pin freezes all three axes. Voice-state behaviour rides
the renderers' existing per-mode energy level (ready / listening /
speaking / thinking): it drives the waveform height, the ripple on
the particle sphere, the glyph scramble speed, and each hologram's
spin/pulse parameters scale it.

## Persona-linked skins — how the link works

`personas.py` (PR #42) never imports this module. The link runs the
other way, so neither branch can break the other:

- `ui_styles.on_persona_changed(persona)` is the hook any switcher can
  call; in `persona` mode it applies the persona's style immediately.
- `ui_styles.sync_from_persona_state()` reads the personas module's
  own state file (`~/.jarvis/persona_state.json`) and picks up a switch
  that happened without the hook. The GUI calls it at startup;
  `ui_style_current` calls it before answering.
- The personas' old `accent` text notes are superseded by the applied
  map in `ui_styles.PERSONA_STYLES`. One deliberate change: PR #42's
  note said Friday's accent was "teal" — the researched projects dress
  FRIDAY in gold (jarvis-panel) and Solo's direction for this build was
  "Friday → warm", so Friday wears **Gold**. It is a one-line override
  away (`ui_style_for_persona(persona="friday", style="emerald")`).

## Who consumes the registry

- **`gui.py`** merges the registry into its `THEMES` at startup (the
  three originals keep their exact values and their places in the
  cycle; the four new styles are appended), reads the shared state in
  `load_saved_theme`, and records button choices back through
  `save_theme`. All guarded: if the registry fails to load, the GUI
  keeps its original three themes.
- **`web/hologram.html`** loads `web/ui_styles.js` — a data file
  `ui_styles.write_web_styles()` regenerates on every style change —
  and merges the same styles into its theme list, applying each style's
  CSS variables directly. Without the file, the page keeps its three
  built-in themes exactly as before. The page opens on the style the
  rest of Jarvis is using, so PC, GUI and hologram agree.
- **The mobile web core** (`web/core.js`) still has its own older theme
  set — unifying it is a noted follow-up, not part of this build.

## The new persona: Jocasta

The research found two persona roles recurring across the new projects
that Solo's roster lacked: **EDITH** (security / self-maintenance) and
**JOCASTA** (memory & knowledge). Jocasta fits Solo's Jarvis best —
the Knowledge Pack and the learning memory give her real work — so she
is the one added: `personas/jocasta.json`, in the persona registry's
exact file format (drop it into `~/.jarvis/personas/` and she joins the
registry; see `docs/PERSONAS.md`). She is the keeper of memory: recall,
teach-me lessons, game guides and lore. Her own memory partition
(`jocasta`, shared access on), Deep Thought on for recall work, and she
wears **Violet**. EDITH remains a documented option for a later pick.

## Honest limits

- Everything is **original code and original values** — the researched
  projects supplied the *ideas* (a registry, shape axes, hologram
  constructions), never code, CSS, layouts or assets. JARVIS-2.0's
  replaceable-assets system and the three.js projects' true 3D
  (real depth, bloom, gesture control) are **not** built: her
  renderers are a 2D canvas and a PIL frame painter, and every
  hologram here is a 2D construction — points projected, ellipses
  tilted, painter's-order depth. Within a still frame that reads
  faithfully; it is not WebGL.
- The desktop GUI's shape support is the honest subset: it applies
  the design's fonts, orb ring style and motion speed, and the full
  hologram constructions in its orb renderer. tkinter widgets
  themselves stay rectangular — chamfered/rounded *window chrome* is
  a web-page surface (the hologram page does corners, clips and
  shadows in full).
- **Voice reaction is mode-driven, not mic-driven.** Both renderers
  ease an energy level toward a per-mode target (listening / speaking
  / thinking / ready); Dix01, Amara and Zenith drive theirs from live
  microphone amplitude. Wiring the real mic level in is possible
  future work and is not claimed here.
- The geometric (triangle) core from yeswanthyes/Jarvis was
  researched and deliberately not built — it reads as a logo, not a
  voice. Album-art / system-health core colours (jarvis-panel) need
  music/health hooks the page does not have.
- The hologram page learns about a style/design/hologram change on
  its next load (it reads the generated file; it is not pushed live
  updates), and its own Theme/Design/Hologram buttons are page-local
  (localStorage) like its theme button always was.
- Persona-linking depends on the personas branch (PR #42) for actual
  persona switches; the style system is fully usable without it (tools,
  voice phrases, buttons), and the link activates when a persona state
  file exists.
- Previews in `~/workspace/jarvis-ui-previews/` are faithful PIL
  renders drawn from the registry's own numbers (see the note there):
  the desktop GUI needs a display and a microphone stack this build
  machine does not have, so the orb + HUD were re-drawn with the same
  palettes and the same drawing recipe instead of photographed.

## Cockpit HUD shell restored in the app window (2027-01-01)

Solo's verdict on the previews4 opening shot: the designs (orb, heads,
Stark Reactor, Hololucent family) were right, but the MENUS / UI were
not the UI she asked for. Before the own-window fix (PR #70), opening
Jarvis on the PC showed the gui.py cockpit HUD first; the fix made the
app window load web/index.html — the "Jarvis Mobile" chat page with its
pill-button header — and the original design was gone from the window.

web/index.html now wears the original cockpit shell again, matching
gui.py and the Android app's bundled page (which never lost it):
J.A.R.V.I.S header bar with status + clock, // SYSTEM and
// SUBSYSTEMS panels and the menu stack on the left, the face on a
framed centre stage (VOICE CORE // ONLINE corner marks, state word
under the face), // SESSION / // DIRECTIVES / // MISSION LOG on the
right, and the chat in a // DIALOGUE TERMINAL along the bottom. The
one-window behaviour is unchanged, every panel/switcher/look works as
before (the menu buttons are the same data-panel buttons, restacked),
and the shell is skinned entirely by the registry's CSS variables, so
all 2,772 looks apply inside it. On narrow screens the cockpit stacks
(stage first, menu next) over the pinned terminal. Previews:
~/workspace/jarvis-holographic-default/previews6/.

## Frames inside the cockpit + the Stark brain (2027-01-01)

Solo confirmed the restored cockpit ("that is the Jarvis I
remember") and asked for two additions. (1) **All the frames,
switchable in the cockpit itself:** the left column now carries a
`// FRAMES` section — Colours / Design / Face selects filled from the
same registry data as the Brains panel's look switcher (all 21
styles × 6 designs × 22 faces = 2,772 looks stay reachable), a
"Switch frame" button that runs the very same apply path
(`applyLookPick`, shared with the panel), and change-sync so the two
select sets never disagree. `// SYSTEM` also gained a BRAIN readout
naming the active persona. (2) **Stark as a switchable brain:** a
new persona (see docs/PERSONAS.md) whose declared style defaults
pair him with the Stark Reactor colours + Reactor Rings face.
Previews: ~/workspace/jarvis-holographic-default/previews7/.
