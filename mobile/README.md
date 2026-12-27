# Jarvis Mobile 🐻

Solo's Jarvis on the phone — the **same Bear Red/Black cockpit HUD** as the desktop app
(top bar, // SYSTEM, // SUBSYSTEMS, glowing orb with 72-bar waveform, // SESSION,
 // DIRECTIVES, // QUICK COMMANDS, // DIALOGUE TERMINAL), rebuilt for touch.
Theme button cycles Bear Red/Black → Classic Cyan → Violet, like desktop.

**Android 7–16** (`minSdk 24`, `targetSdk 35`), phones and tablets incl. Tab 3 / A14 / A17 / Tab A9.
Pure Java + one bundled HTML asset. No dependencies, no accounts, no API keys.

## What it does

- **Voice + typing** — Android speech recognition and text-to-speech, big Talk button.
- **Commands** — time, date, joke, coin, dice, calculator, battery, flashlight, vibrate,
  weather, news, YouTube/Twitch, search, maps, open apps by name, dialer / SMS / email
  drafts (you press send/call), phone settings pages, alarms, reminders with notifications.
- **Memory** — remember / todo / note, daily briefing, stored on the phone only.
- **Coding help** — explain code in plain words, fix hints, write starter code. Never runs your code.
- **Create games by voice** — say “create a candy runner game”. Templates: endless runner,
  space shooter, clicker, catch, quiz, maze, and a **humanized 3D city** (Armyverse-style:
  streets, textured enterable buildings, cars, walking people with faces/hair/clothes you can
  talk to — stylized, original code, not photoreal). Play in-app, copy/share code, **export**
  the game file, or **install** it: Jarvis asks your permission, saves the game, and Android
  prompts to pin it to your home screen with its own icon. “Allow installs…” opens Android's
  install-permission screen. (On-phone APK re-signing is not faked; export gives you the file
  to package/share.)
- **Level designer — all genres** — 28 genres/types (runner, platformer, puzzle, racing, RPG,
  open world/life sim, shooter, tower defense, strategy, horror, stealth, sports, rhythm,
  tycoon, farming, pet care, board/card, quiz, maze, fighting, survival, sandbox, educational,
  boss, time trial, collectathon, story…) × 16 themes, in-level designs with a secret route.
- **🎮 Game autoplay (single-player only)** — turn on the **Jarvis Autoplay** accessibility
  service (Android asks your permission; turn it off any time). Pick a game, a play style,
  and a session length **from 1 minute to 2 hours — you choose** (always over 45 seconds).
  Jarvis **learns each game**: visible words, buttons that worked, safe tap spots; profiles
  persist per game. A red **STOP** button overlays the game for the whole session.
  Jarvis **refuses online / multiplayer / ranked / competitive** play (no cheating) and never
  taps buy / pay / delete / login / password controls.
- **🐻 Bear Den Store inside Jarvis** — Solo's personal free store for your devices:
  Puffle Rush, Candy Rush, SpriteHollow, Armyverse, PolyForge, Jarvis — all FREE with
  download links — and **every game you create is auto-added** to your store to play/install.

## Build

Open `mobile/` in Android Studio, or with Gradle 8.9 + JDK 17:

```
cd mobile && gradle assembleDebug
```

APK: `app/build/outputs/apk/debug/app-debug.apk`. Install it, allow the microphone,
and (only if you want autoplay) turn on **Settings → Accessibility → Jarvis Autoplay**.

## Honest limits

- Autoplay reads screen words/buttons; games drawn entirely as canvas/WebGL with no
  accessibility labels get gentle exploration taps/swipes instead of smart play.
- Created games are single-file HTML games; install pins them as home-screen apps.
- Weather/news/search open the web; the brain itself works offline.

## 🐻 Jarvis Agent — games first, apps too (v1.1.0)

Feature-inspired by open-source phone agents; all code here is original.

- **Floating capsule in games** (accessibility overlay, permission-gated): tap
  **🐻 Jarvis** for **Ask screen** + **hold-to-talk**, live progress text, and
  **■ STOP** that always works.
- **Ask about this game screen** — reads only the *visible words* when you tap
  (no screenshots, no hidden background capture) and answers questions like
  "what level am I on?" Canvas-only games with no labels say so honestly.
- **Game goals Solo chooses** — grind / collect / level up / learn, 5 min–2 hours,
  single-player only; refuses online/multiplayer/ranked/competitive autoplay.
- **Scheduled / conditional sessions** — in N minutes, once or daily, only while
  charging or above a battery level; unmet conditions skip and log, never force.
- **Skills + progress report** — finished sessions/tasks save what worked as a
  reusable skill; task history shows every run and its result.
- **App tasks too (secondary)** — step-limited (max 30) button sequences, with
  **ask-before buy/pay/send/delete/login** and **banking/payment apps blocked**
  by default (plus your own blocked list). Scheduled tasks never do risky steps.
- **Memory & preferences editor**, browser search/open tasks, file summarize +
  number chart (pick a text/CSV file or paste), and call-log summary (counts
  only, permission asked first).
- **Bring your own model (optional)** — endpoint/model name remembered; the
  **key is session-only and never saved** to storage.

Permissions Solo turns on: microphone (talk), notifications (reminders/tasks),
**Accessibility → Jarvis Games + Agent** (capsule/autoplay/app tasks), call log
(only for call summary), install permission (only for created games).

## 💻 Tablet to computer + 🐻💅 Lilbear Playful voice (v1.2.0, remembered pairing v1.2.1)

**Connect tablet → computer (same WiFi only, no cloud):**
1. Open Jarvis on the computer. At the bottom it shows
   `Tablet link (same WiFi): IP 192.168.x.x   Pairing code: 123456`.
2. On the tablet open Jarvis Mobile → **💻 Computer** tab.
3. Type the computer IP and the 6-number pairing code, tap **Connect to computer**.
4. Send commands: open YouTube/Twitch/notepad, volume up/down, mute, next song,
   pause music, screenshot, computer status, or "say hello".
   Lock/screenshot ask you to confirm first; shutdown/delete/buy/pay/login and
   type/click control are refused from the tablet.
5. **Connect only once — Jarvis remembers you (v1.2.1):** after pairing, the
   computer saves a hash of the tablet's token and the tablet saves the
   connection, so Jarvis Mobile auto-reconnects on the same WiFi with **no
   code again**, even after Jarvis/the computer restarts. **Disconnect
   (remember me)** is temporary. **Forget this computer** (tablet) or
   **Forget tablets** (desktop) unpairs for good; the desktop **New pairing
   code** button only changes the code for pairing new tablets.

**Voice style:** pick **🐻💅 Lilbear Playful — warm, upbeat, sassy** in the
voice-style list (or say "voice style lilbear"). Original pitch/speed preset
plus playful reply flavour; Jarvis remembers your choice. Desktop Jarvis has
the same preset via the **Voice style** button (Bear → Anime → Lilbear Playful).

## 📞 Call Jarvis + 👤 real humans + 🔊 read screen (v1.3.0)

- **Call Jarvis:** tap **📞 Call Jarvis** for a continuous phone-call-style
  voice conversation in the playful lilbear voice — talk, Jarvis answers,
  then listens again. **Mute**, **✋ Interrupt** and **📴 End call** controls;
  say "bye" to hang up. Desktop Jarvis has the same Call/Mute/Interrupt/End.
- **Real human characters in created games:** pick **Real human characters
  3D** (or ask for a human/realistic game) — real rigged woman/man models
  (MakeHuman **CC0**, see `human_kit/ASSETS-LICENSE.md`), customize skin,
  hair, top, shoes/feet and body/height, Idle/Walk/Run, NPCs to talk to.
  Desktop `games.make_page("human3d", ...)` embeds the same kit.
- **Read my screen / do what it says:** Agent tab or capsule **🔊 Read**
  reads visible screen words aloud slowly; **✅ Do it** follows a clear
  on-screen "tap X" instruction only after asking you (risky steps flagged),
  never in blocked banking/payment apps. Needs Accessibility permission.

- **Screen buddy (original, red/black bear):** capsule **👉 Point** circles/
  arrows/highlights what you name; say "point at Play", "click Play"
  (asks first, risky flagged), "type hello", "go back/home"; **🎙 Dictate**
  types into the focused text box (never passwords). Screenshot/screen
  reading only when you ask. Desktop: **🐻 Cursor buddy** follows your
  mouse, **Ctrl+Alt+J** asks Jarvis, **👉 Teach/point** circles it and waits
  for your click, **🚗 Drive mode** (your OK first) flies the cursor and
  clicks — **Esc or moving your mouse takes control back**; dictation types
  anywhere. Desktop pointing/driving need OCR/pyautogui installed.

- **Standalone PC app (no browser):** `standalone.py` is the Jarvis.exe
  entry — native window, all features inside, tablet server quiet in the
  background, tray icon (close = minimize to tray), **⏰ Start with
  Windows** toggle, global **Ctrl+Alt+J**. Build the exe from
  `standalone.py` (PyInstaller) — no browser tab ever opens.

- **Drama mode 🎭:** **Play my drama** opens your drama app (ReelShort,
  DramaBox, ShortMax, FlexTV, GoodShort, Netflix, YouTube…), taps Continue/
  Resume/Play so you can watch; **⏭ Next episode**, **⏸ Pause**, say
  "next episode" / "pause drama" / "resume drama". Never buys/unlocks —
  pay screens stop and ask you. Needs Accessibility permission.

- **Rewards mode 🎁:** **Claim my rewards** opens your reward app (Fetch,
  Mistplay, Swagbucks…) and taps Claim/Collect/Daily Bonus/Check-In for
  you. **Cashout/redeem/spend always asks you first; no purchases ever.**

## 🐙 GitHub connect (mobile + PC)

Jarvis connects to Solo's GitHub repos on **both** the phone/tablet and the PC.
Connect **once** per device — Jarvis remembers you.

1. Open the **🐙 GitHub** tab (mobile) or **Connect GitHub / My repos** (PC).
2. Easiest: tap **Get a token**, sign in to GitHub, make a token that can
   read/write your repos, copy it, paste it in Jarvis (masked box), tap
   **Connect GitHub**. Or use **Device sign-in** with your OAuth App client id
   and type the code GitHub shows.
3. Tap **My repos**, pick one, browse/open files, **New branch**, edit,
   **Commit file**, **Open PR**, check **Actions status**.
4. **Merge** and **Delete** always ask Solo first. Nothing is hardcoded:
   the token lives encrypted on the device only (AndroidKeyStore on mobile,
   Windows DPAPI on PC). **Forget GitHub** removes it.

## 🧠🐻 Two brains inside the app

The app now carries **both brains in its own bundled brain** — no computer,
no server, no internet needed:

- **Jarvis** (brain number one, the default) — unchanged.
- **Lilbear** (brain number two, from Lil-Bear AI Studio) — her persona, her
  offline answers, and her blueprint skill (describe an app or game and she
  takes it apart into screens, features in simple words, and a rebuild
  plan), in the same simplified form this app's brain handles its skills.

Switch any time: the **brain button in the top bar**, the **Brain picker**
on the HUD tab, or say **"switch brain"**. The choice is remembered on this
device, and the active brain is always labelled (top bar, the BRAIN line in
// SYSTEM, and the name on every reply). Ask one brain by name — **"ask
lilbear …"** / **"ask jarvis …"** — or hear both with **"both brains …"**
(answers come from each brain's built-in knowledge). While Lilbear is
active, Jarvis's command hands still work exactly the same.

The optional **Bring your own model** layer now answers as whichever brain
is active, using that brain's own personality as its system prompt. The key
stays session-only and is never saved, exactly as before.

Not included in the app: Lilbear's full PC Re-engineer analyzer (file lists,
starter code) — that stays in the Python `reengineer.py` / `lilbear_brain.py`
on the computer. The app has her simplified blueprint, labelled as such.



## OpenAI Live Wingman (optional)
Jarvis Mobile includes an optional speech-to-speech Live Wingman mode that connects to the Jarvis desktop app on the same private Wi-Fi network.

1. Start Jarvis on the PC and pair the phone once from **Computer** using the on-screen pairing code.
2. Configure the OpenAI project key only in the PC's private environment. Never put it in this repository, the APK, or the phone.
3. Grant Jarvis microphone permission.
4. Tap **OpenAI Live Wingman**. The paired PC creates the Realtime WebRTC session server-side and returns only the SDP answer; no OpenAI bearer credential is sent to the phone.
5. If the model proposes a computer task, review the exact task and tap **Approve this task**. The desktop Wingman agent then starts and retains its separate step-by-step voice approvals for risky actions.

The phone's paired-session token is required to negotiate a Live session or start/stop Wingman. The standard OpenAI API key never leaves the PC. OpenAI Realtime API usage may incur charges. Local Jarvis voice remains available when Live mode is not configured.

Live voice requires an Android WebView version with WebRTC support and a working microphone permission. Physical-device validation is still required; CI can compile the APK and check JavaScript syntax but cannot prove microphone routing or acoustic quality.


OpenAI Live Wingman can propose a one-time Android screen read or a short phone task. Jarvis shows a consent/approval prompt before sharing screen text or tapping the exact ordered button labels. Phone tasks use the existing Accessibility agent with risky-action approval disabled; payment, login, send, delete, purchase, and transfer steps are not authorized. The Stop control stops both phone and desktop agents.
Password accessibility nodes are excluded from phone screen reads, and common email, national-ID-like number, OTP/passcode, and bearer-token patterns are redacted before screen text is sent to the Live session.