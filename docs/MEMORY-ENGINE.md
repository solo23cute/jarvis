# Memory engine — per-persona facts, under the learning memory

From the Jarvis brain research (2026-12-30): the Mem0 pattern —
extract facts from conversation, store them, recall them by meaning,
scoped per agent — re-engineered in original code as
`memory_engine.py`. No part of Mem0 (or its cloud) is used: the
paid hosted service is not needed and not touched.

## How it works

- **Extract.** Small, honest rules over what Solo says: relations
  ("my daughter is Fénix"), likes/dislikes ("I love spicy food",
  "I don't like horror films"), where she lives, what she is working
  on, and "remember that ...". Questions and unmatched sentences
  store nothing. No model guesses.
- **Store.** One JSON file per scope in
  `~/.jarvis/memory/engine/` (env override: the learning memory's
  `JARVIS_MEMORY_DIR`), readable by Solo like every Jarvis memory.
- **Scopes.** One private scope per persona plus the shared
  household scope — the same partitions the learning memory uses.
  A persona's facts are never recalled for another persona; shared
  facts are recalled for everyone. The default Jarvis persona uses
  the shared scope.
- **Recall.** Content-word overlap with light stemming and a small
  synonym table ("kid" finds the daughter fact). Explainable, local,
  and honest about what it is: there is no embedding model here.
- **Corrections win.** The learning memory's lessons are the
  authority. A fact using wording a lesson corrected away is never
  stored, and is filtered out of prompt recall. In
  `learning_memory.memory_summary()` the engine's block comes last,
  labelled "the lessons above always win".

## Wiring

- `agent.run_turn` calls `memory_engine.note_conversation()` on each
  user message (guarded), beside the correction hook. Facts said
  while a persona is active land in that persona's scope.
- `learning_memory.memory_summary()` appends
  `memory_engine.recall_for_prompt()` — so both brains' prompts (and
  persona prompts, which build on it) carry the engine's facts.

## Tools

- `memory_engine_status` — counts per scope, and where files live.
- `memory_engine_recall` — search extracted facts by meaning.
- `memory_engine_extract` — run extraction over a message right now.
- `memory_engine_forget` — forget extracted facts by their words.

## Honest limits

- Rule-based extraction only catches the shapes it knows; it will
  miss facts phrased unusually, and it never infers. The learning
  memory's explicit "remember that ..." remains the reliable path.
- Recall is word overlap, not true semantic search: a paraphrase
  with no shared content words will not match. The synonym table
  covers a handful of everyday cases only.
- Facts are stored as Solo stated them; if she misspeaks, the fix is
  a correction (which becomes a lesson and wins) or
  `memory_engine_forget`.
