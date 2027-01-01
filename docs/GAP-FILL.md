# Gap-fill: everyday extras surveyed from other Jarvis projects

On 2026-12-25 Solo asked: look at the different Jarvis projects on GitHub,
see what this Jarvis does not have, and add it. This page records the survey,
what was added, and what was deliberately left out.

## Projects surveyed (GitHub, by stars at the time)

| Project | Stars | Known for |
|---|---|---|
| microsoft/JARVIS | ~25,994 | Research system chaining models — a different kind of project, not a desktop assistant |
| open-jarvis/OpenJarvis | ~23,921 | On-device personal AI framework |
| codeWithNitish01/OpenUltron | ~4,357 | Free voice assistant for Windows + Android with a pilot mode |
| sukeesh/Jarvis | ~3,874 | Classic plugin assistant: conversions, jokes, mini-games, random generators |
| isair/jarvis | ~2,524 | 100% private local desktop assistant |
| ethanplusai/jarvis | ~1,111 | Voice front-end for a coding CLI |
| kishanrajput23/Jarvis-Desktop-Voice-Assistant | ~1,138 | Beginner desktop voice assistant |
| akshayaggarwal99/jarvis-ai-assistant | ~693 | Voice assistant for Mac |
| Gladiator07/JARVIS | ~688 | Python voice assistant with GUI: calculator, jokes, weather, system status |
| gia-guar/JARVIS-ChatGPT | ~472 | Chat assistant with synthetic voices and a research mode |
| Dipeshpal/Jarvis_AI | ~416 | JarvisAI library for building assistants |
| llm-guy/jarvis | ~344 | Local-LLM (Ollama) voice assistant with wake word |
| SreejanPersonal/JARVIS-AGI | ~269 | Voice assistant aiming at broad task coverage |
| Likhithsai2580/JARVIS | ~154 | Voice, OCR, image generation, presentation generation |

Only *ideas* were taken from these projects. Everything added here is
original code written for this repo; nothing was copied.

## What Jarvis already had (so it was not rebuilt)

Voice in/out with wake word, the hologram orb window, local and free online
brains, saved memory, reminders, timers and Pomodoro, to-do and shopping
lists, a local calendar with agenda, weather, web search, Wikipedia, news,
a daily briefing, meal logging, email *drafts* (never sent), notes search
and a document knowledge base, open website/app, volume and media control,
screenshots, system info, Home Assistant control, project/game building,
level design, concept art and the model forge, the designer upgrade,
Re-engineer + Re-craft, deep-research reports, MCP client and server,
named helper agents, proactive suggestions, a streamer coach, Bluetooth
audio repair, the desktop agent, screen helper and buddy drawing,
guided walkthroughs, voice routines, GitHub connect, the phone and tablet
apps, a QR pairing code, and the PolyForge game engine (arriving in its
own pull request).

## Added in this pull request

Two new modules, registered in `tools.py` with the same `TOOLS` pattern as
every other module:

- `handy_tools.py` — `calculate` (safe maths: sums, word operators like
  "times" and "divided by", percentages of amounts, sqrt and friends —
  worked out by walking the parsed expression tree, never by running
  code), `convert_units` (length, mass, volume, speed, time, data sizes
  and temperature, all offline), `roll_dice`, `flip_coin`,
  `random_number`, `pick_one`, `tell_joke` and `fun_fact` (jokes and
  facts written fresh for Jarvis).
- `quick_games.py` — `play_rock_paper_scissors` (keeps the session
  score) and `guess_number` (higher/lower guessing game).

Tests are in `tests/test_gap_fill.py`. They are written but **not yet
executed** — this repo has no test CI. Run them with:

```bash
python -m pytest tests/test_gap_fill.py
```

## Deliberately NOT added

- **Password generators and password/credential vaults** (several surveyed
  projects have them). Jarvis does not store or generate credentials —
  the same line that kept Clicker's password vault out of the merge.
- **Guardrail-free or jailbreak modes.** Not added, same as always. (The Bold & Creative response style is tone only — bold, playful, creative — under the same limits.)
- **Anything involving payments** — no buying, no payment handling.
- **Sending email.** Some projects send mail from the assistant. Jarvis
  keeps its safer rule: it drafts, Solo sends.
- **Currency conversion and stock/crypto prices.** These need live-rate
  APIs (accounts/keys), so they are recommendations below, not code here.

## Bigger gaps left for Solo to pick from

These are real features in the surveyed projects that were *not* added
automatically, because each needs a choice, an account, an API key, or
hardware:

1. **Live currency conversion + stock/crypto prices** — needs a rates
   provider; some are free with a key.
2. **Translation** — good translation needs an online service or a
   downloaded language model; a small offline word-list would be poor.
3. **OCR (reading text out of images)** — Jarvis's screen helper sees
   screens with a vision model; a dedicated text-from-photo tool is a
   separate pick.
4. **Internet speed test** — needs an extra library and uses real
   bandwidth; easy to add if wanted.
5. **Presentation generation** (text → slides) — a bigger build; Jarvis
   already makes social graphics and documents.
