# Live Screen Watch

Jarvis can look at Solo's PC screen — when she asks, and only when she
asks — and describe what is there, or keep watch for one named thing and
speak up the moment it appears.

- "Jarvis, what's on my screen?" — one look, one description.
- "Jarvis, watch my screen and tell me when the download finishes." —
  a watch session: Jarvis checks every little while, says it out loud
  the moment it happens, and the watch ends.
- "Stop watching" ends a session at any moment. "Are you watching my
  screen?" always gets a plain answer.

Tools: `screen_look`, `screen_watch_start`, `screen_watch_stop`,
`screen_watch_status`. Free and local only — capture and description
reuse the repo's own `jarvis_vision.py` and the local vision model in
Ollama on Solo's PC. No cloud vision, no keys, nothing paid, nothing
uploaded.

## The privacy rules (these are the feature)

- **Never on his own.** Jarvis looks only when Solo asks for a look, or
  inside a watch session Solo explicitly started. There is no
  background mode, no "check in now and then", no silent watching.
- **Nothing leaves the PC.** Screenshots go to the local vision model
  on the same machine and nowhere else.
- **Nothing is kept.** Frames live in memory for the moment of the
  check and are then gone. The single exception is
  `screen_look(keep=True)` — when Solo asks to keep the picture, it is
  saved to the usual screenshot folder and Jarvis says where.
- **No secret state.** A watch announces itself out loud when it
  starts and when it stops, `screen_watch_status` always answers
  plainly, and the session state is mirrored to
  `~/.jarvis/screen_watch.json` on the PC, where Solo can look at it
  any time.

### The indicator

While a watch runs, three things say so: Jarvis's spoken announcement
at the start, the status tool's answer, and the state file above. The
planned on-screen indicator for Solo's PC is a small always-on-top
badge in Jarvis's own window — "WATCHING YOUR SCREEN — say 'stop
watching' to end it" — shown for exactly the life of the session. That
badge is a concept in this build, not a finished piece: the spoken
announcement, status answer and state file are what ship here, and the
badge belongs with the Jarvis window work. Nothing about a watch is
ever hidden either way.

## How it works

`screen_look` grabs one frame with `jarvis_vision.capture_screen()` and
asks the local vision model about it. A watch session repeats that on
an interval Solo can set (5–300 seconds, 20 by default) with one
narrow question — "has this happened: …? answer YES or NO first" — so
the small local model has an easy job. A YES speaks the alert and ends
the watch. Three failed checks in a row (no display, model down) also
end it, with the reason kept for the status answer.

## Honest limits

- **The local vision model is small.** It is good at "a game menu is
  open", "the download bar looks full", "there is an error box". It is
  not good at reading small text exactly, telling similar screens
  apart, or fine detail. Treat its answers as a helpful glance, not a
  reading.
- **This VM cannot prove the real thing.** This build was tested with
  fake frames in a headless Linux VM (no real display, software
  rendering only). Capture on a real Windows desktop, at real
  resolutions, with the real Ollama vision model, is a different
  environment — **the first real test on Solo's PC is still owed**,
  together, the same as the other device tests.
- A watch checks on an interval, so "the moment it appears" means
  "within one interval of it appearing".
- One watch at a time, for one named thing. Vague conditions ("tell me
  when something interesting happens") will get vague judging — the
  narrower the thing, the better this works.
- Jarvis can only see the main display, the same limit as the existing
  screen helper.
