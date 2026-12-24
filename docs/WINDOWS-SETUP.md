# Jarvis on a Windows computer (plain words)

Two ways. Way 1 is the easy one. You do not need Python for Way 1.

## Way 1: Jarvis.exe (easy, recommended)

1. Open this page: https://github.com/solo23cute/jarvis/releases/latest
2. Download **Jarvis.exe**.
3. Double-click **Jarvis.exe** to open it.
4. If Windows shows a blue box that says "Windows protected your PC":
   click **More info**, then click **Run anyway**.
5. If Windows asks about the microphone, click **Allow**.
   No ask? Open Windows **Settings**, then **Privacy & security**,
   then **Microphone**. Turn on **Microphone access**.
   Also turn on **Let desktop apps access your microphone**.
6. Wait for the Jarvis window. The first open can take a while.
   Jarvis may download its brain model once. That is normal.
7. Talk to Jarvis, or type in the window.

To update later: download the new Jarvis.exe from the same page
and replace the old one.

## Way 2: Run the code with Python

Only use this way if you want to change the code.

1. Install **Python 3.12** from https://www.python.org/downloads/
   On the first install screen, tick **Add python.exe to PATH**.
   Then click **Install Now**.
2. Download the code: on https://github.com/solo23cute/jarvis
   click the green **Code** button, then **Download ZIP**.
   Unzip it. Remember the folder name.
3. Open that folder. Click the address bar at the top of the folder
   window, type `powershell`, and press Enter.
   A blue PowerShell window opens in the right folder.
4. Copy this line into PowerShell and press Enter.
   It installs what Jarvis needs. It can take several minutes.

   ```
   py -m pip install --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu -r requirements.txt
   ```

   The extra part helps Windows get a ready-made brain package,
   so you do not need a C++ compiler.
5. Check Jarvis. Copy this line and press Enter:

   ```
   py main.py --check
   ```

   Read the result slowly:
   - "Brain: OK" means the brain works.
   - "Microphone: ready" means Jarvis can hear you.
   - "Microphone: not ready" means typing still works.
     Check step 5 in Way 1 (microphone settings), then run the check again.
6. Start Jarvis:

   ```
   py main.py
   ```

   Typing mode only:

   ```
   py main.py --text
   ```

## If something goes wrong

- **"py is not recognized"**: Python was not added to PATH.
  Install Python again and tick **Add python.exe to PATH**.
- **Microphone not ready**: do the microphone steps in Way 1, step 5.
  Then close Jarvis and open it again.
- **Brain not reachable**: check your internet.
  Or install Ollama from https://ollama.com and run:
  `ollama pull qwen2.5-coder:7b`
- **pyaudio will not install** (Way 2 only):
  Jarvis still works in typing mode without it.
  The Jarvis.exe in Way 1 already includes it.

## The hologram screen

Opening Jarvis shows the hologram: glowing blue rings and one big
word — READY, LISTENING, SPEAKING, or THINKING.

Want the big hologram page on its own?

- Easiest: double-click **hologram.bat** in the Jarvis folder.
  It opens in Edge or Chrome. Tap **Listen** and talk.
- Or in PowerShell, in the Jarvis folder, run: `py hologram.py`
- While Jarvis is running, the hologram page is also at
  `/hologram.html` on the Jarvis web address (same address as the
  phone link, with `hologram.html` at the end).
