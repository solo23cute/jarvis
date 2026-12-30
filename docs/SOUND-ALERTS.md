# Household sound alerts

Jarvis listens at home and says important sounds out loud — built for a
household where hearing "the doorbell rang" matters more than seeing a
notification.

## What it recognises

| Sound | Spoken alert |
|---|---|
| Smoke alarm | "That sounds like a smoke alarm. Please check it right away." |
| Doorbell | "I heard the doorbell." |
| Knocking | "I heard knocking at the door." |
| Crying | "I hear crying — it sounds like a baby crying." |
| Dog barking | "I hear a dog barking." |
| Anything else loud | "I heard a loud sound." |

## How it works

- **On-device and free.** The microphone is read locally (PyAudio), the
  audio is analysed in the same process, and nothing is recorded, stored
  or sent anywhere. No account, no service, no API key.
- **Off until turned on.** Listening starts only when Solo asks
  (`sound_alert_listen`). The master switch lives in
  `~/.jarvis/sound_alerts.json` (override with
  `JARVIS_SOUND_ALERTS_SETTINGS`).
- **Simple, honest classification.** Each quarter-second of audio becomes
  a few numbers — loudness, dominant pitch, how pure/tonal it is, how
  harsh it is, and the burst pattern inside the event (measured on
  sixteenth-second sub-blocks so short gaps still count). A small set of
  original rules maps those numbers to the sounds above: a high steady
  beeping tone is a smoke alarm, two stable mid tones are a doorbell,
  short low thumps are knocking, a wandering wail is crying, repeated
  harsh bursts are barking. Anything loud that matches nothing is
  reported honestly as a loud sound.
- **Not a safety device.** It catches clear, typical examples. It does
  not replace a real smoke alarm, and a missed sound is always possible —
  quiet, muffled or unusual sounds may be logged as a generic loud sound
  or missed entirely.
- **Cooldowns and quiet hours.** Each sound waits before it may speak
  again (60 s by default, 30 s for a smoke alarm). During optional quiet
  hours everything is only logged — except a smoke alarm, which always
  speaks.

## Tools

- `sound_alert_status` — on/off, categories, quiet hours, latest sounds.
- `sound_alert_listen(on)` — start or stop listening.
- `sound_alert_recent(count)` — the latest sounds heard, newest first.

Every heard sound is kept in a short in-memory log (last 50) with whether
it was spoken or only logged, so nothing nags twice and nothing is lost
silently either.
