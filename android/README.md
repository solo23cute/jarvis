# Jarvis Android app

Hands-free voice is on by default: the app listens, you talk, Jarvis answers out loud and listens again.
Typing is optional. Say "stop listening" or "start listening", or use Settings > Voice > Hands-free talk.
The microphone permission is asked once on first start. Jarvis pauses the mic while it speaks and during calls.

Jarvis is 100% free and open source under the MIT License. No paid APIs, no API keys, no accounts.

`dist/Jarvis.apk` is the Jarvis phone and tablet app. It has its own brain and works without a PC: chat and
voice, reminders, weather, games, building and installing game APKs, publishing to GitHub, and phone control
(tap, swipe, type, open apps, screenshots). A PC link in Settings is optional; it lets you send your work to
your PC and use PC projects and PC tasks.
Download it from the [latest GitHub Release](https://github.com/solo23cute/jarvis/releases/latest/download/Jarvis.apk), or use the copy in `dist/`.

## Install

1. Download `Jarvis.apk` from the release (or copy `dist/Jarvis.apk`) to your phone or tablet and open it. Allow installs from this source when Android asks.
2. Open the Jarvis app. It starts on its own - no PC and no link are needed.
3. Optional: to use a PC too, start Jarvis on your PC (`Jarvis.exe`, or `python server.py --lan`). It prints a link like `http://192.168.1.20:8765/?token=...`. In the app, open Settings, paste that link in **PC address**, and tap **Connect to PC**. Both devices must be on the same Wi-Fi. If the link does not load, check the PC firewall.

## The phone brain (no PC needed)

Jarvis now runs on the phone by itself. The app opens a bundled page with its own brain (`web/core.js`),
so you can talk to it with no PC, no Wi-Fi and no account:
- **Knows you over time:** it remembers your name, what you like, your city, goals and moods from what you
  write or say in chat. The Memory panel shows "day N together", your connection level, facts, reminders,
  to-do and calendar. It learns more each day you talk to it. It only learns from messages you send in the
  app; it does not listen in the background. The mic is on only while you tap it.
- **Emotions and colours:** every reply has an emotion (Happy, Excited, Calm, Thinking, Caring, Gentle,
  Focused, Playful). Jarvis's voice orb and the equalizer bars at the top show red, purple and blue voice
  colours that move like a radio or MP3 player while Jarvis speaks, and the voice pitch and speed follow the emotion.
- **Settings:** your name, Jarvis's name, your city, Jarvis style, colour theme, voice on/off, voice speed
  and pitch, and an optional PC link. Reset memory clears what it knows about you.
- **Assistant on the phone:** reminders (with phone notifications), to-do list, calendar, weather with
  jacket and umbrella advice, time, phone control (tap, swipe, type, open apps and settings, screenshots),
  and simple games you can create on the phone: platformer, endless runner, space shooter, open world
  driving and 3D maze. Made games play in the app and can be saved to Download/Jarvis as one HTML file.
- **Free online AI brain:** for code, writing and general questions the app asks free public AI services
  (several hosts and models, no key, no account). It tries the first one, moves to the next if one is
  busy or rate limited, waits out short limits (a few seconds) and retries, remembers when a service is
  free again, and caches answers for 10 minutes. If no service can answer it falls back to the built-in
  phone brain with a short note and the wait time. It needs only an internet connection, not a PC. It
  even makes a ready stream overlay on the phone when the online brain is not reachable.
- **Build game APKs on the phone:** tap **Install APK** in My games. The app puts the game into the small
  game shell bundled in `web/arcade-data.js`, gives it its own app name and package, signs it with the
  Jarvis game key (`web/apk.js`), and opens the Android installer. No PC and no Android SDK are needed.
- **GitHub on the phone (no key, no token):** Jarvis uses the free `git` and GitHub CLI (`gh`) tools on your
  linked PC. Add the PC link in Settings and run `gh auth login` once on your PC. No key, token or GitHub API
  call is used in the app. In the **GitHub** panel or chat: "list my repos", "work on owner/repo", "read <file>
  in owner/repo" (opens in Code studio), **Push to GitHub** in Code, "fix <file> in owner/repo: <what to
  change>" (Jarvis edits and commits), and "create a repo called my-app". Tap **Publish** in My games, or say
  "publish my game", to create a repo for the game and upload `index.html` and a README.
- **Share your work to the PC:** with the optional PC link set, tap **Send to PC** in My games. The game
  file is saved to the `shared` folder in the PC workspace (`~/jarvis_projects/shared` by default).
- **Guides in the app:** streaming, graphic design, game design and level design guides are bundled in
  `web/knowledge.js`, so the phone answers those questions without a PC.
- **Planner (does a whole job in steps):** a local planner (`web/agent.js`) shows a plan and finishes multi-step jobs on the phone. It is part of Jarvis's brain, not a separate AI, and follows the idea of how Claude and ChatGPT break work into steps (new code, no copied code, no paid API). It makes a podcast episode script (saved to `Download/Jarvis`), writes or sends email and text messages (opens the email or messaging app with the draft), plans your day from your calendar, reminders and to-dos, builds an app and tests it right in the app (saved in Code studio), explains phone setup, and chains tasks with "then" (for example "remind me to stretch in 20 minutes then write an email about lunch").
- **PC clicker (control your PC from the phone):** open the **PC** panel or say "show my PC screen". The clicker has its own voice icon in red, purple and blue, in the PC panel and on the PC button. The app shows your PC screen and sends your taps and clicks back to the PC. Use the buttons for right click, double click, scroll up/down, typing text, and keys (Enter, Esc, Backspace, Tab, Select all, Copy, Paste, Undo, Switch app, Start). It needs the PC link in Settings and the Jarvis PC app running on the same Wi-Fi (`/api/remote/*` in `server.py`, `desktop_remote.py`). The PC needs free `pillow` for the screen and `pyautogui` for mouse and keys. The idea follows the open-source SkyDrive and Roami projects, built new with free tools.
- **Optional PC link:** add the PC address in Settings to also use PC projects, PC tasks, Send to PC, the PC clicker, and GitHub repo work (free git tools on the PC, no key).

## What the app can do on your phone

- **Jarvis looks and talks like a voice:** a living voice orb sits at the top of the screen. It is made of
  red, purple and blue light with a ring of sound waves. It breathes when calm, swirls when it thinks,
  turns red when it listens and sings when Jarvis talks. The header orb and equalizer bars use the same
  voice colours. The screen is dark and clean, custom built for Jarvis in the simple style of the Roami
  app. Settings > Colors has 12 themes: Neon, Sunset, Ocean, Forest, Mono, Aurora, Cherry, Ember, Royal,
  Ice, Gold and Night. The app icon is the same voice orb with a white sound wave. The **Stream** panel gives step-by-step setup help for Twitch, YouTube
  and TikTok, a free multistream plan, and (with the free online brain, or a ready template offline)
  stream titles, descriptions, tags and scripts.
- **Code studio:** open the **Code** panel to write code on the phone, with several projects and files,
  a code editor, **Run** (shows HTML pages in the app), **Save**, **Install APK** (turns the HTML app
  into its own Android app), **Publish** and **Send to PC**. Tap **Jarvis writes**, ask for any app or
  game, and Jarvis writes the code into the editor. Code replies from chat have an **Open in Code** button.
- **Jarvis plays games for you:** tap **Jarvis plays** in My games, or say "play my game for me". Jarvis
  opens the game and plays it with the game's own controls. Tap **Close** to take back control.
- **Show me how:** say "show me how to connect to Wi-Fi" or "show me how to save battery". Jarvis opens
  the right settings page and tells you the steps.

Open the **Phone** panel in the app to check the switches below.

- **Talk and listen:** Jarvis speaks with the phone's text-to-speech voice, and the mic button uses Android speech recognition. Works without HTTPS.
- **Reminders and alerts:** due reminders show as phone notifications, speak, and vibrate.
- **Phone control** (tap **Enable phone control** once, then turn on **Jarvis phone control** in Android
  Settings > Accessibility): Jarvis can tap, swipe, press Back/Home/Recents, type text, open apps and take a
  screenshot. Ask in chat, for example "open YouTube on my phone" or "tap 540 1200". Phone control only acts
  when you ask. It uses an Android Accessibility Service, so Android shows a warning when you turn it on.
- **Install game APKs on the phone** (tap **Allow installs** once, then allow "install unknown apps" for Jarvis):
  in **My games**, tap **Install APK** to build and install the game on your phone, with no PC. The first time, Android
  asks you to confirm the install. Each game installs as its own app with its own name and package, so several
  games stay installed side by side. Rebuilding the same project updates that game only.
- **Save files:** tap **Save** in My games to put the project zip in `Download/Jarvis` on your phone.
- **Calls from Jarvis:** ask Jarvis to "call me on my phone". The phone rings with a call screen and Jarvis speaks the message. This is free and needs no phone number, SIM credit, account or key. It works inside this app over Wi-Fi (or with no PC at all when the phone brain starts the call). Scheduled calls ("call me in 10 minutes") ring at that time.
- **Open settings:** in the **Phone** panel tap **Bluetooth settings**, **Wi-Fi settings**, **Sound settings** or **Battery settings**, or ask Jarvis to open a settings page (bluetooth, wifi, sound, display, battery, location, data, apps, storage, airplane, accessibility).
- **Play games:** tap **Play** in My games to run the game inside the app. The games list has one-tap asks for a platformer, endless runner, shooter, open world driving game or 3D maze, and an **Install my game** ask. Jarvis can also drive the phone (tap, swipe) to play for you while phone control is on. Say "play <app name>" to open any installed game or app, and "list apps on my phone" to hear what you have. Ask for any other kind of game (puzzle, racing, card, quiz) and Jarvis writes it as one HTML file with the free online brain.
- **Phone clicker (SkyDrive-style on the phone itself, no PC link):** say "show my phone screen" or open the **Phone** panel. Jarvis shows a live picture of this phone's screen (Android 11+), and you tap the picture to tap the phone at that spot. Buttons give Back, Home, Recent apps, typing, and word buttons that tap any visible word. Works on all your apps, on the phone alone.
- **Phone agent (with consent prompts):** say "take over my phone and <task>" or "phone agent <task>". Jarvis reads the screen words, asks the free brain for one small step at a time (offline it can open an app or go back), shows a consent dialog before every step (Allow once, Always allow, Cancel) and has a Stop button. It does not buy, pay, delete or change passwords; it asks you instead.
- **Craft anything offline:** with no internet Jarvis builds a working calculator, notes app, to-do list, stopwatch, quiz or web page from its own offline builder (`web/craft.js`) and opens it in the app. With internet the free brain builds any legal app, game, tool or script. "Reverse engineer <idea> for mobile" makes a new, original mobile version with new code, name and art.
- **Consent prompts:** Jarvis asks first before sending a text, opening the email or messages app to send, installing an APK, creating or pushing to a GitHub repo, and before each phone-agent step. Choices: Allow once, Always allow (saved for that kind of step) or Cancel.
- **Screen control by name:** with phone control on, say "read my screen" and "tap Send" (or any word or button you can see).
- **Phone calendar:** say "sync my phone calendar" or tap **Sync phone calendar** in the Phone panel. Jarvis reads your phone calendar events into your plan, and events you add to Jarvis ("add study time to my calendar at 6pm") go into your phone calendar. It asks for calendar permission the first time.
- **Texts (SMS):** say "read my texts", "read my texts from Mom", or "reply to Mom that I will call later". "Answer my texts" lets Jarvis read the newest text, write a reply and send it. Used only when you ask. It asks for the SMS and Contacts permissions the first time.
- **Calls from Jarvis:** say "call me" for an instant in-app call, or "call me in 10 minutes about homework" / "call me at 6pm to remind me to study" to schedule a call. Say "answer calls for me" to turn auto-answer on (Jarvis taps Answer on a ringing call while phone control is on). This is best effort and depends on the phone maker. Say "stop answering calls" to turn it off.
- **Lock and power:** say "lock my phone" to lock the screen. Say "restart my phone" or "turn off my phone": Android does not let a normal app do that by itself, so Jarvis opens the power menu (Android 12+) where you tap Restart or Power off.
- **Awards app advice:** open your awards or rewards app and say "help me with my awards app". Jarvis reads the screen (when phone control is on) and gives free, legal tips to get more. It never suggests cheating or breaking app rules.
- **Phone details:** ask Jarvis about your phone (model, Android version, battery, screen, permissions).
- **Streaming:** the **Stream** panel gives one-tap asks for overlays, thumbnails, titles, a free multistream plan, and step-by-step setup for Twitch, YouTube and TikTok.

You do not need a PC. The brain, games, APK builds, GitHub publish and guides all work in the app on the
phone or tablet. The optional PC link only adds Send to PC, PC projects and PC tasks.

## How the pieces fit

- `android/app/src/main/java/com/freebuff/jarvis/MainActivity.java`: the WebView screen.
- `PhoneBridge.java`: JavaScript bridge `window.JarvisPhone` (speech, notifications, files, install, drive, apps list, screen text, calendar, contacts, SMS, auto-answer, power menu).
- `JarvisAccessibilityService.java`: phone control, tap by text, screen text reading, auto-answer and screenshots.
- `JarvisFilesProvider.java`: hands the APK file to the Android installer.
- `android/arcade/`: the tiny game shell. `bash android/build_apk.sh` builds it into `android/arcade-template.apk`,
then runs `apk_builder.py --phone-data` to write `web/arcade-data.js` (the shell, key and certificate as text)
and bundles the guides into `web/knowledge.js`.
- `web/apk.js`: the phone APK builder. It does the same job on the phone: puts the game into the shell, gives it
  its own package name and app name (rewrites the binary manifest and resource table in JavaScript) and signs it
  (APK Signature Scheme v2). No PC and no Android SDK are needed.
- `apk_builder.py`: the same builder on the PC. The signing key is `android/arcade-key.pem`.
- `web/github.js`: lists, reads, edits, commits and creates GitHub repos and publishes games through the PC's free git tools. No key or token in the app.
- `web/craft.js`: the offline craft builder (calculator, notes, to-do, stopwatch, quiz, web page) used when the free online brain cannot answer.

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
