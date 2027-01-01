# Voice delivery — voices that can act

Solo's Jarvis-others research (2026-12-30, top-5 #2) found the one
layer her personas were missing: **performance**. Her personas already
had their own brains, memories and colours; their voices were still
flat presets. The pattern comes from Chatterbox (MIT) and Zonos
(Apache-2.0) — an emotion dial and performed delivery — re-engineered
here in original code. Solo approved the build on 2026-12-31.

## What a persona gains

On top of its voice style (`voice.py` `VOICE_STYLES`), each persona
now has **delivery settings** (`voice_delivery.py`):

- **Intensity dial** — 0 (calm, flat) to 1 (fully dramatic). It
  blends the emotion's effect in or out, so 0 always sounds like the
  plain voice style.
- **Default emotion** — calm, warm, bright, cheerful, dry, gentle,
  serious or dramatic. Each is a small pitch/rate lean, scaled by
  the dial.
- **Rate and pitch scales** of its own (0.5–1.5).

Defaults ship per persona (Ultron walks in dry at 0.7, Sage calm at
0.3, Nona gentle at 0.5, …). Settings persist per persona in
`~/.jarvis/voice_delivery.json` (override: `JARVIS_VOICE_DELIVERY`)
and apply the next time that persona speaks — switching persona
never needs a delivery re-setup.

## Performed beats

A spoken line may carry small performed beats, parsed at the speech
boundary by `voice_delivery.parse_beats()`:

- `[whisper] ... [/whisper]` — the span is delivered slower and a
  touch lower.
- `[sigh]` / `[laugh]` — a short pause lands where the beat sits.

Unknown `[tags]` are left in the text untouched. Callers and persona
prompts don't need to know any of this; `voice.speak()` asks
`voice_delivery.plan()` for the segments and performs them.

## The honest engine note

Two ways the plan gets performed:

- **An expressive engine** (Chatterbox is the research pick) would
  receive the emotion, the dial and the raw tags as performance
  instructions. It is **not installed in this build's environment**
  (pip is restricted here), and `voice_delivery.expressive_engine()`
  returns `None` until it is. Nothing pretends otherwise.
- **The standard engines** Jarvis already has (Piper, edge-tts,
  pyttsx3) receive the same plan translated: per-segment pitch and
  rate, a slower/softer whisper span, a pause for a sigh or laugh.
  The words are identical; only the acting differs.

Installing Chatterbox on Solo's PC later upgrades the acting with
**no settings change** — the plan is already engine-shaped.

## Tools

- `voice_delivery_status` — a persona's dial/emotion/rate/pitch, and
  which engine kind performs them.
- `voice_delivery_set` — change any of them; saved per persona.

Tests: `python -m pytest tests/test_voice_delivery.py`.
