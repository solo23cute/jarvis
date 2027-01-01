# Jarvis's Own Brain

Solo's direction (2027-01-01, clarified the same day): Jarvis should
have his **own** brain, and it must run **by itself inside Jarvis** —
no external programs for Solo to install or run (no Ollama, no LM
Studio), no rented GPU, no API, no accounts, no keys. She opens
Jarvis; the brain is simply there.

## Design

`own_brain.py` is the integration. Inference runs through **llama.cpp
(MIT)**, carried by Jarvis as an internal component in one of two
forms, resolved in order:

1. **In-process** — the `llama_cpp` Python binding loaded in Jarvis's
   own process (the same engine `brain._chat_llamacpp` uses).
2. **Bundled binary** — a `llama-server` executable in Jarvis's own
   `runtime/` folder (app folder, or the assistant data folder's
   `runtime/`; override with `JARVIS_RUNTIME_DIR`). Jarvis starts it
   as a child process on a loopback port he picks, health-checks it,
   and terminates it on exit. It is a part of Jarvis, started and
   stopped by Jarvis — never a program Solo opens.

Both sit behind one small runtime interface (`probe / start / stop /
chat`), which is also the seam the tests fake
(`own_brain.register_runtime`).

## Behavior

- **Auto-start / auto-stop.** `main.py` calls `own_brain.warm_up()`
  on a background thread at startup: detection runs and, when a
  runtime and a model are present, the model starts loading at once.
  `own_brain.stop()` (and atexit, for the child process) shuts it
  down. Startup never blocks on the brain.
- **Default, not opt-in.** `brain.chat` tries the own brain first
  (active persona, JSON reply protocol). The Jarvis persona therefore
  defaults to his own brain whenever it is awake. Every failure falls
  through silently to the existing chain: embedded model file → free
  online brain → offline brain.
- **The model is a file in Jarvis's folder.** GGUF weights live in
  `model_profiles.MODEL_DIR` (`jarvis_models/`). No file yet → the
  own brain is asleep, the fallback serves, and the status tools
  explain the one-time free in-Jarvis download
  (`model_profiles.install_local_model`, approval-gated; recommended
  `qwen2.5-coder-7b-instruct-q4_k_m.gguf`, ~4.7 GB, fits 6 GB VRAM;
  fallback a ~3B Q4). See `SETUP-PC.md`.
- **Model choice is the picker's.** `model_picker.py` (layer 1)
  informs which installed GGUF loads, and the own brain is listed by
  the picker as a first-class choice, "Jarvis's own brain
  (embedded)" — ask for `brain_model_choices`.
- **Memory is the existing per-persona memory.** `own_brain_ask`
  builds its prompt from `personas.system_prompt` plus
  `memory_engine.recall_for_prompt`, and notes the conversation back
  with `memory_engine.note_conversation`. No parallel memory exists.
- **Never hangs.** Detection is cached (10 s). Chat runs on a daemon
  worker thread joined with the caller's timeout; a stalled runtime
  raises `OwnBrainUnavailable` and the fallback answers. Streaming
  (`on_token`) is supported by both runtime forms.

## Tools

- `own_brain_status` — awake/asleep, runtime form, model, first-run help
- `own_brain_models` — GGUF files in Jarvis's model folder
- `own_brain_download_model` — the approval-gated one-time download
- `own_brain_ask` — ask the own brain directly (falls back gracefully)

## What remains for packaging (honest)

The integration, lifecycle, launcher, and tests are complete, but
**the llama.cpp runtime binary/library is not in this repo copy** —
it is bundled at packaging time, on Solo's PC:

- either `pip install llama-cpp-python` (a wheel built for her
  RTX 1660 Ti) into Jarvis's Python environment, or
- place a Windows `llama-server.exe` (llama.cpp release build, MIT)
  into the app's `runtime/` folder.

Until one of those is present, detection truthfully reports the own
brain asleep ("runtime is not bundled in this copy yet") and the
built-in brains serve. A real on-PC test — install the runtime,
download the model, hold a conversation, watch VRAM — also remains
for a session with Solo at her PC.

## How it differs from the brain connector

`brain_connector.py` (PR #59) plugs in an OpenAI-compatible model
server that runs as its own program. That is no longer the own-brain
design: Solo's clarification retired it for this purpose. The
connector remains available as the opt-in extra it always was; the
own brain supersedes it as Jarvis's default local brain.
