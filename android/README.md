# Jarvis Android app

Hands-free voice is on by default: the app listens, you talk, Jarvis answers out loud and listens again.
Typing is optional. Say "stop listening" or "start listening", or use Settings > Voice > Hands-free talk.
The microphone permission is asked once on first start. Jarvis pauses the mic while it speaks and during calls.

Jarvis is 100% free and open source under the MIT License. No paid APIs, no API keys, no accounts.

`dist/Jarvis.apk` is the Jarvis phone app. It opens the Jarvis web app that runs on your PC, full screen,
and adds phone powers: talk and listen, notifications, save files, install game APKs, and phone control
(tap, swipe, type, open apps, screenshots).
Download it from the [latest GitHub Release](https://github.com/solo23cute/jarvis/releases/latest/download/Jarvis.apk), or use the copy in `dist/`.

## Install

1. Download `Jarvis.apk` from the release (or copy `dist/Jarvis.apk`) to your phone and open it. Allow installs from this source when Android asks.
2. Start Jarvis on your PC (`Jarvis.exe`, or `python server.py --lan`). It prints a link like
   `http://192.168.1.20:8765/?token=...`.
3. Open the Jarvis app. Type that link and tap **Connect**. The app saves the link for next time.
4. The phone and the PC must be on the same Wi-Fi. If the link does not load, check the PC firewall.

## The phone brain (no PC needed)

Jarvis now runs on the phone by itself. The app opens a bundled page with its own brain (`web/core.js`),
so you can talk to it with no PC, no Wi-Fi and no account:
- **Knows you over time:** it remembers your name, what you like, your city, goals and moods from what you
  write or say in chat. The Memory panel shows "day N together", your connection level, facts, reminders,
  to-do and calendar. It learns more each day you talk to it. It only learns from messages you send in the
  app; it does not listen in the background. The mic is on only while you tap it.
- **Emotions and colours:** every reply has an emotion (Happy, Excited, Calm, Thinking, Caring, Gentle,
  Focused, Playful). The orb and the equalizer bars at the top change colour like a radio or MP3 player
  while Jarvis speaks, and the voice pitch and speed follow the emotion.
- **Settings:** your name, Jarvis's name, your city, Jarvis style, colour theme, voice on/off, voice speed
  and pitch, and an optional PC link. Reset memory clears what it knows about you.
- **Assistant on the phone:** reminders (with phone notifications), to-do list, calendar, weather with
  jacket and umbrella advice, time, phone control (tap, swipe, type, open apps and settings, screenshots),
  and simple games you can create on the phone: platformer, endless runner, space shooter, open world
  driving and 3D maze. Made games play in the app and can be saved to Download/Jarvis as one HTML file.
- **Optional PC link:** add the PC address in Settings to also use the full AI chat, coding, GitHub work,
  building game APKs (Install APK) and the PC tools. Without the link the app stays on the phone brain.

## What the app can do on your phone

Open the **Phone** panel in the app to check the switches below.

- **Talk and listen:** Jarvis speaks with the phone's text-to-speech voice, and the mic button uses Android speech recognition. Works without HTTPS.
- **Reminders and alerts:** due reminders show as phone notifications, speak, and vibrate.
- **Phone control** (tap **Enable phone control** once, then turn on **Jarvis phone control** in Android
  Settings > Accessibility): Jarvis can tap, swipe, press Back/Home/Recents, type text, open apps and take a
  screenshot. Ask in chat, for example "open YouTube on my phone" or "tap 540 1200". Phone control only acts
  when you ask. It uses an Android Accessibility Service, so Android shows a warning when you turn it on.
- **Install game APKs** (tap **Allow installs** once, then allow "install unknown apps" for Jarvis):
  in **My games**, tap **Install APK** to build and install the game on your phone. The first time, Android
  asks you to confirm the install. Each game installs as its own app with its own name and package, so several
  games stay installed side by side. Rebuilding the same project updates that game only.
- **Save files:** tap **Save** in My games to put the project zip in `Download/Jarvis` on your phone.
- **Calls from Jarvis:** ask Jarvis to "call me on my phone". The phone rings with a call screen and Jarvis speaks the message. This is free and needs no phone number, SIM credit, account or key. It works inside this app over Wi-Fi (or with no PC at all when the phone brain starts the call).
- **Open settings:** in the **Phone** panel tap **Bluetooth settings**, **Wi-Fi settings**, **Sound settings** or **Battery settings**, or ask Jarvis to open a settings page (bluetooth, wifi, sound, display, battery, location, data, apps, storage, airplane, accessibility).
- **Play games:** tap **Play** in My games to run the game inside the app. The games list has one-tap asks for a platformer, endless runner, shooter, open world driving game or 3D maze, and an **Install my game** ask. Jarvis can also drive the phone (tap, swipe) to play for you while phone control is on.
- **Phone details:** ask Jarvis about your phone (model, Android version, battery, screen, permissions).
- **Streaming:** the **Stream** panel gives one-tap asks for overlays, thumbnails, titles, a free multistream plan, and step-by-step setup for Twitch, YouTube and TikTok.

The phone does **not** run the AI model itself. Chat, coding, building the game and the game APK all run on
your PC; the phone app shows the result and runs phone actions. Your PC must be on and reachable.

## How the pieces fit

- `android/app/src/main/java/com/freebuff/jarvis/MainActivity.java`: the WebView screen.
- `PhoneBridge.java`: JavaScript bridge `window.JarvisPhone` (speech, notifications, files, install, drive).
- `JarvisAccessibilityService.java`: phone control and screenshots.
- `JarvisFilesProvider.java`: hands the APK file to the Android installer.
- `android/arcade/`: the tiny game shell. `bash android/build_apk.sh` builds it into `android/arcade-template.apk`.
  `apk_builder.py` on the PC puts a project's `play/index.html` into the shell, gives it its own package name and app name (it rewrites the binary manifest and resource table in pure Python, so no Android SDK is needed), and signs it (APK Signature Scheme v2),
  so no Android SDK is needed to make game APKs. The signing key is `android/arcade-key.pem`.

## Notes

- The APK is self-signed. Keep `android/jarvis-release.keystore` (password `jarvis123`) so future builds
  install as an update over the old app.
- Voice input uses the phone's speech recognition (Google), which may send audio to Google.
- Screenshots need Android 11 or newer.

## Rebuild the APK without Android Studio

You need JDK 17+, Android SDK command-line tools, `platforms;android-34`, `build-tools;34.0.0`, Pillow and zip:
```
export JAVA_HOME=/path/to/jdk-17
export ANDROID_HOME=/path/to/android-sdk
python3 -m pip install pillow
bash android/build_apk.sh        # builds dist/Jarvis.apk and android/arcade-template.apk
```
The app source is in `android/app/src/main`.

## Optional: Trusted Web Activity with HTTPS (Bubblewrap)

The original method uses a Chrome Trusted Web Activity and needs HTTPS from your PC (Tailscale, free):
```
tailscale cert your-pc.your-tailnet.ts.net
python server.py --lan --cert your-pc.your-tailnet.ts.net.crt --key your-pc.your-tailnet.ts.net.key
npm i -g @bubblewrap/cli
mkdir jarvis-android && cd jarvis-android
bubblewrap init --manifest=https://your-pc.your-tailnet.ts.net:8765/manifest.json
bubblewrap build
```
To hide the browser bar, create `web/assetlinks.json` with your package name and the SHA-256 fingerprint
Bubblewrap prints:
```json
[{
  "relation": ["delegate_permission/common.handle_all_urls"],
  "target": {
    "namespace": "android_app",
    "package_name": "com.yourname.jarvis",
    "sha256_cert_fingerprints": ["AA:BB:...your fingerprint..."]
  }
}]
```
