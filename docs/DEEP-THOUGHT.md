# Deep Thought

A slower, more careful way for Jarvis's brains to answer — for the
questions where getting it right matters more than answering instantly.

## What it does

When Deep Thought is on, a brain does not answer in one pass. It works
through four short stages first, all in its own voice:

1. **Plan** — break the question into steps. No answering yet.
2. **Draft** — write a draft answer that follows the plan.
3. **Check** — re-read the draft hunting for mistakes: wrong facts, bad
   maths, missed parts of the question, unclear steps. Answer "OK", or
   list the fixes needed.
4. **Final** — if fixes were listed, one last pass applies them. If the
   check said OK, the draft stands.

## Free and fast — how both stay true

- **Free:** every stage runs through the brains' own existing engines
  (`brain.chat` / `lilbear_brain.chat` — Ollama, the built-in model file,
  or the free fallbacks those already use). No new service, no API key,
  nothing that costs money.
- **Fast everyday path untouched:** Deep Thought is a mode, never a tax
  on every answer. With the mode off, questions take exactly the quick
  single-pass path they always did. The deep pass costs up to four model
  calls, so it is spent only where it is asked for.

## Three ways to use it

- **Ask once:** say "think deep" (also "think hard", "think it through",
  "think step by step", "really think"…) in a question to a brain — the
  trigger words are stripped and that one question goes deep.
- **Ask by tool:** `ask_deep(question, brain)` runs the pass on Jarvis,
  Lilbear, or the active brain.
- **Leave it on:** `deep_thought_mode('on')` sets it for every brain, or
  `deep_thought_mode('on', brain='lilbear')` for one brain only — a
  per-brain setting always wins over the global one. Settings live in
  `~/.jarvis/deep_thought.json` (override: `JARVIS_DEEP_THOUGHT`).

Because it builds on the shared brain transports, the persona brains
layered on the lilbear brain (Batch 3's persona system, and the Ultron
profile in PR #31) get Deep Thought the same way: per-persona deep
settings are just per-brain settings once those profiles resolve to a
brain transport.

## Honest limits

Deep Thought makes a small local model more careful, not smarter: the
check pass catches slips the same model can recognise, and a wrong fact
the model believes can survive all four stages. It also cannot use tools
mid-pass — tool work stays on the normal ask path.
