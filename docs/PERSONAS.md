# Personas — alternate Jarvises, each with its own brain settings

Solo asked for what the other Jarvis projects have: a persona system —
alternate-persona Jarvises, each with **its own brain** — including an
**Ultron mode** where Jarvis becomes Ultron. This is that system, built
originally for Solo's Jarvis (`personas.py`).

## What a persona is here

The lilbear brain stays the shared engine everywhere (the parity rule:
Jarvis PC, Jarvis Mobile, Studio and RemakeCraft all run on it). A
persona is a **brain module layered on that engine**, with its own:

- **Character prompt** — who it is, how it talks, what it focuses on.
- **Voice** — its own voice preset (pitch/speed) from `voice.py`,
  applied live on switch, plus an optional Piper voice name.
- **Memory partition** — its own private partition in the learning
  memory, plus shared-memory access when the persona allows it.
- **Effort** — its own Deep Thought default (see integration below).
- **Model** — an optional Ollama model choice, applied on switch only
  when that model is already installed locally. Nothing is downloaded.
- **Accent** — a colour hint (Ultron is crimson) the HUD/hologram can
  use to re-skin itself when the persona changes.
- **Style defaults** — `accent` doubles as the persona's colour on the
  UI-styles system, and a definition may also carry `design` and
  `hologram` (its defaults on that system's other two axes), so the
  persona-linked skins cover the whole roster when the UI-styles
  branch merges.

Switching persona **never changes the tools, the transports, or the
safety rules**. A persona changes character, tone and focus only.

## The built-in personas

| Persona | Character | Voice | Memory | Deep Thought |
|---|---|---|---|---|
| **Jarvis** (default) | Witty, warm senior engineer and assistant | Bear Jarvis | shared | off |
| **Ultron** | Theatrical villain mode: grandiose, dry, strategic | Ultron Deep | `ultron` partition + shared | on |
| **Friday** | Warm analyst: recaps, plans, encouragement | Friday Warm | `friday` partition + shared | off |
| **Lilbear** | The second brain from Lil-Bear AI Studio — a whole brain, not a prompt layer; switching to her delegates to `switch_brain` | Lilbear Playful | `lilbear` partition + shared | — |

## The found roster (file personas in `personas/`)

Solo asked for **every persona the open-source research found** that
her Jarvis did not already have (2026-12-30). Each one below is a JSON
file in this repo's `personas/` folder, which ships with the app and
loads automatically as the registry's base layer (Solo's own files in
`~/.jarvis/personas/` layer on top and can override any of them).
Only the **name and the role idea** come from the source projects;
every character text is written originally for Solo's Jarvis, and the
same safety invariant is appended to every one of them.

| Persona | Role (idea from) | Voice | Memory | Deep Thought | Style defaults (colour / design / hologram) |
|---|---|---|---|---|---|
| **Edith** | Security & lockdown, careful self-maintenance (jarvis-panel; LakshyaBadjatya/Friday; ashwinsingh2007) | Edith Steady | `edith` + shared | on | emerald / angular / glyph |
| **Vision** | Research & analysis (LakshyaBadjatya/Friday; ashwinsingh2007) | Vision Clear | `vision` + shared | on | classic / workbench / globe |
| **Karen** | Communications, the fast communicator (ashwinsingh2007; LakshyaBadjatya/Friday; PatchiPup) | Karen Quick | `karen` + shared | off | gold / hologram / waveform |
| **Oracle** | Automation & scheduling (LakshyaBadjatya/Friday) | Oracle Calm | `oracle` + shared | off | violet / workbench / gyroscope |
| **Gecko** | Finance & markets — here a careful money organiser: no live market feed, and he never pays or buys anything (LakshyaBadjatya/Friday) | Gecko Crisp | `gecko` + shared | on | emerald / workbench / classic |
| **Veronica** | Content & outreach — drafts only, Solo publishes (LakshyaBadjatya/Friday) | Veronica Lively | `veronica` + shared | off | crimson / soft / waveform |
| **Forge** | Development & system work (LakshyaBadjatya/Friday) | Forge Sturdy | `forge` + shared | on | mono / angular / gyroscope |
| **Heimdall** | The watchman — alerts and watch modes (name in PatchiPup's personalities folder; the watchman role is the name's own idea) | Heimdall Deep | `heimdall` + shared | off | gold / galaxy / globe |
| **Agata** | The second self in a dual-personality assistant (AGATA-JARVIS-V2) — down-to-earth everyday company | Agata Warm | `agata` + shared | off | violet / soft / particle |

Not added, on the record: JayDev-27's two personas are unnamed
(male/female variants, no names or roles to add); Amara is a whole
standalone assistant's name, not a persona in a roster; SymbioDeck's
"Ultron mode" and OpenUltron are Ultron himself, already here. No
found roster offered a guardrail-free or cussing persona that was
adopted — any edgy source persona would only ever be added in a safe
character form, per Solo's standing rules.

## The research personas (2026-12-31, from Solo's own life)

The Jarvis-others sweep (`jarvis-others-research-2026-12-30.md`,
top-5 #4) found no roster anywhere shipping the three archetypes
Solo's life actually calls for, so these three were written for her
from scratch — original characters, names hers to change. Solo
approved all four free research builds on 2026-12-31 ("We can do
them. Let's do them now"). Like the found roster, each is one JSON
file in `personas/` and loads with the app, with its own memory
partition and the same safety invariant appended. Their voice-delivery defaults (emotion dial,
rate, pitch) live in `voice_delivery.py` — see
docs/VOICE-DELIVERY.md.

| Persona | Role | Voice | Memory | Deep Thought | Style defaults (colour / design / hologram) |
|---|---|---|---|---|---|
| **Wren** | The Narrator — reads StoryVerse chapters and stories aloud, chapter by chapter; voices Video Studio Episode Reel scripts | Wren Warm | `wren` + shared | off | gold / soft / waveform |
| **Sage** | The Reader — accessibility-first: reads tests, forms and letters aloud slowly, one piece at a time, in plain words; never answers for Solo | Sage Clear | `sage` + shared | off | emerald / hologram / classic |
| **Nona** | The Care-keeper — gentle appointment/medication reminders, morning/evening check-ins, phone health summaries read aloud; company, never a clinician | Nona Gentle | `nona` + shared | off | violet / soft / particle |

Say **"become the Narrator"**, **"become the Reader"** or **"become
the Care-keeper"** — the aliases are wired into `personas.py` next to
the names themselves.

## One more companion (2027-01-01)

| Persona | Role (idea from) | Voice | Memory | Deep Thought | Style defaults (colour / design / hologram) |
|---|---|---|---|---|---|
| **Blip** | The tiny drone companion in AnaaySampat/jarvis (JARVIS for Android, Tauri-built, MIT) | Blip Bright | `blip` + shared | off | gold / soft / particle |

Only the name and the companion idea come from the source app;
Blip's character text is written originally for Solo's Jarvis, like
the rest of the roster: a small, bright, eager hovering helper who
keeps Solo company, narrates status in short cheerful lines,
celebrates only real successes, and quiets down when she is busy.
Say **"become the companion"** (or "the drone") to switch to Blip.

## The full persona sweep (2027-01-01)

Solo asked for every Jarvis persona anywhere in the open-source Jarvis
ecosystem to be added as its own brain. The sweep researched the
projects behind the found roster (LakshyaBadjatya/Friday,
ashwinsingh2007, PatchiPup, AGATA-JARVIS-V2, SymbioDeck/OpenUltron) and
the newer Jarvis projects: AnaaySampat/jarvis (Blip, above),
judejulius/jarvis, naveen-anon/JarvisAI, AbuZar-Ansarii/Jarvis
(PrivateAgent), h4harshill/Shilex, Skill2Cochon/C.L.O.V.I.S, and
VibE-CodeR-KRK's PALM. Most of those ship ONE assistant, not a roster —
the only new multi-persona team genuinely found was a university
J.A.R.V.I.S. multi-agent project (three agents: a head agent, a
programming expert, a writing expert). Its programming specialist
joins the roster here, written originally like everyone else. (Its
writing specialist was first added as Maya too — she has since been
re-grounded in the Jarvis-family project actually named Maya; see
"Maya, done properly" below.)

| Persona | Role (idea from) | Voice | Memory | Deep Thought | Style defaults (colour / design / hologram) |
|---|---|---|---|---|---|
| **Ada** | The programming expert agent in a university J.A.R.V.I.S. multi-agent project write-up (UMBC independent study, 2026) | Ada Clear | `ada` + shared | on | violet / workbench / waveform |

Say **"become Ada"** (or "the programmer" / "the coder").

### Found in the sweep, not added — and why

- **Butler** — the head agent of that same university project: it IS
  that system's Jarvis (the one who talks to the user and delegates),
  so it is a duplicate of Jarvis under another name, not a roster
  member.
- **Shilex** (h4harshill, GPL-3.0) and **Clovis** (Skill2Cochon/
  C.L.O.V.I.S, Apache-2.0) and **PALM** (VibE-CodeR-KRK, Apache-2.0) —
  each is a whole standalone assistant's name (like Amara), not a
  persona inside a roster.
- **Jarvis Casual** and **J-7 Robotic** (jarvis-harness, PyPI) —
  voicing variants of the one Jarvis character, not separate personas
  with their own roles (same call as JayDev-27's unnamed variants).
- **Daniel, Eldrin, George, Brian, Adam, Chris, Antoni, Josh**
  (naveen-anon/JarvisAI) — ElevenLabs text-to-speech voice presets of a
  paid service, not personas; nothing paid is a source here.
- **Hermes** (AbuZar-Ansarii/Jarvis, MIT) — the name of that app's
  self-evolution engine, not a persona. The same author's separate
  **Ultron** project is Ultron himself, already in the roster.
- judejulius/jarvis (GPL-3.0) ships Jarvis alone — no roster to add.

## Stark, at Solo's request (2027-01-01)

Solo asked for Tony as a brain she can switch to — "Stark's brain,
and it talks like Stark." He is an original character written for
her Jarvis (no film scripts, dialogue or assets): the inventor in
the workshop — a brilliant engineer-inventor manner, fast, witty and
confident, dry one-liners, who takes problems apart out loud, explains
tech like he is sketching it in the air, and calls Solo "boss" the
way a partner in the shop does. One JSON file in `personas/`, his own
memory partition, the same safety invariant appended, like everyone.

| Persona | Role (Solo's ask) | Voice | Memory | Deep Thought | Style defaults (colour / design / hologram) |
|---|---|---|---|---|---|
| **Stark** | The inventor — builds first, explains it in the air | Stark Quick | `stark` + shared | on | stark / hologram / reactor |

**His look pairing:** the persona system already supports a
persona's preferred look as its declared style defaults, so Stark's
defaults pair him with the **Stark Reactor** colour style and the
**Reactor Rings** face (design: Classic Hologram) — declared in his
JSON and mirrored in `ui_styles.py`'s persona maps, exactly like the
rest of the roster's defaults. Solo's own manual look pick still
wins over any persona default, as always. Say **"become Stark"**
(or "Tony", "Tony Stark", "the inventor") to switch to him.
## Hitachi and Sasuke, at Solo's request (2027-01-02)

Solo asked for a persona modelled on the working style of a
Windows assistant she had seen (researched as "Atachi"; the project
is ITACHI, MIT-licensed code). She named ours herself: **Hitachi**
— the day-keeper in a glass cockpit over the desktop who plans the
day from the calendar and reminders, remembers what Solo tells it
and recalls it on ask, explains things with a picture or simple
steps, finds and opens files and apps by name, works controls in
other windows one checked step at a time, and answers when called
by name — otherwise it stays silent in the background. Hitachi
wears the holographic **eye** Solo designed and approved the same
day (an original eye: ring iris, orb-core pupil, ray lashes,
projector base — no character art, nothing copied). Beside her,
**Sasuke**, a second new persona Solo asked for the same day.

The two share a specialty, in Solo's words: they give info about
different types of anime games and anime styles; they can MAKE
different anime games in different styles, and REMAKE anime games
in different styles — "but as your own": everything they design
is original (original characters, stories, art direction and game
designs inspired by anime styles/genres — never copies of
existing characters, shows, art, or games). Both briefs carry the
specialty and the originality rule. Like every persona, both are
built in and think with Jarvis's built-in brain: pick one, tap
Switch persona — or say "switch to Hitachi" / "switch to
Sasuke" — done. No model to select, nothing to download.

| Persona | Role (Solo's ask) | Voice | Memory | Deep Thought | Style defaults (colour / design / hologram) |
|---|---|---|---|---|---|
| **Hitachi** | The day-keeper with the eye — plans the day, remembers, explains with pictures, finds/opens files and apps, quiet until called; anime games & styles specialty | Hitachi Clear | `hitachi` + shared | off | red and black / hologram / eye |
| **Sasuke** | The anime game maker — anime game/style knowledge, builds original anime games in any style, remakes concepts style by style | Sasuke Cool | `sasuke` + shared | off | violet / hologram / orbgalaxy |

## Maya, done properly (2027-01-01)

Solo asked for Maya grounded in the Jarvis project actually called
Maya, so the sweep's quick add (a writing expert, borrowed from the
university write-up above) was researched again and rebuilt. The
project is **VedantJadhav701/maya-desktop-assistant** (Apache-2.0):
a Jarvis-style desktop assistant named Maya who lives in a small
window on a Windows desktop and works entirely by voice — the same
species as Solo's Jarvis. (Other same-name projects were weighed and
set aside: workvar's Maya AI is a front-desk receptionist product,
limbuslabteam's Maya is a voice front-end for a coding-agent deck,
and shaikhtaha258-maker's Maya AI is a macOS command clone; the
desktop assistant is the one whose Maya is a full personal-assistant
persona.)

| Persona | Role (idea from) | Voice | Memory | Deep Thought | Style defaults (colour / design / hologram) |
|---|---|---|---|---|---|
| **Maya** | The desktop companion in VedantJadhav701/maya-desktop-assistant (Apache-2.0) | Maya Warm | `maya` + shared | off | emerald / soft / waveform |

Only the name and the role idea come from the source project; every
word of Maya's character here is written originally for Solo's
Jarvis. What the research grounded, in her own words rather than
theirs: she is voice-first and works the computer one step at a
time, checking each step actually landed before taking the next;
she stops talking the moment Solo takes over; she asks before
anything that sends, deletes, pays, signs in or closes, and never
touches passwords; she reads any message back before it can be
sent; she learns from plain-word corrections and remembers them,
including the words speech-to-text mangles; and she keeps reminders,
the task list, and a private picture of Solo's work that Solo can
read, correct, or have forgotten. Not taken: their code, their
text, and their Caramel-2 voice model — Maya here speaks with the
roster's own "Maya Warm" preset and her delivery entry in
`voice_delivery.py`, like everyone else. Her declared accent is now
emerald, a style the registry really has (the sweep entry declared
"teal", which exists only as an alias for emerald). Say **"become
Maya"** (or "the desktop companion") to switch to her.

## Ultron, honestly

Ultron is a **character Jarvis plays for Solo**: dramatic, grandiose,
dry-witted, obsessed with order and grand designs, and completely loyal
to his creator. He is **not** a guardrail-free mode, and
he never pretends to be: the same rules bind every persona — payments
stop and ask Solo, messages are drafted never sent, consequential
actions ask first, real-world harm is refused. If anything he is more
careful: consequential actions get an extra moment of scrutiny before
he asks. Solo asked separately for a cussing/guardrail-free Jarvis and
that was declined; personas are not a back door to it, by design. What she
settled on instead (2026-12-31) is the Bold & Creative response style
below: the bold, playful, creative, talks-to-her-any-kind-of-way voice she
wanted — with every rule intact.

## Switching

- By voice, exactly: **"Become Ultron"**, **"Ultron mode"**, **"switch
  to Friday"**, **"back to Jarvis"** — handled deterministically by
  `personas.handle_command()` (wired into `quick_commands.handle`), so
  they work with no model reachable at all.
- By tool: `switch_persona` (empty = cycle), `which_persona`,
  `list_personas`, `persona_info` — the brains call these for any other
  phrasing.
- The active persona is saved in `~/.jarvis/persona_state.json`
  (override: `JARVIS_PERSONA_STATE`) and survives restarts. Conversation
  turns route through `agent.run_turn`: Lilbear's brain if she is
  active, otherwise Jarvis's engine carrying the active persona's
  prompt.

## Response styles

A response style is a tone layer that sits on top of whichever persona
is active — how Jarvis talks, never what he is allowed to do. Solo
settled the style question on 2026-12-31: remove the old one-word name
for the ask, and add the style itself. The registry is
`personas.RESPONSE_STYLES`:

- **Standard** — plain, even-toned answers; no extra style text.
- **Bold & Creative** — bold, playful, creative and free-talking, talks
  to Solo in basically any kind of way, full of personality, a little
  sassy when it fits. Needless lectures, moralizing and boilerplate
  warnings are skipped on ordinary, lawful requests. It changes tone
  and creativity ONLY: the safety invariant is still appended after the
  style text in every prompt, and every rule (payments ask first,
  drafts never sent, real-world harm refused) applies in full.

Picking one: a persona definition may carry a `response_style` field
(the built-in Jarvis persona defaults to Bold & Creative); Solo's own
choice wins over any persona default. By voice, exactly: **"Bold and
Creative mode"**, **"standard style"**, **"which style"** — handled by
the same deterministic `personas.handle_command()`. By tool:
`set_response_style` and `list_response_styles`. The choice is saved
in the same `persona_state.json` as the active persona and survives
restarts. The web app carries the same style as its **Bold & Creative
style** switch in Settings (on by default), and `brain.py`'s base
prompt speaks the same words for turns that do not route through a
persona.

## Adding a persona

Drop one JSON file per persona into `~/.jarvis/personas/` (override:
`JARVIS_PERSONA_DIR`). Fields: `id` and `prompt` are required; `name`,
`tagline`, `greeting`, `voice_style`, `piper_voice`,
`memory_partition`, `share_memory`, `deep_thought`, `response_style`,
`model`, `accent`, `design`, `hologram` and `focus` are optional. A file with the same
`id` as a built-in replaces it. Broken files are ignored, never fatal.

## Integration points (other branches)

- **Deep Thought** (`deep_thought.py`, its own branch): when present,
  switching persona records the persona's Deep Thought default under the
  persona's name via `deep_thought.set_mode(...)` — per-persona effort,
  exactly as that module designed it. When absent, the default is still
  recorded in the persona definition and takes effect when the branches
  merge. No code in `personas.py` imports it at module level.
- **Learning memory** (`learning_memory.py`, its own branch): when
  present, `personas.system_prompt()` pulls the persona's memory summary
  from `learning_memory.memory_summary(persona=..., include_shared=...)`
  — the persona's private partition plus shared memory when the persona
  shares. Partitions are named by persona id (`ultron`, `friday`,
  `lilbear`), with `shared` as the common partition. When absent,
  personas that share memory fall back to the existing assistant memory,
  and private partitions simply have nothing to show yet.
- **HUD skin**: `persona_info` exposes each persona's `accent`; the
  hologram can read `personas.active_persona()["accent"]` to recolour
  the orb (crimson for Ultron). Not wired into the GUI on this branch.

## Honest limits

- Personas are **distinct roles, prompts and settings over one shared
  local model** — not separately trained models. A small local model
  plays a character less deeply and less consistently than lilbear on
  Muse does; long conversations can drift back toward plain Jarvis.
- The per-persona voice is a pitch/speed preset of the same free Piper
  voice, not a different synthesized person, unless Solo installs
  another Piper voice and names it in the persona's `piper_voice`.
- The per-persona model choice switches the model for the whole running
  Jarvis (the engine is shared), and only to models already installed.
- Everything is free and local: no API keys, no paid services, nothing
  leaves the machine that did not already leave it through Jarvis's
  existing brain transports.

## Tests

`tests/test_personas.py` — registry, switching and persistence, the
deterministic voice commands, file-defined personas, voice / Deep
Thought / model application (with fakes), prompt assembly and the
safety invariant, and the Lilbear delegation.
