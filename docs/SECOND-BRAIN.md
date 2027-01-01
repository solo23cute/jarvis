# Second brain: Lilbear inside Jarvis

Solo asked (2026-12-25): *"Add it in the Jarvis too, so we can have two
brains — Jarvis could have two brains."* — "it" being the Lil-Bear AI
Studio. Jarvis keeps his own brain; the Studio's brain, **Lilbear**, now
lives beside it as a second, distinct brain that Solo can talk to, switch
to, or hear alongside Jarvis.

## What the Studio contained (inventory of solo23cute/Lil-Bear-AI-Studio, main)

- An Expo / React Native app shell ("Lil bear — YOUR PERSONAL AI STUDIO")
  with placeholder tabs: Chat, Voice, Create, Game Studio, Code,
  Re-engineer, Memory, Settings. The Chat tab is a foundation placeholder:
  "AI CONNECTION NOT YET ENABLED".
- One real, working capability: **Re-engineer mode** (`lib/reengineer.ts`),
  a local, deterministic, offline analyzer. Paste a file list and/or
  describe an app in plain words and it detects screens, 18 feature kinds
  (each with a simple-words explanation), data things and flow, then
  produces a feature blueprint, a step-by-step rebuild plan and fresh
  original starter code. Its payments rule: a rebuild must stop and ask
  Solo before touching real money.
- `lib/aiProvider.ts`: optional enrichment through Solo's own configured
  API endpoint (`EXPO_PUBLIC_LILBEAR_API_URL`); any failure falls back to
  the local analyzer. No keys are bundled or hardcoded.
- A small FastAPI service skeleton (`services/api`) whose only real piece
  is a hardware-profile endpoint with deterministic model-sizing rules.
- Design docs (`docs/LOCAL-AI-BRAIN.md`, `docs/PRODUCT_REQUIREMENTS.md`):
  the persona — Lil bear, red-and-black, playful, warm, curious — and the
  honest rule that a placeholder is never labelled as live inference.

Honest summary: the Studio has **no live AI brain, voice or GitHub
connection yet**. What it genuinely has is a persona and a real offline
analyzer. That is exactly what this PR brings into Jarvis — no more, no
less, and it is labelled that way in the code.

## What this PR adds

| File | Change |
|---|---|
| `lilbear_brain.py` | **New.** The second brain: persona, system prompt, live chat through Jarvis's own connection, deterministic blueprint skill + offline fallback, brain-switch state, live status, and the five tools below. |
| `agent.py` | `run_turn` routes to the active brain (Jarvis by default, Lilbear when switched). Same JSON protocol either way. |
| `tools.py` | Registers the second-brain tools after the Re-craft block. |
| `commands.py` | Adds a `second_brain` entry to the command registry (help text). |
| `gui.py` | "LILBEAR BRAIN" subsystem line; "Lilbear" and "Two brains" quick-command buttons. |
| `mobile/app/src/main/assets/index.html` | Quick buttons: "Ask Lilbear", "Both brains", "Switch brain". |
| `tests/test_second_brain.py` | **New.** Tests for the brain module and the switch / ask-both routing. |
| `README.md` | New section 19. |

### The five tools

- `ask_lilbear(question)` — one question to Lilbear, answered in her voice.
  Does not change the active brain.
- `switch_brain(brain)` — make `jarvis` or `lilbear` the active brain
  (empty toggles). The choice is saved in `second_brain.json` in the
  assistant data folder (override the path with `JARVIS_SECOND_BRAIN`).
- `ask_both_brains(question)` — both brains answer the same question,
  labelled side by side.
- `which_brain()` — which brain is active, what each one is, how to switch.
- `brain_status()` — whether Lilbear is live right now, and through which
  engine.

Every one of these replies ends with her live status line, so her state is
visible at the exact moment she is chosen or used. The PC window also
shows a live **LILBEAR BRAIN** subsystem line (`LIVE · OLLAMA`,
`LIVE · LOCAL MODEL`, or `ONLINE-READY · OFFLINE SKILLS ON`), refreshed
from the same status check.

## How the two brains work

- `agent.run_turn` is shared by the PC console, the GUI and the phone
  server, so the active brain applies everywhere at once.
- **Default is Jarvis.** Lilbear is chosen, never forced; switching back is
  one command.
- Both brains use the same reply protocol (`{"say": ...}` /
  `{"say": ..., "tool": ..., "args": {...}}`) and the same tool list, so
  tool calls, reminders and everything else behave identically.
- Lilbear's chat order, mirroring how Jarvis himself is put together:
  (1) her deterministic Studio blueprint skill (model-free, like Jarvis's
  quick_commands); (2) **the live engines** (below); (3) her offline
  persona layer — greetings, identity, capability answers — as the
  fallback, the same place `offline_brain` sits for Jarvis; (4) Jarvis's
  shared offline brain for simple jobs; (5) an honest "I'm offline"
  reply. She never raises `BrainOffline` at a routed turn.

## Live connection — the same one Jarvis uses

Solo's follow-up ask (2026-12-25): *"Make it a live connection now — just
like Jarvis."* Done, by construction:

- Jarvis's brain **does** have a live provider mechanism — several, in
  `brain.chat`'s order: Ollama on the PC, the local llama.cpp model file,
  then the free keyless online brain (`free_brain.py`), then the small
  offline brain. All of it is configured in `config.py` (`JARVIS_OLLAMA_URL`,
  `JARVIS_MODEL`, `JARVIS_LLM`, `JARVIS_GGUF`) or needs no configuration
  at all.
- Lilbear's chat calls **those same transports** (`brain._chat_ollama`,
  `brain._chat_llamacpp`, `brain._chat_online`) with the same config. The
  only thing that changes is the system prompt: hers. When Jarvis's brain
  is connected to its live provider, Lilbear answers through that same
  live connection — there is no second provider, no second key store, and
  no API key anywhere (Ollama and the model file are local; the online
  fallback providers are keyless). No key is hardcoded, and none is asked
  for in chat or code.
- `lilbear_brain.connection_status()` walks that same chain (probe
  Ollama → model file present → free online brain configured) and reports
  `live` only for what is verified ready; the free online brain is
  reported as *ready*, because its reachability is only proven by asking.
  The status is shown by `brain_status`, `which_brain`, `switch_brain`,
  `ask_lilbear`, and the GUI's LILBEAR BRAIN line.

## What is real today, and what is future work

- **Real:** the persona; the brain switch and its saved state; ask /
  ask-both routing with tool follow-through; the offline blueprint skill
  (through `reengineer.py`, the analyzer port Jarvis already had); and a
  **live connection through Jarvis's own provider machinery** — when
  Jarvis's brain is live, Lilbear is live through the same connection,
  with her own voice and system prompt.
- **Future work, stated plainly:** Lilbear does not have a *separate*
  model of her own (for example the Studio's planned per-device local
  model profiles in the Studio repo's `docs/LOCAL-AI-BRAIN.md`). Solo
  asked for the live connection to be Jarvis's own, so she shares his
  engines by design. If a dedicated model is ever wanted, it can be added
  behind `lilbear_brain.chat()` without changing the tools or the
  routing. Nothing in this PR pretends otherwise.

## Safety rules (unchanged, shared by both brains)

- Payments are never generated. Anything involving real money stops and
  asks Solo first (the Studio analyzer's own rule, kept).
- Messages and emails are drafted, never sent; nothing is claimed sent.
- Consequential actions — sending, publishing, deleting, buying, account
  changes — ask first.
- Rebuilds are original work: features and flow only, never copied code,
  art, text, names or assets.
- No guardrail-free/jailbreak mode was copied into Lilbear's persona; she
  follows the same limits as Jarvis.

## Tests

`tests/test_second_brain.py` — run with
`python -m pytest tests/test_second_brain.py` (or
`python -m unittest tests.test_second_brain`). It covers the switch state
(default, set, toggle, invalid), the live connection status (Ollama
reachable → live; model file → live; otherwise free-online ready), the
offline persona and blueprint replies (including the payments note),
chat routing order (blueprint skill → live → persona fallback →
honest offline), the ask / ask-both tool loop, and persona safety
wording. The live engines and the tool registry are faked in the tests,
so they run anywhere with no model, no internet and no disk model file.
