# Notifications Read Aloud

Jarvis reads Solo's phone notifications and messages aloud in his own
voice, and takes replies by voice. Free and local: the phone and the PC
talk over the home Wi-Fi, speech is Jarvis's existing free local voice
(Piper first, then the computer's own voices), and listening uses the
free local dictation backends (Vosk, faster-whisper, Windows Speech).
No service, no API key, no cost. Original implementation.

## How it flows

1. On the phone, `JarvisNotificationListener` (an Android
   NotificationListenerService) sees each new notification.
2. It POSTs the app, title, text and time to the PC server at
   `/api/phone/notifications` (same token check as the rest of the
   phone bridge, same Wi-Fi).
3. On the PC, `notifications_aloud.py` queues the notification under
   Solo's rules and, when allowed, speaks it on arrival through
   `voice.speak`.
4. Anything not spoken waits in the queue until Solo asks
   ("read my notifications").

## Solo's controls (tools)

- `notifications_status` — on/off, per-app choices, quiet hours, how
  many are waiting.
- `notifications_mode` — master on/off; mute or unmute one app
  ("mute WhatsApp" queues it silently, "speak WhatsApp" restores it);
  set or clear quiet hours.
- `read_notifications` — speak everything waiting (or one app's),
  marking it heard.
- `reply_by_voice` — reply to the latest message by talking; Jarvis
  listens, then hands the reply to the phone to deliver.

Settings live in `~/.jarvis/notifications.json` (env override
`JARVIS_NOTIFICATIONS`). **Off by default**: while off, notifications
the phone posts are dropped, never stored. Duplicates of the same
notification inside two minutes are counted, not repeated. Quiet hours
queue silently — nothing is blasted out when they end.

## Honest limits — read before relying on this

- **The phone side needs a real-phone test.** The listener service is
  written and registered in the manifest, but it has not run on a real
  phone yet. It also needs a rebuilt APK installed, and Solo must grant
  "Notification access" to Jarvis in Android Settings (Settings → Apps
  → Special app access → Notification access) — Android never grants
  that silently, by design.
- **Voice replies are captured, not yet delivered.** Pressing another
  app's notification Reply button from the Jarvis app is not wired up
  in the current phone build. Today `reply_by_voice` hears the reply,
  tries the phone bridge, and reports plainly that the phone could not
  deliver it; the reply text stays saved with the notification so
  nothing is lost. It never claims a reply was sent when it was not.
- **Arrival announcements need the PC on and Jarvis running**, with
  the phone on the same Wi-Fi. Notifications posted while the PC is
  off are not forwarded later.
- Ongoing notifications (music players, navigation, calls in progress)
  are not forwarded by the phone listener at all.
- Read-aloud uses the PC's speakers via Jarvis's voice. The phone does
  not speak them itself.
