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
- **The model ships inside Jarvis.** The packaged app carries a
  bundled GGUF at `config.BUNDLED_MODEL_PATH` (`bundled_model/` in
  the app): the shelf's vetted "steady-bear",
  `qwen2.5-1.5b-instruct-q4_k_m.gguf` (~1.0 GB, Apache-2.0).
  `own_brain.installed_models()` always counts it, and `config.py`
  selects it when no other model has been picked — so the own brain
  is awake on a fresh install with nothing to download. Optional
  bigger GGUFs can still land in `model_profiles.MODEL_DIR`
  (`jarvis_models/`) through the approval-gated
  `model_profiles.install_local_model`; they are shelf extras,
  never a first-run requirement. Only a copy of Jarvis with no
  model anywhere has the own brain asleep, and then the status
  tools say the model is missing from that copy — they never pitch
  a download. See `SETUP-PC.md`.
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

- `own_brain_status` — awake/asleep, runtime form, model
- `own_brain_models` — the bundled brain plus any GGUF files in Jarvis's model folder
- `own_brain_download_model` — the approval-gated download of an OPTIONAL bigger brain
- `own_brain_ask` — ask the own brain directly (falls back gracefully)

## The bundled brain (packaging)

The brain ships **inside** Jarvis. At packaging time the build (see
`EMBEDDED-BRAIN-WORKFLOW-DIFF.md` at the repo root):

- downloads the bundled model — `qwen2.5-1.5b-instruct-q4_k_m.gguf`
  from `Qwen/Qwen2.5-1.5B-Instruct-GGUF` (the shelf's vetted
  "steady-bear", Apache-2.0, ~1.0 GB) — into `bundled_model/`, and
- packs that folder into the exe (`--add-data
  "bundled_model;bundled_model"`), so `config.BUNDLED_MODEL_PATH`
  resolves inside the shipped app.

`config.py` selects the bundled model automatically when Solo has
not picked another one, and `own_brain.installed_models()` always
counts it — so a fresh install detects its own brain as awake from
the first run, with no download prompt anywhere (the launcher's old
first-run prompt is gone). Bigger models stay available as optional
shelf extras through `own_brain_download_model` /
`model_profiles.install_local_model`; they are never required.

The llama.cpp runtime is bundled the same way it always was: the
`llama-cpp-python` wheel is installed by the build (and collected
into the exe), or a `llama-server` binary can sit in the app's
`runtime/` folder. A real on-PC test — install Preview 5, hold a
conversation with the bundled brain, watch VRAM — remains for a
session with Solo at her PC.

## How it differs from the brain connector

`brain_connector.py` (PR #59) plugs in an OpenAI-compatible model
server that runs as its own program. That is no longer the own-brain
design: Solo's clarification retired it for this purpose. The
connector remains available as the opt-in extra it always was; the
own brain supersedes it as Jarvis's default local brain.
