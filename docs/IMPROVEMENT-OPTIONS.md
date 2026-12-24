# Jarvis improvement options (Dec 24 2026)

Current: voice AI assistant + coding partner, Windows/Android/Mac/iPhone web, MIT, model download, --check.
Common patterns in other GitHub Jarvis projects (original implementation, respect licenses):
1. Wake word ('Hey Jarvis') with push-to-talk fallback + clear listening indicator.
2. Command registry: one file listing commands (time, weather, open app, smart-home) so adding commands is easy.
3. Smart-home hooks (lights/plugs) behind user confirmation.
4. Memory notes: remember preferences locally, show/delete them.
5. Skills/plugins folder: drop-in command packs, like mods.
6. Better first-run check: `main.py --check` prints mic/speaker/model status in plain words.

Solo picks 1-2 first; small PR each, with tests.
