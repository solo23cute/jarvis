# Jarvis's Own Brain — What Happens on First Run

Jarvis's brain runs **inside Jarvis**. There is no other program to
install, open, or keep running — no Ollama, no server, no account, no
API key. You open Jarvis; his brain starts with him and stops with
him. This page only explains the one thing that happens once: the
first-run model download.

## First run: one free download, from inside Jarvis

The brain itself (the llama.cpp runtime) is carried inside Jarvis.
What he needs once is a **model file** — the weights his brain thinks
with. It is a single free download, done from inside Jarvis, and it
lands in Jarvis's own folder (`jarvis_models` in his data folder).

1. Open Jarvis like normal. If no model is there yet, Jarvis still
   works — his built-in backup brains answer — and his own brain
   reports itself "asleep" and says why.
2. Say **"download your brain model"** (or run `python get_model.py`
   from Jarvis's folder). Jarvis asks you to confirm, then downloads:
   - **Recommended:** `qwen2.5-coder-7b-instruct-q4_k_m.gguf`
     from `Qwen/Qwen2.5-Coder-7B-Instruct-GGUF` — about **4.7 GB**.
     The Q4 size is picked for your graphics card (RTX 1660 Ti
     Max-Q, 6 GB of video memory): it fits with room to spare.
   - **Smaller fallback:** `Llama-3.2-3B-Instruct-Q4_K_M.gguf`
     from `bartowski/Llama-3.2-3B-Instruct-GGUF` — about 2 GB, if
     the big one ever feels slow.
   The download is anonymous and free — no Hugging Face account, no
   token. Jarvis renames the file to a plain local name when it lands.
3. Restart Jarvis (or just ask something). On startup he finds the
   model, loads it with his own embedded runtime, and from then on
   he thinks with his own brain. Ask him **"own brain status"** any
   time — he will tell you the model he is thinking with, or plainly
   say his own brain is asleep and why.

## Every run after that

Nothing to do. Opening Jarvis starts his brain; closing Jarvis stops
it. If the model file is ever deleted, Jarvis quietly goes back to
his backup brains and will tell you the download fixes it.

## Notes

- Everything stays on your PC. The model file lives in Jarvis's
  folder, the thinking happens on your own graphics card, and
  nothing about the own brain talks to the internet after the
  one-time download.
- While Jarvis is thinking hard, games on the same PC may run a
  little slower — the brain and the game share the graphics card.
  That is normal.
- Packaging note for whoever builds the installer: the llama.cpp
  runtime must be bundled with Jarvis — either the `llama-cpp-python`
  package in Jarvis's Python environment, or a `llama-server` binary
  in Jarvis's `runtime/` folder. Until one of those is in the
  package, Jarvis honestly reports his own brain as asleep and uses
  his backup brains. See `docs/OWN-BRAIN.md`.
