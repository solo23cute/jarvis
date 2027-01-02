# Jarvis's Own Brain — What Happens on First Run

Jarvis's brain runs **inside Jarvis**. There is no other program to
install, open, or keep running — no Ollama, no server, no account, no
API key. You open Jarvis; his brain starts with him and stops with
him. And there is **nothing to download**: the brain is inside.

## First run: nothing to download — the brain is inside

Jarvis ships with his brain already in the package: the model file
(the weights he thinks with) is bundled inside Jarvis itself, next to
the runtime that runs it. Open Jarvis like normal and he thinks with
his own brain from the first minute. Ask him **"own brain status"**
any time — he will tell you the model he is thinking with.

The brain he ships with is the shelf's steady pick:
`qwen2.5-1.5b-instruct-q4_k_m.gguf` (Qwen2.5-1.5B-Instruct, Q4_K_M,
Apache-2.0, about 1.0 GB) — small, quick, and happy on a modest
graphics card.

## Bigger brains are optional shelf extras

If you ever want Jarvis to think with a bigger brain, those live on
his brain shelf and are **optional extras** — never required, never
asked for on first run. Say **"download your brain model"** and
Jarvis asks you to confirm, then downloads a bigger model (for
example the ~4.7 GB Qwen2.5-Coder-7B Q4, picked for a 6 GB graphics
card) into his own folder. Switching between the built-in brain and
any extras is done from the same brain picker as always. If an extra
is ever deleted, Jarvis quietly goes back to the brain he shipped
with.

## Every run after that

Nothing to do. Opening Jarvis starts his brain; closing Jarvis stops
it.

## Notes

- Everything stays on your PC. The model file lives inside Jarvis,
  the thinking happens on your own graphics card, and nothing about
  the own brain talks to the internet.
- While Jarvis is thinking hard, games on the same PC may run a
  little slower — the brain and the game share the graphics card.
  That is normal.
- Packaging note for whoever builds the installer: the llama.cpp
  runtime and the bundled brain model must both be in the package —
  the `llama-cpp-python` package in Jarvis's Python environment (or
  a `llama-server` binary in Jarvis's `runtime/` folder), and the
  model file in Jarvis's `bundled_model/` folder. See
  `docs/OWN-BRAIN.md` and `EMBEDDED-BRAIN-WORKFLOW-DIFF.md`.
