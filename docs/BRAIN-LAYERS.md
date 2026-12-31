# Brain layers — how Jarvis's brain is put together

From the Jarvis brain research (2026-12-30): OpenJarvis's five
swappable layers, made explicit for Solo's Jarvis. The layers were
mostly already here, spread across modules; this page names them, so
a persona can swap **one** layer — its own model, its own memory —
without touching the rest. Everything below is original code in this
repo, free and local.

## The five layers

### 1. Intelligence — picking the model
- `model_picker.py` — hardware-aware: reads the machine's RAM, caps
  the model size to what fits (small ~4B / medium ~9B / large ~16B /
  xl ~34B), prefers the biggest **installed** model in the tier, and
  honours Solo's saved per-persona choices first. Never downloads.
- `config.py` — the standing settings (`OLLAMA_MODEL`,
  `LLM_BACKEND`, the GGUF path) the picker advises on.
- `model_profiles.py` — listing and switching installed Ollama
  models / GGUF files; the picker's `apply` goes through it.

### 2. Engine — running the model
- `brain.py` — Jarvis's transports in order: Ollama's native API,
  the built-in GGUF model file, the free keyless online brain
  (`free_brain.py`), the offline brain (`offline_brain.py`).
- `lilbear_brain.py` — the second brain, sharing those transports
  with her own prompt; tries the brain connector first **when Solo
  has enabled it**.
- `brain_connector.py` — the pluggable engine: any OpenAI-compatible
  local server (Ollama / LM Studio) becomes a brain, with a
  per-persona model choice and fallback to the transports above.
  See docs/BRAIN-CONNECTOR.md.

### 3. Agents — who is thinking
- `personas.py` — the persona registry: each persona is one
  definition (prompt, voice, memory partition, Deep Thought
  default, optional model) layered on the shared engine.
- `lilbear_brain.py` — a full second brain, not a prompt layer.
- `deep_thought.py` — the plan → draft → check → final mode any
  agent can be put in, per brain and per persona.
- `named_agents.py` — named helper agents for delegated jobs.

### 4. Tools & Memory — what it can do and what it keeps
- `tools.py` — the one registry every module adds its tools to;
  `agent.py` runs the turn loop over it.
- `learning_memory.py` — the authority memory: facts, projects and
  **lessons from Solo's corrections**, per-partition (shared +
  per-persona). Fed into every prompt.
- `memory_engine.py` — the wide net under it: facts extracted from
  conversation, stored per persona, recalled by meaning; lessons
  always win. See docs/MEMORY-ENGINE.md.
- `assistant.py` / `knowledge*.py` — the classic assistant data
  (reminders, lists, calendar) and the knowledge pack.

### 5. Learning — getting better from use
- `learning_memory.py`'s correction hook — a spoken correction
  becomes a lesson at once and applies from that very turn.
- `learning_loop.py` — periodic passes over the **local usage
  traces** (`~/.jarvis/traces.jsonl`, her words only): corrections
  that never became lessons, and requests she repeats, are queued
  as **suggestions**. Nothing is applied silently; applying goes
  through the learning memory's own functions, on Solo's word.

## Swapping one layer, by example

- *Ultron thinks bigger:* set Ultron's model in the connector or the
  picker (layers 1–2) — his prompt, voice and memory do not change.
- *Friday remembers separately:* Friday's facts land in her own
  memory-engine scope and learning-memory partition (layer 4) — the
  shared household memory is still visible to her, Ultron's is not.
- *A lesson for everyone:* apply a learning-loop suggestion in the
  shared scope (layer 5) and every persona's prompt carries it.

## Honest limits

- The picker recommends from RAM and installed-model names; it does
  not benchmark. A model at the tier cap can still be slow on a busy
  machine.
- The learning loop's mining is the learning memory's conservative
  correction detector plus repetition counting — it suggests little,
  on purpose, rather than learning things Solo never taught.
