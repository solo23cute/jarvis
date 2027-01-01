# Merged from Clicker — AI Buddy

On 2026-12-25, Solo asked for Clicker — AI Buddy (`solo23cute/clicker`) and Jarvis
to become **one project, with Jarvis as the home**. This page records what came
over, what was already here, what was deferred, and what was deliberately **not**
ported and why. The clicker repo itself was not changed, archived or deleted —
that only happens if Solo says so after reviewing this merge.

Every ported feature was adapted to Jarvis's own structure (flat modules, a
`TOOLS` dict per module, JSON storage in the assistant data folder) instead of
being dropped in raw, and Jarvis's ask-first safety is unchanged everywhere:
buying, paying, deleting, logging in, and GitHub merge/delete still ask Solo
first. Timers, suggestions and the rest never start work on their own.

## What came over

| # | Feature | Where it lives now | Notes |
|---|---------|--------------------|-------|
| 1 | Windows Speech STT fallback + faster-whisper option | `voice.py` | Listen chain is now Vosk → faster-whisper (if installed) → Windows Speech (built into Windows, offline, no key) → Google. |
| 2 | Free-chat refinements | `free_brain.py` | Pollinations is now primary with model `openai-fast` and the model-rename retry (openai ↔ openai-fast); OVHcloud AI Endpoints added (`gpt-oss-20b`, `Qwen3.5-9B`); Kilo models updated; errors are plain language ("The free chat services are busy right now…") instead of raw status codes. |
| 3 | Timers + Pomodoro | `timers.py` | New `timer` tool (start / pomodoro / list / cancel). A timer is a reminder with kind `timer`, so it fires through Jarvis's existing due-reminder announcer. |
| 4 | Deep-research reports | `research.py` | New `deep_research` tool: several searches via Jarvis's own `web_search`, reads the best pages, saves a Markdown report with source links under `WORKSPACE/Research`. |
| 5 | MCP client + server | `mcp_tools.py`, `mcp_server.py` | New `mcp` tool (list/add/remove servers, list their tools, call them, status). `python mcp_server.py` runs Jarvis itself as an MCP stdio server so other agents can call Jarvis's tools — with Jarvis's own ask-first checks still inside its tools. |
| 6 | Document knowledge base (local TF-IDF RAG) | `knowledge_base.py` | New `knowledge_base` tool: learn text files or pasted text, search them locally, list/delete. Stored as `knowledge_base.json` in the assistant data folder. |
| 7 | Action modes + speed for the desktop agent | `desktop_agent.py` | Modes: `drive`, `guide` (explain only, never clicks/types), `dry_run` (plan only), `background` (background thread). Speed: deliberate / balanced / fast. Set with the new `agent_mode` tool, `--mode`/`--speed`, `JARVIS_AGENT_MODE`/`JARVIS_AGENT_SPEED`, and remembered between runs. |
| 8 | Named agents with own memory + proactive suggestions | `named_agents.py`, `suggestions.py` | New `named_agents` tool (create/list/get/update/delete, per-agent memory, history, own folder under `WORKSPACE/Agents`) and `suggestions` tool (built from today's calendar, reminders and to-dos; accept just hands you the ready prompt — nothing runs by itself). |
| 9 | edge-tts voice catalog + custom voices | `voice.py` | Optional extra speech-out: free Microsoft neural voices (Aria, Jenny, Sonia, Guy, …) via `pip install edge-tts`, chosen with `voice.set_edge_voice(...)` and enabled with `voice.set_tts_engine("edge")` or `JARVIS_TTS=edge`. Needs internet; Piper and your PC's own voices stay as the offline fallback. |
| 10 | Streamer coach | `streamer_coach.py` | New `streamer_coach` tool: remembers your channel profile and gives an honest review, OBS quality tips, a free setup guide and content ideas. |
| 11 | Bluetooth audio check/repair | `bluetooth_audio.py` | New `bluetooth_audio` tool (Windows only): list paired headphones, diagnose (radio, services, adapter, device errors), repair (start services, restart radio, reconnect), connect/disconnect. **Admin caveats:** starting stopped services or restarting a device Windows flags with an error may need Jarvis run as administrator — the messages say when that's the blocker. Forgetting a pairing asks first, like every other delete. |

## What Jarvis already had (not duplicated)

Keyless free chat (`free_brain.py`), Ollama + local model + offline brain,
phone remote with LAN pairing, Call mode, TTS with voice styles incl. Lilbear
Playful, Vosk/Google STT, the hologram orb, screen buddy (Teach/Drive),
read-my-screen / do-what-it-says, drama and rewards modes, GitHub connect,
game creation + level designer + human kit, reminders/to-dos/calendar/memory,
news, weather, web search, Home Assistant and the daily briefing. The port
integrated with these instead of adding second copies (for example, timers ride
the existing reminder store and announcer).

## Deferred (not ported yet, on purpose)

- **Chrome extension / browser tool** — Clicker's browser bridge is a bigger
  surface that deserves its own review pass.
- **Cloudflare "Anywhere" remote tunnel** — it would change Jarvis's LAN-only
  posture for phone remote access. That is a separate decision for Solo, and it
  stays off.

## Deliberately NOT ported

- **Clicker's "guardrail-free mode"** (local models with their guardrails removed) — Jarvis stays
  within the same safety limits as always. Solo already accepted this when the
  merge was first discussed.
- **Clicker's accounts / password vault** — it stores website passwords
  (encrypted, on the PC). That conflicts with Jarvis's never-store-passwords
  rule, so it stays out.
- **Magenta themes and Clicker personas** — Jarvis keeps its Bear Red/Black
  identity and its own voice styles.
- **Clicker's Android app and iPhone PWA** — Jarvis Mobile is the phone app;
  one phone app, not two.

## Tests

`tests/test_clicker_merge.py` covers every ported module (21 tests). Full suite
after the merge: **73 passed, 3 failed** — the same 3 failures exist on
unmodified main (`test_hologram_ball.py::test_orb_frame_renders_each_state`,
`test_quick_commands.py::test_open_allowlist`,
`test_themes.py::test_orb_renders_red_in_bear_theme`), so the merge adds no
regressions.
