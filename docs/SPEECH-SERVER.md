# Speech server — one speech server for the whole house

Solo's Jarvis-others research (2026-12-30, top-5 #5) took the
Speaches pattern (MIT): one local service that is simply "Jarvis's
ears and mouth", behind the same OpenAI-style API shape the brain
connector already speaks — but for speech. Re-engineered here in
original code (`speech_server.py`); Solo approved the build on
2026-12-31.

## The API

```
GET  /v1/models                 what ears and mouths are live
POST /v1/audio/transcriptions   audio in  -> {"text": ...}
POST /v1/audio/speech           {"input": text, "persona": id} -> WAV
```

Transcriptions accept a multipart `file` part (the OpenAI shape) or
a JSON body with a base64 `audio` field. Speech replies are
performed through the persona's **voice-delivery plan**
(`docs/VOICE-DELIVERY.md`): segments are synthesised one by one and
joined, with real silence where a `[sigh]` / `[laugh]` pause lands,
so a persona sounds like itself on every device.

Run it:

```
python speech_server.py            # loopback only, port 8642
python speech_server.py --lan      # phone/tablet on the house Wi-Fi
```

Loopback is the default. `--lan` (or `JARVIS_SPEECH_SERVER_LAN=1`)
binds the whole LAN on purpose — it is Solo's call, made out loud,
never a silent default. Clients use `JARVIS_SPEECH_SERVER`
(default `http://127.0.0.1:8642/v1`).

## Engines are pluggable — and never faked

The server registers only what the machine actually has:

- **Ears:** faster-whisper, then Windows Speech — the same local
  options `voice.listen()` already uses.
- **Mouths:** Piper (when a voice model is configured), then
  pyttsx3-to-file.

`/v1/models` lists exactly those. With none installed, the speech
endpoints answer **503 with a plain message naming what is
missing** — never a fake transcript, never silent fake audio.
Install faster-whisper + a Piper voice on the PC (the same pair the
Video Studio notes name) and the same server serves real speech
with no code change.

## Tools

- `speech_server_status` — ears/mouths actually installed, and
  whether the server is answering.
- `speech_server_say` — say a line through the house voice;
  honest when the server is not running.

Tests: `python -m pytest tests/test_speech_server.py` — the API is
exercised over real HTTP on an ephemeral port with a fake engine
injected through the module's test seam, plus the no-engine 503
path against the real (empty) registry.
