# Learning memory — a memory like lilbear's

Solo asked for Jarvis to have a memory like lilbear's: remember Solo,
her picks and her projects between sessions — and **learn from
corrections**, so when Solo corrects Jarvis once, he does not make the
same mistake again. That is `learning_memory.py`.

## How it works

- **Where it lives:** plain files in `~/.jarvis/memory/` (override:
  `JARVIS_MEMORY_DIR`). One JSON file per partition, indented so Solo
  can open and read them, plus a `memory.txt` that renders everything
  in plain words and is refreshed on every change. Nothing is sent
  anywhere; there are no keys and no services.
- **What it stores:** entries with a kind — `fact`, `preference`,
  `project`, or `lesson`. A **lesson** is a correction: what was wrong
  and what is right instead ("Correction: it is 'Wednesday', not
  'Tuesday'.").
- **How learning happens three ways:**
  1. *By voice:* "remember that ...", "what do you remember about
     ...", "forget that ..." (deterministic, in `quick_commands`), and
     the tools `learn_remember`, `learn_recall`, `learn_forget`,
     `learn_correction`, `learning_memory_status`.
  2. *By correction:* `agent.run_turn` passes every message through
     `learning_memory.note_user_message()`. A clearly-shaped correction
     ("don't say X, say Y", "no, not Tuesday — Wednesday", "actually,
     it's ...", "stop calling me ...") is saved as a lesson at once,
     and a note about it is added to that same turn's system prompt so
     the brain applies it immediately, not just next time.
  3. *By prompt:* `brain.system_prompt()` and
     `lilbear_brain.system_prompt()` append `memory_summary()` — the
     facts and projects, and the lessons under the heading "Lessons
     Solo taught you — always apply these". What Jarvis learned is in
     front of the model on every turn, for both brains.
- **Partitions:** `shared` is the common memory. A persona (see
  `docs/PERSONAS.md`, its own branch) can have a **private partition**
  named by its id. Facts about Solo default to shared; naming a persona
  in the learn tools stores/searches its private partition, and
  `memory_summary(persona=..., include_shared=...)` — the exact call the
  personas branch makes — returns the private partition plus shared.
  With no personas module present, everything simply lives in
  `shared`.

The classic assistant memory (`assistant.py`: remember / recall /
forget) still exists and still feeds the prompts; the learning memory
sits beside it with kinds, lessons and partitions. The deterministic
"remember that ..." phrase now lands in the learning memory first.

## Honest limits

- **Recall is word-matching, not meaning-matching.** There is no
  embedding model: recall finds entries that share words with the
  question. A fact stored as "my stream starts at seven" will not be
  found by asking about "broadcast time". This is deliberate — it is
  explainable, it works offline, and it never invents a match.
- **Lessons apply through the prompt.** A small local model reads the
  lessons every turn, but it can still slip, especially in long
  conversations; it will not reason about Solo's preferences the way
  lilbear on Muse does. The lessons make the local brain *more
  careful*, not smarter.
- **Correction detection is conservative.** Only clearly-shaped
  corrections are saved automatically; a correction phrased unusually
  may be missed (the `learn_correction` tool still catches it when the
  brain uses it). Everyday sentences like "no problem" or "I actually
  like it" are never treated as corrections.
- Facts are stored as Solo said them; Jarvis does not verify them, and
  a wrong fact stays until Solo forgets or corrects it.

## Tests

`tests/test_learning_memory.py` — storage round-trips, kinds and
dedupe, partitions (private vs shared), forget, corrections and the
detector (including the everyday sentences that must NOT match), the
prompt summary, the text mirror, and the tools.
