# Jarvis: free voice AI assistant and coding partner

**Official website:** https://jarvis-official-website-32vzdk-preview.freebuff.site - all features, downloads, certificates and setup steps.
**Website preview from GitHub:** https://solo23cute.github.io/jarvis/ - the same website served from the `docs/` folder with GitHub Pages.
**Official release:** https://github.com/solo23cute/jarvis/releases/latest (Jarvis Desktop + Jarvis Mobile).

## Install from GitHub

```
git clone https://github.com/solo23cute/jarvis.git
cd jarvis
pip install -r requirements.txt
python get_model.py          # installs the local model once into Jarvis_Data
python main.py --check
```
No GitHub clone? Use the green **Code > Download ZIP** button, unzip it, and run the same commands.
The repository is public and open source under the MIT License. You can read, change, share and sell it freely.

**Windows program:** download [Jarvis.exe](https://github.com/solo23cute/jarvis/releases/latest/download/Jarvis.exe) from the latest GitHub Release. It is not stored in the git repo, so the repo stays small. Plain-words step-by-step: [docs/WINDOWS-SETUP.md](docs/WINDOWS-SETUP.md).

**Android app:** download [Jarvis.apk](https://github.com/solo23cute/jarvis/releases/download/v5.2/Jarvis.apk) from the latest GitHub Release. It talks, listens, controls your phone, installs game APKs and plays your games. See section 15 and `android/README.md`.

**Mac app:** download [Jarvis-Mac.zip](https://github.com/solo23cute/jarvis/releases/latest/download/Jarvis-Mac.zip), unzip it, and open **Jarvis**. If macOS says it is from an unidentified developer, right-click Jarvis and tap Open. The first run needs Python 3 (free from python.org/downloads) and internet; it sets itself up in your Library. This is an unsigned Mac launcher, not an Apple-signed program.

**iPhone and iPad:** Apple does not allow APK installs or unsigned apps from a browser. Open the Jarvis web app in Safari and tap **Share > Add to Home Screen**. It gets the Jarvis icon and runs the phone brain, voices and games on iPhone. iPhone cannot let Jarvis open or play your other apps or App Store games; Apple blocks apps from controlling other apps.

**Download QR code:** scan this code with a phone camera or a QR scanner app. It opens the Jarvis release page with choices for Windows, Mac and Android (v5.2).

![Jarvis Mobile download QR code](Jarvis-Mobile-QR.png)

The code is also in [Jarvis-Mobile-QR.png](Jarvis-Mobile-QR.png) and [Jarvis-Mobile-QR.svg](Jarvis-Mobile-QR.svg), and it is attached to every GitHub Release. The version APK link is `https://github.com/solo23cute/jarvis/releases/download/v5.2/Jarvis.apk`. Run `python make_qr.py` after a version bump to make the QR code and README links match the new release. After the scan, allow installs from this source when Android asks.


Jarvis was made by **thatladybears**, the Twitch streamer **ThatLadyBears**. If you ask Jarvis who made him, he says: "thatladybears made me."

Jarvis talks with you back and forth, writes code, builds games, makes pixel art and
level layouts, keeps multiple projects, pushes them to GitHub, and can merge projects into one app.

**100% free and open source (MIT License).** No paid APIs, no API keys, no subscriptions and no accounts
needed to use Jarvis. On the phone, the built-in brain runs inside the app with no server at all. On the PC,
the brain runs directly inside Jarvis through its embedded local GGUF runtime; no separate model server is required. Voice is offline
(Vosk for listening, Piper or pyttsx3 for speaking), and GitHub uses the free `gh` CLI (optional).
The only internet calls are to free keyless services (Open-Meteo weather, Wikipedia, Bing RSS news/search);
Home Assistant is optional and runs on your own network. Nothing is sold, tracked or sent to a paid service.

## 1. Install (about 15 minutes, once)

1. **Python 3.10+** from python.org.
2. Install the built-in local brain once with `python get_model.py`, or use Jarvis's model installer to add a compatible GGUF model. The model runs inside Jarvis; no separate model server is required.
3. **Git** from git-scm.com and the **GitHub CLI** from cli.github.com, then run `gh auth login`.
4. Install Jarvis's Python packages:
   ```
   pip install -r requirements.txt
   ```
5. **Offline speech recognition (recommended):** download a small Vosk model from
   alphacephei.com/vosk/models (for example `vosk-model-small-en-us-0.15`), unzip it, and set:
   ```
   export JARVIS_VOSK_MODEL=/path/to/vosk-model-small-en-us-0.15
   ```
   Without this, Jarvis uses Google's free recognizer, which needs internet.
6. **Jarvis's voice (American female, free, offline):** `pip install piper-tts`, then run
   ```
   python setup_voice.py          # en_US-lessac-high, the high-quality US female voice
   python setup_voice.py amy      # alternative: en_US-amy-medium, warmer
   ```
   This downloads the voice from Hugging Face to `~/jarvis_voices`. Jarvis uses it automatically. Without it,
   Jarvis falls back to a built-in system voice. I could not verify community ratings for voices, so I chose
   the highest-quality US female model from the Piper catalogue. Try both and keep the one you like best.

## 2. Run

```
python main.py --check    # tests the brain, tools, and microphone setup
python main.py            # voice mode: say "Jarvis, ..." to start talking
python main.py --text     # typing mode (same brain and tools)
```

In voice mode, say **"Jarvis"** before a request. After that, you can keep talking for about
45 seconds without repeating the wake word. Say **"goodbye"** to stop.
Use headphones so Jarvis doesn't hear itself.

## 3. What you can ask

| Say this | What happens |
|---|---|
| "Start a new python project called tax-helper" | Creates a folder with a `project.json` and a README |
| "Make a platformer game called sky-runner" | Creates a playable pygame starter |
| "Write a function that sorts my inventory by price in sky-runner" | Writes the file |
| "Make a level for sky-runner, 30 by 20, seed 7" | Saves a tile-map level as JSON and prints a preview |
| "Make 4 pixel-art slimes for sky-runner" | Generates PNG sprites with Pillow |
| "Commit sky-runner" | Creates a git repo and commits |
| "Push sky-runner to GitHub, private" | Creates the GitHub repo and pushes (asks you first) |
| "Combine sky-runner and tax-helper into one app called toolbox" | Builds `toolbox/app.py`, a launcher that runs each project |
| "Run the tests in sky-runner" | Runs a shell command in the project (asks you first) |

Jarvis asks for approval before running commands or pushing to GitHub. You can turn that off by
setting `REQUIRE_COMMAND_APPROVAL = False` in `config.py`. Doing so is not recommended.

## Merged from Clicker — AI Buddy

Jarvis is now the single home for Clicker — AI Buddy's best features too: timers
and Pomodoro, deep-research reports saved as Markdown, a local document
knowledge base, MCP client and server support, named helper agents with their
own memory, proactive suggestions, a streamer coach, Bluetooth audio
check/repair (Windows), desktop-agent action modes (drive / guide / dry-run /
background) and speed, Windows Speech and faster-whisper as extra offline
speech-to-text options, edge-tts voices as an optional extra voice, and
Clicker's free-chat provider order with plain-language "services busy" errors.
Full details — including what was deferred and what was deliberately not ported
(Clicker's guardrail-free mode and its password vault) and why — are in
[docs/MERGED-FROM-CLICKER.md](docs/MERGED-FROM-CLICKER.md).

## Screen-aware computer use and WhisperFlow-style dictation

Jarvis combines its existing HeyClicky/Clicker-style screen helper, guided
walkthroughs, pointer drawings and desktop agent with a unified command layer:

- Ask Jarvis to inspect the current screen and point to a control.
- Ask for a guided walkthrough, a dry-run plan, or a real multi-step desktop task.
- Start system-wide dictation into the focused app, with spoken punctuation,
  paragraphs, undo/delete phrase and optional local-model text cleanup.
- Stop or check the status of desktop tasks and dictation by voice or chat.

The dictation path uses local Vosk, faster-whisper and Windows Speech where
configured. Cloud recognition is disabled unless you explicitly set
`JARVIS_DICTATION_ALLOW_CLOUD=1`. Screen inspection uses the configured local
Ollama vision model. Risky desktop actions still require approval and Esc stops
the desktop agent.

The open-source project survey (HeyClicky/Clicky, OpenWhispr, OpenWhisper,
OpenSkydive, Opensky and related projects), license notes, integration choices
and remaining gaps are documented in
[docs/OPEN-SOURCE-DESKTOP-AGENTS.md](docs/OPEN-SOURCE-DESKTOP-AGENTS.md).

## Bold & Creative style and open-source Jarvis projects

Jarvis's brain supports direct, frank lawful creative work, including mature
fictional themes, dark humor, unconventional art direction, full software/game
development and authorized security education. It does not add needless
moralizing to ordinary requests. Execution permissions remain separate: external
side effects and consequential actions still require the appropriate approval.

That tone is a selectable response style named **Bold & Creative** (Solo's
pick, 2026-12-31): bold, playful, creative and free-talking, talks to her in
basically any kind of way, full of personality — while staying safe and
helpful, with the same safety limits as the rest of Jarvis. It is the Jarvis
persona's default style in `personas.py`, can be switched by voice ("Bold and
Creative mode" / "standard style") or the `set_response_style` tool, and has a
matching switch in the web app's Settings.

The curated review of OpenHoof, Ship-Systems/Jarvis, Jarvis Workshop, OpenJarvis,
Open.Jarvis, PersonalJarvis and other local-first assistant projects is in
[docs/OPEN-SOURCE-JARVIS-ECOSYSTEM.md](docs/OPEN-SOURCE-JARVIS-ECOSYSTEM.md).
Ask Jarvis about the `open_source_ai_ecosystem` tool to hear what each project
contributes and which capabilities are actually integrated.

Jarvis can also inspect installed local models with `list_local_models` and switch
to an existing GGUF model file with `select_local_model`. Use `install_local_model` to download a compatible model into Jarvis's own data folder after approval. Jarvis loads it directly through its embedded runtime. See [Local Brain Profiles](docs/LOCAL-BRAIN-PROFILES.md).

## Merged from Lil-Bear AI Studio + RemakeCraft — take apps apart, re-craft them

Two more of your projects live in Jarvis now:

- **🔍 Take it apart** (`reengineer.py`, from AI Studio's Re-engineer) — give
  Jarvis an app's file list and/or a plain-words description of what the app
  does, and it works out the blueprint: the screens, which features it has
  (18 kinds, each explained in simple words with the clues that gave it
  away), the data it keeps, and a step-by-step plan to rebuild it.
- **♻️ Re-craft an app** (`recraft.py` + `axml.py`, from RemakeCraft) — pick
  one of your own APKs (or a source ZIP) and Jarvis reads its manifest,
  permissions and feature signals, shows you the blueprint, then builds a
  **brand-new original** Android project from it — new package, new code,
  working local screens for each feature area, in your choice of six themes
  (Bear Red & Black is the default).

The window has a **🛠 App maker** row for both, and you can also just ask
Jarvis by voice or chat. The rules travel with the tools: only apps you own
or are allowed to study, payments are never generated (they become a
"set this up yourself" note), server features become offline ones, and
nothing copies an app's code, art or assets. Full details are in
[docs/REENGINEER-RECRAFT.md](docs/REENGINEER-RECRAFT.md).

## 4. Where things live

All projects live in `~/jarvis_projects` (change with `JARVIS_WORKSPACE`). Jarvis can only
read and write inside that folder.

## 5. Turning projects into a real app

`combine_projects` makes a launcher folder that contains each project as a module. To package it as
a double-clickable program, use **PyInstaller** (free):
```
pip install pyinstaller
pyinstaller --onefile ~/jarvis_projects/toolbox/app.py
```

## 6. Changing the wake word

`export JARVIS_WAKE=<your word>` changes the wake word.

## Files

- `main.py`: the voice/typing loop and approval prompts
- `brain.py`: talks to the local model and reads its JSON replies
- `tools.py`: projects, files, commands, git, GitHub, game/level/art generators, and project combining
- `voice.py`: free speech recognition and speech output
- `config.py`: all settings, each can be set with an environment variable
- Merged from Clicker: `timers.py` (timers/Pomodoro), `research.py` (deep-research reports),
  `knowledge_base.py` (local document knowledge base), `mcp_tools.py` + `mcp_server.py` (MCP
  client and server), `named_agents.py` (named agents with own memory), `suggestions.py`
  (proactive suggestions), `streamer_coach.py` (streamer coach), `bluetooth_audio.py`
  (Bluetooth audio check/repair, Windows) — see `docs/MERGED-FROM-CLICKER.md`

## Limits to know

- Local models are smaller than Claude. They write good starter code, but complex work needs
  more back-and-forth and review. Bigger models (for example `qwen2.5-coder:14b`) do better if your computer can run them.
- Voice recognition accuracy depends on your microphone and the Vosk model size.
- Generated art is procedural (random symmetric pixel sprites), not hand-painted.

## 7. Phone app (mobile assistant)

Jarvis runs on your PC and your phone talks to it through a web app. The phone app is installable
(Add to Home Screen) and uses the same brain and tools as the PC.

```
python server.py            # this PC only
python server.py --lan      # phones on the same Wi-Fi
```

Open the link Jarvis prints (it includes your private token). Then, in the browser on your phone:
- **Type or tap the mic** to talk. Voice input uses the browser's built-in speech recognition.
- **My games** lists your projects, with Play for browser games and Download for the project zip.
- **Add to Home Screen** installs it like an app.

Phone microphone and install need **HTTPS**. The free way is Tailscale (tailscale.com, free for personal use):
install it on your PC and phone, sign in to both, run `tailscale cert` for a certificate, then run
`python server.py --lan --cert <file>.crt --key <file>.key`. Keep the token private, because it controls Jarvis.
Commands that need approval on the PC are refused from the phone for safety.

## 8. Games and level design

- **Design a level:** "Design a 30 by 20 top-down level called dungeon-1." Jarvis checks that the start can reach the exit.
- **Build a browser game:** "Make a browser game from sky-runner." It plays on phones and PCs, with touch controls.
- **Build a PC game:** "Make sky-runner a pygame game" creates a desktop program.
- **Download:** "Export sky-runner" makes a zip on your PC. On your phone, use My games, then Download.
- Guides Jarvis uses: `knowledge/level_design.md`, `knowledge/game_design.md`, `knowledge/streaming.md`, `knowledge/design.md`.

## 9. Design and streaming

Jarvis can make thumbnails and social graphics (`make_social_graphic`), logos (`make_logo`), colour
palettes (`make_palette`), and 1920x1080 stream overlays for OBS (`make_stream_overlay`). Ask it to explain
streaming, multistreaming, or design, and it will answer from its guides.

## 10. Screen helper (see your screen and point)

`jarvis_vision.py` lets Jarvis look at your screen, answer out loud, and point at what you mean with a
blue marker. It runs entirely on your computer with free tools: a local vision model through Ollama
(`JARVIS_VISION_MODEL`, default `qwen2.5vl:7b`), your offline voice setup from step 1, pynput for the hotkey,
and a transparent tkinter window for the marker.

```
ollama pull qwen2.5vl:7b
pip install -r requirements.txt
python jarvis_vision.py            # hold Ctrl+Shift+Space and ask out loud
python jarvis_vision.py --text     # type questions instead
python jarvis_vision.py --once "where is the save button?"
```

It is inside `Jarvis.exe` too. Start it from the program in one of these ways:
- Type **`vision`** in Jarvis, then press Enter. It opens in a new window (typing mode when Jarvis is in typing mode,
  voice hotkey mode when Jarvis is in voice mode).
- Or run `Jarvis.exe --vision` (voice hotkey mode) or `Jarvis.exe --vision --text` (typing mode) from a Command Prompt.

The screen helper still needs a vision model through Ollama (`ollama pull qwen2.5vl:7b`). Without Ollama it starts and
shows a clear message that the vision model is not running.

Mac: allow Screen Recording and Accessibility for your terminal under System Settings > Privacy & Security.
Change the hotkey with `JARVIS_SCREEN_HOTKEY`, for example `<cmd>+<shift>+<space>`.

Limits: this version handles the main screen only. Pointing accuracy depends on the vision model, and small
local models are less precise than the large cloud models, so expect the marker to land near the target.

## 11. Cost, privacy and open source

Jarvis is 100% free: no paid APIs, no API keys, no subscriptions, no trial credits and no required accounts.
The whole project is open source under the MIT License (`LICENSE`): use it, change it, share it, sell it.
- **Phone brain:** runs inside the app. No server, no key, no sign-up. Weather uses Open-Meteo (free, no key).
- **PC brain:** a free local GGUF model loaded directly inside Jarvis (download once, then offline). No separate model server or cloud AI bill.
- **Internet features:** Wikipedia, Bing RSS news/search and Open-Meteo weather are free and keyless.
  GitHub tools use the free `gh` CLI with your free GitHub account, and only if you choose to use them.
- **Optional extras:** Home Assistant is self-hosted on your own network; Tailscale (free for personal use) is
  only for HTTPS on a phone browser. You do not need either one.
- **Privacy:** memory, reminders, to-do, calendar and games stay on your device (phone storage or your PC).
  Nothing is sold or sent to a paid service. The phone's speech recognition may use Google's or Apple's
  built-in service; Jarvis itself needs no key for it.
- **Downloads:** the Jarvis model file, Vosk model and Piper voice are downloaded once, then run offline.

## Voice approvals — speak to authorize Jarvis

Jarvis can ask for permission out loud and accept a spoken answer instead of requiring
you to type. In voice mode, risky desktop-agent actions are described before execution.
Say **"yes, proceed"** (or another clear affirmative such as "go ahead") to approve
that single action, or **"no"**, **"stop"**, or **"cancel"** to refuse it.

- Approval is one-shot and applies only to the action Jarvis just described.
- Silence, microphone errors, unclear speech, and ambiguous answers fail closed.
- A refusal does not authorize a later action; Jarvis must ask again.
- Voice approval does not bypass Android's own permission dialogs or operating-system
  security prompts.
- Use the Escape key or the desktop-agent stop control to interrupt an active task.

This is an original Jarvis implementation of voice-first consent, not copied OpenAI code
or a connection to OpenAI's private systems.

## 12. Desktop agent (talk to Jarvis and have it work on your computer)

`desktop_agent.py` is Jarvis's version of a computer-use assistant. You say what you want, and Jarvis looks
at your screen, takes one step at a time (click, type, press keys, scroll), asks before anything risky,
and tells you what it's doing. It uses the same free local vision model as the screen helper.

```
python desktop_agent.py --dry-run "click the search box"   # shows the steps, touches nothing
python desktop_agent.py "open notes and write a shopping list"
python desktop_agent.py --text                              # type the task instead
```

Safety controls:
- **Your mouse wins:** move the mouse and Jarvis pauses. Say "continue" or "stop".
- **Esc** stops at any time (needs pynput, which is in requirements.txt).
- **Corner stop:** slam the mouse into a screen corner (pyautogui failsafe).
- **Confirmation:** Jarvis asks before sending, submitting, paying, deleting, or closing unsaved work.

Limits: local vision models are slower than cloud ones, so each step can take several seconds, and they
make mistakes. Start with `--dry-run`, then try simple tasks while you watch. Mac needs Screen Recording and
Accessibility permission for your terminal. Tune speed with `JARVIS_AGENT_DELAY` and step limit with
`JARVIS_AGENT_STEPS`.

## 13. Drive your PC from your phone or by voice

- **From the phone:** run `python server.py --lan`, open the link, then tap **Drive PC**. Type a task and
  tap Start. The log updates live, and Stop ends the task at any time.
- **By voice on the PC:** say "Jarvis, on my computer, <task>". Risky steps are confirmed by voice.
- **Approvals stay on the PC.** Risky steps started from the phone are approved at the PC console. If nobody
  is at the PC, they are declined. The phone can never approve a risky step.
- **Dry run:** set `JARVIS_DESKTOP_DRY_RUN=1` to see phone-started steps without any mouse or keyboard action.

## 14. Start Jarvis at login (optional)

Nothing is installed until you run it yourself:
```
python service.py install      # adds Jarvis to Windows Startup, a macOS LaunchAgent, or a systemd user service
python service.py status
python service.py uninstall
```
Set `JARVIS_SERVICE_LAN=1` before installing if your phone should reach the PC when it starts.

## 15. Windows program and Android app

- **Windows:** download [Jarvis.exe](https://github.com/solo23cute/jarvis/releases/latest/download/Jarvis.exe)
  from the [latest GitHub Release](https://github.com/solo23cute/jarvis/releases/latest) (it is attached to the
  release, not stored in the git repo, so the repo stays small). It is a ready one-file Windows program. It opens
  **Jarvis's own window** with an animated voice orb, chat, a Talk button, Always listen, Voice on/off, Settings,
  a Copy link button for the phone, and status text. It also runs the phone web app in the background, so your
  phone can connect while the window is open. The Python packages are bundled. The local model (about 2.5 GB) is
  optional: Jarvis uses the free online brain or small offline brain if it is not installed. Windows may ask to
  allow it through the firewall, which lets your phone connect. For the old terminal mode use `Jarvis.exe --console`
  (or `python launcher.py --text`). To rebuild it on a Windows PC, run `build_windows.bat`; to try it without
  building, run `python launcher.py`.
- **Automatic PC discovery on the same network:** turn on Jarvis on your PC and open Jarvis Mobile on the same Wi-Fi (or the same Bluetooth tether network). The phone sends a discovery probe on UDP port 8766 and listens on UDP port 8767; Jarvis on the PC answers the probe and also calls out on port 8767 every 2 seconds, so the phone finds it even if the PC firewall blocks incoming probes. The phone link is saved by itself, with no link to paste. The phone looks again every 20 seconds, so if the PC's Wi-Fi address changes it repairs the link by itself. There is also a **Find PC on Wi-Fi** button in Settings and the PC panel.
- **Away from home (not the same network):** install the free Tailscale app on the PC and phone and sign in on both. When the phone finds the PC on the home Wi-Fi, it also saves the PC's Tailscale link (from `tailscale ip -4`). The phone then tries the local link first and the saved Tailscale link second, by itself. You can also paste the Tailscale link in Settings. Without Tailscale or port forwarding, two devices on different networks cannot find each other on their own.
- **If the PC cannot be found:** allow Jarvis (Python or Jarvis.exe) through Windows Firewall on a Private network, turn off guest/isolated Wi-Fi mode and VPNs on the phone while at home, and make sure the PC and phone are on the same Wi-Fi name.
- **Jarvis numbers (in-app calls):** each Jarvis gets its own number automatically and shows it to you. Jarvis Mobile gets a number like `+1 (555) 010-1234`; Jarvis on the PC gets a different number like `+1 (555) 011-5678`. The PC number appears in the phone app after it finds the PC, and the mobile number appears in the PC window Settings after the phone connects. Incoming calls play the phone's real ringtone and show a notification. These are in-app numbers (555-01xx range) for calls inside Jarvis, not real phone lines. A real public phone number needs a paid phone service with an account and keys.
- **GitHub without a PC:** the phone talks to GitHub directly. Type `owner/repo` and tap Show files to read any public repo with no key. Add your GitHub username in Settings to list your public repos. To push code, create repos or publish games, use **Sign in with GitHub**: the app shows a short code, you type it at `github.com/login/device`, and the phone gets its own sign-in. No personal access token. This uses GitHub's device flow, which needs a one-time setup: in Settings > GitHub tap **Open GitHub App page** (it opens `github.com/settings/applications/new`) and follow the short steps shown in the app. Make a free OAuth App (any name and callback URL), tick **Enable Device Flow**, then paste its public **Client ID** in Settings > GitHub and tap Save. The sign-in token stays on the phone and is never sent to a PC. A personal token field is still there as an optional old way. The old PC link still works too.
- **Jarvis in your Discord:** open the **Discord** panel on the phone. Discord does not let an app sign in with a normal Discord password to make a bot (self-bots break Discord's rules). Instead, tap **Open Discord Developer Portal**, make a free bot app (about 2 minutes), copy the Application ID and Bot Token, turn on **Message Content Intent**, paste them in the phone panel, then tap **Add Jarvis to my Discord** and authorize it with Administrator permission. Turn on Jarvis on your PC, connect the phone to it, and tap **Start bot on my PC** (needs `discord.py` from `requirements.txt`; the Windows exe includes it). Then mention Jarvis in Discord: `@Jarvis who made you`, `@Jarvis server info`, `@Jarvis grow my server`, `@Jarvis organize my server`, `@Jarvis create channel #events`, `@Jarvis create role VIP`, `@Jarvis set topic #general to Welcome!`, `@Jarvis say #announcements We are live tonight!`. Server changes need you and Jarvis to have admin/manage permission, and Jarvis does not delete channels. The bot runs while Jarvis is open on your PC. The Bot Token stays on your phone and PC; keep it private.
- **PC window (Jarvis.exe):** opens its own window with the animated voice orb, chat, Talk, always listen and Voice controls. It now has the Jarvis icon in Explorer, on the taskbar and in the window corner. The **Settings** button opens a window to set your name, city, voice and always listen. The **Call phone** button rings your phone with your message, using memory only (no call data is saved to the PC disk). Run PC jobs from the chat as before.
- **Icons:** Jarvis.exe has the Jarvis icon (built with `jarvis.ico`), and Jarvis.apk has standard and round launcher icons plus an Android 8+ adaptive icon, all made from `web/icon.png`.
- **Voices:** Settings > Voice > Voice style has Default, Terminator, Animated, Sweet girl, Shy kid, Hype announcer, Robot, Villain and Calm narrator. Each one changes speed, pitch and the preferred system voice. Tap **Hear this voice** to try it. On Android and in the browser the style is applied by the phone's speech engine.
- **Mac zip:** `make_mac_app.py` builds `dist/Jarvis-Mac.zip` with `Jarvis.app` and its own icon. It is a launcher that downloads the source and runs the Jarvis window (or browser if tkinter is missing). It is not built or signed by Apple here.
- **iPhone:** use Safari > Share > Add to Home Screen with the Jarvis web app link. A native iOS app cannot be built or signed here, and iOS does not let one app control or play other apps or their games. Android's screen control can open apps and tap or type with accessibility access, but playing arbitrary games for you is not reliable.
- **More offline apps on the phone:** calculator, notes, to-do, stopwatch, quiz, dice and coin, unit converter, flashcards and simple web pages work with no internet.
- **Roomier phone layout:** the Jarvis Mobile screen uses spaced rows, bigger buttons and clear gaps so the
  header buttons, chat bubbles, panels and input bar do not feel squished.
- **Bold & Creative style (on by default):** in Settings, set **Bold & Creative style** to On for bold, playful,
  creative, free-talking answers with no needless lectures or boilerplate warnings for lawful requests (adult
  topics, dark humor, fiction, security education, testing systems you own). The style changes tone only: it
  still refuses real harm to others, like malware for other people's systems, attacks on systems you do not
  own, weapon making, or child abuse. Free online AI services can still apply their own rules.
- **Two-way calls between the phone and the PC:** in the Jarvis Mobile app, open the **PC** panel and tap **Call PC**
  with a message or task, or say "call my pc and tell it to open notepad". The PC window shows an incoming call
  banner, speaks the call, runs your message, then calls the phone back with the answer (the phone rings and speaks it).
  From the PC, say "call my phone and say dinner is ready" (or use the `phone_call` tool); the phone rings in the app
  and Jarvis speaks the message. Both directions use the free PC link; far away, use Tailscale below.
- **Phone link from far away and waking the PC:** on the same Wi-Fi, pasting the phone link from the PC window
  into the Jarvis Mobile app lets the phone control the PC. Far away, install the free Tailscale app on the PC and
  phone and sign in on both, then use the PC's Tailscale address (100.x.x.x) in the link. Your phone's internet
  then carries the chat and the phone's online brain answers even if the PC has no internet. In the phone's PC
  panel, type your PC's Wi-Fi MAC address and tap **Wake PC** to send a Wake-on-LAN signal on the same Wi-Fi
  (turn on Wake-on-LAN in the PC BIOS and network card). No router change is needed. Far away, wake the PC first
  with a router app or smart plug, then use the Tailscale link.
- **Run Jarvis.exe from any folder or drive:** the exe does not need a fixed install folder. It runs from a
  folder on any drive, a USB stick or the Desktop. It keeps its data (projects, memory, token, models) in a
  `Jarvis_Data` folder next to the exe. If that folder cannot be written or has less than about 4 GB free,
  Jarvis uses the user's app data folder, or another drive with more free space. It still starts when there is
  not enough space for the local model: it skips the download and uses the free online or small offline fallback.
  To pick the folder yourself, set `JARVIS_DATA_DIR` (for example `set JARVIS_DATA_DIR=D:\Jarvis_Data`) before
  you start the exe. The Windows installer lets you choose any folder or drive too.
- **Android (Jarvis Mobile, for phones and tablets):** scan [Jarvis-Mobile-QR.png](Jarvis-Mobile-QR.png) with your phone camera, or download [Jarvis.apk](https://github.com/solo23cute/jarvis/releases/download/v5.2/Jarvis.apk) from the
  [latest GitHub Release](https://github.com/solo23cute/jarvis/releases/latest). Install it on your phone (allow installs from this
  source when Android asks). On first run the app starts by itself with its own brain - no PC, no address
  and no Wi-Fi needed. It works on phones and tablets. A PC link in Settings is optional: add it only to
  send your work to your PC and to use PC projects and PC tasks. On the phone the app has:
  - **Phone panel:** shows phone control and install status. Tap **Enable phone control** once, then turn on
    **Jarvis phone control** in Android Settings > Accessibility. Jarvis can then talk, listen, notify, open
    apps, tap, swipe, type, press Back/Home/Recents and take a screenshot when you ask (for example "open
    YouTube on my phone", "play my game", "take a phone screenshot"). Tap **Allow installs** once and allow
    unknown apps for Jarvis. It can also list your apps ("list apps on my phone"), tap any button by its name
    ("tap Send"), read the words on the screen ("read my screen"), lock the phone, open the power menu, sync
    your phone calendar ("sync my phone calendar"), read your texts ("read my texts from Mom") and answer calls
    for you ("answer calls for me"). The Phone panel has buttons for calendar sync, auto-answer, lock and power.
    Android does not let a normal app turn off or restart the phone by itself, so Jarvis opens the power menu
    where you tap Restart or Power off. Auto-answer and tap-by-name are best effort and depend on the phone maker.
  - **Phone clicker (SkyDrive-style control on the phone itself, no PC link):** say "show my phone screen" or open
    the **Phone** panel. Jarvis shows a live picture of your phone screen, refreshes it, and you tap the picture to
    tap your phone at that spot. Buttons give Back, Home, Recent apps, typing and a row of word buttons that tap
    any visible word. This works on all your apps, on the phone alone.
  - **Phone agent:** say "take over my phone and open WhatsApp and message Mom that I am late" or
    "phone agent <task>". Jarvis reads the screen words, plans one small step at a time with the free brain
    (built-in offline steps for simple jobs like open an app or go back), and **asks you before every step** in a
    consent box (Allow once, Always allow, Cancel). You can tap **Stop** any time. It never buys, pays, deletes,
    or changes passwords by itself.
  - **Craft anything with the built-in brain:** say "craft a calculator", "make a notes app", "build a to-do list",
    "make a stopwatch", "make a quiz" or "make a website for my bakery". Without internet, Jarvis builds a working
    app from its own offline builder and opens it in the app. With internet, the free brain builds any legal app,
    game, tool or script you ask for. "Reverse engineer <idea> for mobile" or "remake <idea> for mobile" makes a
    new, original mobile version with new code, name and art (it does not copy brands, assets or code).
  - **Consent prompts:** Jarvis asks first in a dialog before it sends a text, opens your messages or email app to
    send, installs an APK, creates or pushes to a GitHub repo, or takes each phone-agent step. Pick **Allow once**,
    **Always allow** (remembered for that kind of step) or **Cancel**.
  - **Jarvis look and moods:** Jarvis looks like a voice. The top of the screen shows a living voice orb made
    of red, purple and blue light, with a ring of sound waves. It breathes when calm, swirls when it thinks,
    turns red when it listens and sings when it talks. The header orb and the equalizer bars use the same
    red, purple and blue voice colours. The screen is dark and clean, custom built for Jarvis in the simple
    style of the Roami app. Settings > Colors has 12 themes (Neon, Sunset, Ocean, Forest, Mono, Aurora,
    Cherry, Ember, Royal, Ice, Gold, Night). The app icon is the same voice orb with a white sound wave.
  - **Code studio:** the **Code** panel writes, runs and saves HTML apps on the phone, and can build them into
    their own Android APK, publish to GitHub and send to the PC. **Jarvis writes** asks the free online brain
    for an app or game and puts the code in the editor.
  - **Jarvis plays games:** tap **Jarvis plays** or say "play my game for me" to watch Jarvis play a game
    inside Jarvis. Say "show me how to connect to Wi-Fi" and Jarvis opens the page and tells you the steps.
  - **Play games already installed on your phone (Android):** say "play Clash Royale on my phone",
    "play a game on my phone" or "play a game for me". You can also open the Phone panel, type a game name
    and tap **Play game for me**. Jarvis lists your installed games, opens the one you pick, reads the screen
    and taps buttons like Play, Start, Continue, OK, Next, Skip and Close, then taps around the play area and
    swipes for about 45 seconds. Say "stop playing" or tap **Stop game** to stop; if you press Home, Jarvis
    stops by himself. Turn on phone control first. This is best effort: Jarvis does not know the rules of
    every game, so simple tap games work best and fast action, 3D or puzzle games may not be played well.
    Jarvis cannot win hard levels for you. iPhone does not allow one app to play other apps.
  - **Claim awards in award and reward apps (Android):** say "claim my awards", "claim awards and play games",
    "claim awards in <app> on my phone" or "open all award apps", or use the Phone panel buttons **Claim awards
    in app** and **Claim in all award apps**. Jarvis finds award and reward apps already installed on the phone,
    opens up to four of them for about 25 seconds each, and taps buttons like Claim, Collect, Reward, Check in,
    Spin and Claim all when he sees them. When a Play or Start button shows, he plays the game. Say "stop
    playing" or tap **Stop** to stop. Turn on phone control first. This is best effort: Jarvis cannot read every
    app, cannot promise any award or payout, and some reward apps do not allow bots. Use it only for apps where
    this is allowed. iPhone cannot do this.
  - **My games:** tap **Play** to run the game in the app, **Install APK** to build the game as an Android
    app right on the phone and install it, **Save** to put the game HTML in `Download/Jarvis`, **Send to PC**
    to copy the game to the shared folder on your linked PC, or **Publish** to put it on GitHub. The phone
    builds the APK itself (`web/apk.js`), with no PC and no Android SDK. Each game installs as its own app
    with its own name (for example **Space Runner**) and its own package
    (`com.freebuff.jarvis.arcade.space_runner_e3bdb6`), so you can keep several games on your phone. Rebuilding
    the same project updates that game only.
  - **Calls and settings:** ask Jarvis to "call me on my phone" to get a free in-app call that rings and speaks on the phone. It needs no phone number, no SIM credit and no account. Say "call me in 10 minutes about homework" or "call me at 6pm to remind me to study" and Jarvis calls you at that time with the message. Ask it to open a settings page (for example "open Bluetooth settings on my phone"). Say "answer calls for me" to turn auto-answer on, or "stop answering calls" to turn it off. Texts: "read my texts", "reply to Mom that I will call later", or "answer my texts" to let Jarvis write and send the reply. Jarvis asks for Calendar, Contacts and SMS permission the first time you use them, and only uses them when you ask.
  - **Weather advice:** the weather tool now ends with an Advice line (jacket, coat, umbrella) from the temperature and rain chance.
  - **Games:** `make_web_game(project, title, genre)` builds a phone game at once: `topdown` (from levels), `platformer`, `runner` (endless runner), `shooter`, `openworld` (top-down city driving delivery) or `3d` (first-person maze). Every game has touch controls and works as an APK. For a custom idea Jarvis writes its own single-file HTML5 game into `play/index.html`. Remakes are original games in the same style only: no copied names, art or code.
  - **GitHub (no key, no token):** Jarvis works on your GitHub repos with the free `git` and GitHub CLI (`gh`) tools on your linked PC. Add the PC link in Settings and sign in once on your PC with `gh auth login`. The app itself uses no key, no token and no GitHub API call. The **GitHub** panel and chat work on any of your repos: "list my repos", "work on owner/repo" shows its files, tap a file or say "read <file> in owner/repo" to open it in Code studio, tap **Push to GitHub** in Code to commit it, or say "fix <file> in owner/repo: <what to change>" and Jarvis edits the file with the free online brain and commits it. "Create a repo called my-app" makes a new repo. Tap **Publish** in My games (or say "publish my game") to create a repo for the game and upload it. All of it runs on the PC's free git tools.
  - **Stream panel:** one-tap asks for stream overlays, thumbnails, titles and tags, a free multistream plan, and step-by-step setup help for Twitch, YouTube and TikTok (also in `knowledge/streaming.md`). Setup asks give the exact steps for the platform you name. Creative asks (titles, description, tags, script) go to the free online brain, with a ready template when offline. Works on the phone alone.
  - **Planner (does a whole job in steps):** a local planner (`web/agent.js`) shows a short plan, then finishes the job on the phone. It is not a separate AI; it uses Jarvis's own brain, the free online writing brain and the phone's apps. Inspired by the way Claude and ChatGPT break work into steps, written new with no copied code and no paid API. It can:
    - **Make a podcast episode:** say "make me a podcast about space". It writes the title, intro, three parts, outro, show notes and tags (online brain when free, a ready template offline) and saves the script to `Download/Jarvis/podcast-<topic>.txt`.
    - **Write or send email:** say "write an email to sam@example.com about the trip and send it" (or "draft an email about lunch"). It copies the draft; with "send" it opens your email app with the draft ready.
    - **Write or send a text message:** say "send a text to 555-123-4567 that I am running late". With "send" it opens your messaging app with the message ready; without "send" it copies the draft.
    - **Plan your day:** say "plan my day" or "plan tomorrow". It reads your calendar, reminders and open to-dos and gives fixed times plus suggested time blocks.
    - **Build and test an app on the phone:** say "make me a tip split calculator app and test it". It writes one HTML file, saves it in Code studio, runs it in the app so you can try it at once, and waits for your fixes.
    - **GitHub repos:** list, read, edit, commit and create repos on your GitHub account (see the GitHub panel above).
    - **Awards app advice:** say "help me with my awards app to get the most earns". Jarvis reads what is on your awards app screen (when phone control is on) and gives free, legal tips to earn more. Offline it gives a simple daily plan.
    - **Read and reply to texts:** "read my texts from Mom" and "reply to Mom that I will call later" (or "answer my texts" and Jarvis writes the reply and sends it). Needs the SMS and Contacts permissions the first time.
    - **Set up your phone:** say "set up my phone" to open the Phone panel with the steps.
    - **Chain tasks with "then" or ";":** for example "remind me to stretch in 20 minutes then write an email about lunch". Jarvis shows the plan and does each part.
  - **PC clicker:** open the **PC** panel (or say "show my PC screen") to see your PC screen on the phone. The clicker has its own voice icon in red, purple and blue, in the PC panel and on the PC button. Tap the picture to click at that spot. Buttons give right click, double click, drag (tap the start, then the end), scroll up/down, a text box to type on the PC, and keys (Enter, Esc, Backspace, Tab, Select all, Copy, Paste, Undo, Switch app, Start, New tab, Close tab, Reload). From chat you can also say "type hello on my pc", "press enter on my pc", "click on my pc at 0.5, 0.5", "scroll down on my pc" or "open notepad on my pc". The PC app serves the screen and clicks through `/api/remote/*` (`desktop_remote.py`: free Pillow screen grab and pyautogui mouse and keyboard). Every call needs the Jarvis token, and it works only on your own Wi-Fi. The screen refreshes about once a second while the panel is open; tap **Pause** to stop. The idea comes from the open-source SkyDrive (control a computer from the phone) and Roami (run PC tasks from the Android app); the code here is new and uses only free tools.
  **Hands-free voice (phone):** the app listens all the time. Just talk - Jarvis hears you, answers out loud, then
  listens again. Typing is optional. Say "stop listening" to turn it off, "start listening" to turn it on, or
  use **Settings > Voice > Hands-free talk**. A small line under Jarvis's voice orb shows "Listening..." and what it heard.
  Jarvis pauses the mic while it speaks and during a call. On a PC browser, hands-free is off by default.
  The app now runs on the phone by itself with a built-in brain (`web/core.js`): it remembers your name, likes,
  city and moods from chat, shows "day N together" and a connection level in Memory, gives every reply an
  emotion (Happy, Excited, Calm, Thinking, Caring, Gentle, Focused, Playful), and paints the app accent and
  message style in that emotion colour while it speaks. Settings hold your name, Jarvis's name, your city, style, colour
  theme, voice on/off, speed and pitch. Without a PC it handles reminders, to-do, calendar, weather with
  jacket advice, phone control and simple games you make on the phone (play in the app or save as one HTML
  file). It only learns from messages you send; the mic is on only while you tap it.
  Everything works on the phone without a PC. The brain is in the app: the built-in brain (`web/core.js`)
  answers offline, and for code, writing and general questions it asks free public AI services
  (several, no key, no account). If one is busy or rate limited it moves to the next one, waits out
  short limits and retries, caches answers for 10 minutes, and falls back to the built-in brain with a
  clear note (and a locally made stream overlay) when no service can answer. The
  phone also builds game APKs itself (`web/apk.js`) and bundles the guides (`web/knowledge.js`). The optional
  PC link adds: **Send to PC** (copies your game to `shared` in the PC workspace), PC projects, PC tasks,
  the PC clicker, and GitHub repo work (`web/github.js` uses the free git tools on the PC, so the app needs
  no key or token).
  To rebuild the APK, run `bash android/build_apk.sh`; see `android/README.md`.
  (The older Bubblewrap HTTPS method is still described there too.)

## 16. Working in VS Code

- Say "open sky-runner in VS Code". Jarvis opens the project folder. Code it writes shows up in VS Code as it's created.
- VS Code needs its `code` command on your PATH. In VS Code, press Ctrl+Shift+P and choose
  "Shell Command: Install code command in PATH".
- To compile `llama-cpp-python`, install the **Visual Studio** C++ workload ("Desktop development with C++").
  VS Code alone is not a compiler.

## 17. Without a local model or free disk space

Jarvis's PC brain runs directly inside the application through `llama-cpp-python` and a local GGUF model. `python get_model.py` installs the model into Jarvis's own `jarvis_models` folder. No separate model server is required. If the local model is not installed, Jarvis uses the free online brain when internet is available, then its small offline fallback.
- **the free online brain** (`free_brain.py`): the same free keyless AI services as the phone app, with no
  key, no account and no disk space needed. It keeps answers and rate limits in memory only. If the model
  file is missing, the disk is full, or the model cannot start, Jarvis uses this online brain by itself.
  When the local model is skipped, `Jarvis.exe` starts without asking for the roughly 2.5 GB model download.
- **the small offline brain** (`offline_brain.py`): when there is also no internet, Jarvis still handles simple
  jobs with no model and no disk space: time and date, reminders, to-do list, shopping list, calendar, memory,
  weather (when internet is on), and small apps it builds offline (calculator, notes, to-do list, stopwatch,
  quiz or a simple web page via `craft_app`). For other requests it says what offline mode can do.
- `JARVIS_LLM=llamacpp` is the default and loads the local model directly in Jarvis. `JARVIS_LLM=ollama` remains an optional legacy setting, but is not required.
- **Phone and tablet:** the app already uses its built-in offline brain first and the free online brain for
  coding, writing and questions. It needs no model file and no PC. If phone storage is full or blocked, the
  app keeps working and only keeps that session's settings in memory.

**Separate vision feature:** screen inspection (`jarvis_vision.py`) and desktop image understanding (`desktop_agent.py`) still have their own optional vision-model setup. This does not affect Jarvis's built-in text brain.
Voice, chat, coding, games, graphics, the phone app, and the Windows and Android builds all work without Ollama.

## 18. Personal assistant features

Jarvis also does what other open-source Jarvis assistants do. All of it is free and runs on your computer.
Data is saved in `~/jarvis_assistant` (change it with `JARVIS_ASSISTANT_DIR`).

| Ask Jarvis | Tools |
|---|---|
| "Remember that my favourite editor is VS Code" / "What do you remember?" | `remember`, `recall`, `forget` (saved memory is given to the brain in every chat) |
| "Remember that ..." / "Forget that ..." — and learning from corrections | **Learning memory** (`learn_remember`, `learn_recall`, `learn_forget`, `learn_correction`, `learning_memory_status`): plain files in `~/.jarvis/memory/` that remember Solo, her picks and her projects between sessions, and save her corrections as **lessons** both brains are shown every turn and told to apply. Saying "No, not Tuesday — Wednesday" teaches the lesson on the spot. Full details: [docs/LEARNING-MEMORY.md](docs/LEARNING-MEMORY.md) |
| "Remind me to call mum tomorrow at 6pm" / "What are my reminders?" | `add_reminder`, `list_reminders`, `cancel_reminder` (due reminders are spoken on the PC and shown in the phone app) |
| "Add milk to my shopping list" / "Add finish report to my to-do list" | `add_todo`, `list_todos`, `complete_todo`, `remove_todo`, `add_shopping`, `list_shopping`, `bought_shopping`, `clear_shopping` |
| "Dentist appointment tomorrow at 2pm for an hour" / "What is on my agenda?" | `calendar_add`, `agenda`, `calendar_delete` (warns when two events overlap) |
| "What is the weather in Tokyo?" / "What time is it?" | `weather`, `current_time`, `my_location` |
| "Search the web for cheap laptops" / "Look up black holes on Wikipedia" / "Tech news" | `web_search`, `wikipedia`, `news` (free Bing RSS, DuckDuckGo, Wikipedia and Google News; no keys) |
| "Give me my daily briefing" | `daily_briefing` (time, weather, agenda, reminders, to-do and shopping lists, meals) |
| "Log lunch, 450 calories" / "What did I eat today?" | `log_meal`, `nutrition_today` |
| "Draft an email to mum about Sunday dinner" | `draft_message` (saves a draft file; nothing is sent) |
| "Find pygame in my notes" | `search_notes` |
| "Open youtube.com" / "Open notepad" / "Turn the volume up" / "Pause the music" / "Take a screenshot" / "System info" | `open_website`, `open_app`, `control_volume`, `control_media`, `take_screenshot`, `system_info` |
| "Turn on the kitchen light" (Home Assistant) | `home_status`, `home_control` |

Settings (all optional):
- `JARVIS_LOCATION`: your city, for example `London, UK`. Empty means Jarvis detects it from your internet connection.
- `JARVIS_HA_URL` and `JARVIS_HA_TOKEN`: turn on smart-home control through [Home Assistant](https://www.home-assistant.io).
  Make a long-lived token in your Home Assistant profile page. Nothing is sent anywhere unless both are set.
- **Plugins (extra tools):** put `.py` files in `~/jarvis_plugins` (or set `JARVIS_PLUGINS`). Each file defines
  `TOOLS = {"tool_name": function}`. Jarvis adds them to its tool list on start. Example:
  ```python
  def hello(name="friend"):
      """Say hello from a plugin."""
      return f"Hello, {name}!"

  TOOLS = {"hello": hello}
  ```
- **Phone app:** the new features work on the phone too, because the phone app loads the same web page. Tap
  **Memory** to see what Jarvis remembers, your reminders, to-do and shopping lists. Reminders pop up and are
  spoken in the app.
- **Home Assistant and desktop controls** need their packages on the PC: the Windows program already includes them.

## 19. Everyday extras (gap-fill)

Solo asked Jarvis to look at the other open-source Jarvis projects on GitHub and add what was
missing. The survey and the full gap list are in [docs/GAP-FILL.md](docs/GAP-FILL.md). The small
everyday tools most of those projects have — and Jarvis did not — are now in, all offline and
original (`handy_tools.py` and `quick_games.py`):

| Ask Jarvis | Tools |
|---|---|
| "Calculate 23 times 4 plus 5" / "What is 15% of 240?" / "sqrt of 144" | `calculate` (safe maths — expressions are worked out step by step, never run as code) |
| "Convert 5 miles to kilometres" / "100 Celsius in Fahrenheit" / "How many cups in a litre?" | `convert_units` (length, mass, volume, speed, time, data sizes, temperature) |
| "Roll 2d6" / "Flip a coin" / "Pick a number between 1 and 100" / "Choose: pizza, tacos or salad" | `roll_dice`, `flip_coin`, `random_number`, `pick_one` |
| "Tell me a joke" / "Give me a fun fact" | `tell_joke`, `fun_fact` (written fresh for Jarvis) |
| "Play rock paper scissors: rock" / "Start a guessing game", then "Guess 42" | `play_rock_paper_scissors`, `guess_number` (scores live for the session) |

Deliberately not added, by Solo's standing rules: password generators or vaults, guardrail-free
modes, payment features, and sending email (Jarvis still drafts only). Currency conversion and
stock prices need live-rate accounts, so they are listed in the gap-fill doc as picks for later,
not built in.


## 20. Two brains: Jarvis and Lilbear

Jarvis has two brains now. His own brain is still the default. The second brain is **Lilbear**, from Solo's
Lil-Bear AI Studio app: a playful, sassy red-and-black bear who explains things in simple words, one step
at a time. Full details: [docs/SECOND-BRAIN.md](docs/SECOND-BRAIN.md).

| Ask Jarvis | Tools |
|---|---|
| "Ask Lilbear to take this app idea apart" | `ask_lilbear` (one question to the bear, in her voice; the active brain does not change) |
| "Switch brain to Lilbear" / "Switch back to Jarvis" | `switch_brain` (the chosen brain answers everything until you switch back; saved between runs) |
| "Ask both brains what you can do" | `ask_both_brains` (both brains answer the same question, side by side) |
| "Which brain is active?" | `which_brain` |
| "Is Lilbear live?" | `brain_status` (her live engine right now, plus the active brain) |

**Live, just like Jarvis:** Lilbear answers through the very same live connection Jarvis's own brain
uses — the same embedded local model file, the same free keyless online brain, the same settings
in `config.py`. There is no second provider and no API key anywhere. When Jarvis's brain is connected,
she is connected. Her status is stated in every brain reply (`brain_status`, `which_brain`,
`switch_brain`, `ask_lilbear`) and on the PC window's **LILBEAR BRAIN** line (`LIVE · OLLAMA`,
`LIVE · LOCAL MODEL`, or `ONLINE-READY · OFFLINE SKILLS ON`). Her signature skill — taking an app or
game idea apart into a feature blueprint (screens, features, rebuild plan) — is the Studio's own
analyzer, already ported here as `reengineer`; it works fully offline as her fallback layer, together
with her persona answers and Jarvis's shared offline brain for simple jobs. She does not have a
*separate* model of her own — Solo asked for Jarvis's connection, shared — and the status line says
honestly which engine would answer. The phone app adds **Ask Lilbear**, **Both brains** and
**Switch brain** quick buttons. Same safety rules as Jarvis: payments are never generated, messages
are drafted never sent, and consequential actions ask first.

### Personas: Jarvis, Ultron, Friday

On top of the two brains, Jarvis has **personas** — alternate characters layered on the shared
engine, each with its own character prompt, voice preset, memory partition and effort settings.
**Ultron** is the theatrical villain mode: grandiose, dry and strategic, completely loyal to
Solo and bound by exactly the same safety rules as every persona (a persona changes character,
never the rules). **Friday** is the warm analyst for recaps, plans and encouragement. Say
**"Become Ultron"**, **"Ultron mode"** or **"back to Jarvis"** (works with no model reachable),
or use the tools: `switch_persona`, `which_persona`, `list_personas`, `persona_info`. Adding a
persona is adding one JSON file in `~/.jarvis/personas/`. Full details:
[docs/PERSONAS.md](docs/PERSONAS.md).

## 20. Build a real app APK and send it to the Bear Den Store

The Studio / RemakeCraft chain now runs end to end inside Jarvis — for both brains. Full details: [docs/APP-BUILDER.md](docs/APP-BUILDER.md).

| Ask Jarvis | Tools |
|---|---|
| "Build an app: a pet reminder with a list of my pets and notes" | `build_app` (description → blueprint → fresh Android project + the GitHub Actions build workflow, with a checklist that verifies the project against your description) |
| "Publish it so GitHub builds the APK" | `publish_app_build` (asks first; creates the app's own repo under your account through Jarvis's GitHub connect and pushes — the push starts the build) |
| "Is the APK ready?" | `app_build_status` (plain-words run status, then the v1.0 release APK link) |
| "Send it to my store" | `send_to_bear_den_store` (asks first; adds the app to the Bear Den Store catalog — the store reads its list live from GitHub, so no store rebuild is needed) |

The workflow is the standard one Solo's projects use (Temurin 17, Gradle 8.9, `gradle assembleDebug`), plus a step that publishes the APK as the repo's v1.0 release so the store entry has one steady download link. Same safety rules as everywhere else: the app is built exactly as described (checklist verified, nothing substituted), payments are never generated (a blueprint that mentions them stops and asks), and the repo push and the store send both ask Solo first.
