# OBS Voice Control

Jarvis can drive OBS Studio by voice for Solo's streams — start and stop
the stream, start and stop recording, switch scenes, and mute or unmute
sources like the mic — through OBS's own built-in WebSocket server.

Free by construction: OBS 28 and newer ship the WebSocket server inside
OBS itself. No plugin, no account, no API key, nothing paid. The client
in `obs_control.py` is an original implementation written on the Python
standard library only (RFC 6455 framing plus the obs-websocket v5
identify/auth handshake) — it does not need any third-party websocket
package.

## What Solo can say

- "Jarvis, start the stream" / "stop the stream"
- "Start recording" / "stop recording"
- "Switch to the game scene" (Jarvis reads the scene list and matches
  the name; ask "what scenes do I have?" for the list)
- "Mute my mic" / "unmute the game sound" / "toggle the mic"

Tools: `obs_status`, `obs_start_stream`, `obs_stop_stream`,
`obs_start_recording`, `obs_stop_recording`, `obs_list_scenes`,
`obs_switch_scene`, `obs_mute`, `obs_toggle_mute`, `obs_setup`.

## One-time setup on Solo's PC

1. Open OBS. Go to **Tools → WebSocket Server Settings**.
2. Tick **Enable WebSocket server**. Leave the port at **4455**.
3. Tick **Enable Authentication** and set a password. This password is
   the lock on the door — anyone on the same Wi-Fi who had it could
   drive the stream, so it matters.
4. Tell Jarvis the settings by **typing** them (never out loud — a
   spoken password can be overheard and can land in logs):
   ask Jarvis to run `obs_setup` with the host (`localhost` when Jarvis
   and OBS are on the same PC), port 4455, and that password.
   Jarvis saves them in `~/.jarvis/obs.json` on that PC and tests the
   connection right away.

The password lives only in that local settings file. It is never
committed to the repo, never printed in tool answers, and never logged
by the OBS module.

## How it works

Jarvis keeps one connection to OBS. On connect he answers OBS's Hello
with an Identify message, proving he knows the password using OBS's own
challenge/response math (SHA-256, the password itself never crosses the
wire). Each voice command becomes one request — `StartStream`,
`SetCurrentProgramScene`, `SetInputMute`, and so on — and Jarvis speaks
OBS's answer back in plain words. If OBS is closed, the password is
wrong, or the connection drops, the tools say so in a plain sentence
instead of failing with a technical error.

## Honest limits

- **OBS must be open**, with the WebSocket server switched on, on the
  same PC (or a PC Jarvis can reach on the home network). Jarvis cannot
  start OBS itself with this build.
- This build is **tested against a fake OBS server** in the test suite
  (`tests/test_obs_control.py`) that speaks the real protocol, including
  real authentication. **The first run against Solo's real OBS on her
  PC is still owed** — that together-test is the remaining proof.
- One request at a time: Jarvis asks OBS one thing, waits for the
  answer, then asks the next. That is plenty for voice control.
- Scene and source names must match what OBS has. Jarvis lists them and
  matches names case-insensitively, but a scene called "Game!!" will
  not match "game scene" wordplay — he will read the real list back.
- The stream key, overlays and everything else in OBS stay exactly as
  Solo set them. Jarvis only presses the buttons listed above.
