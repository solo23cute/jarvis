# Creative Brain — original local cognition

Creative Brain is an original, model-free reasoning system built into Jarvis.
It does not download or load public model weights and does not call a hosted
inference API. Its Python modules run in Jarvis's own process.

## What it does today

- Classifies common task intents (debug, build, design, plan, compare, explain).
- Extracts explicit constraints from the request.
- Decomposes tasks into transparent, repeatable steps.
- Retrieves relevant saved Creative Brain lessons from Jarvis's local learning memory.
- Returns the same structured reply format used by Jarvis's conversation agent.

## What it does not claim

This is not a trained neural language model. It does not have broad learned
world knowledge, fluent open-ended generation, code synthesis, or human-level
reasoning. For those tasks it can organize work and use existing Jarvis tools
only where the surrounding agent explicitly supports them. It must say when
its deterministic rules are insufficient rather than invent an answer.

## Privacy and operation

- No model file, model installer, API key, paid inference, Ollama, or external
  inference server is required.
- Processing and memory retrieval happen locally.
- It reuses Jarvis's existing local learning memory; it does not overwrite
  Jarvis or Lilbear memory.
- The existing Jarvis, Lilbear, and persona routes remain separate.

## Future growth

New reasoning rules, domain knowledge packs, planners, and testable skills can
be added as original code. A future learned neural model would be a separate,
optional enhancement and must never be silently installed or required.
