# Brain connector — any local model server becomes a brain

From the Jarvis brain research (2026-12-30): the pattern used by
aboell/jarvis-assistant, re-engineered in original code as
`brain_connector.py`.

## What it does

- Talks to any **OpenAI-compatible local model server** — Ollama
  (`http://localhost:11434/v1`) or LM Studio
  (`http://localhost:1234/v1`) — over the standard
  `/v1/chat/completions` and `/v1/models` endpoints.
- **Loopback only.** The endpoint must be on this computer
  (localhost / 127.0.0.1 / ::1). There is deliberately **no API-key
  support**: local servers need no key, so no key is stored, typed, or
  shown anywhere.
- **Per-persona models.** A persona can name its own model, in order
  of precedence: an explicit choice for one call, the connector's
  per-persona setting, the persona definition's own `model` field,
  the connector's default model, then the first model the server
  lists.
- **Tool-calling passthrough.** `chat()` returns reply text in the
  same shape as `brain.chat`, so the brains' JSON reply protocol
  works unchanged; `chat_with_tools()` passes OpenAI-style tool
  definitions through and returns the server's full assistant
  message, native `tool_calls` included.
- **Graceful fallback.** `chat_or_fallback()` uses the connector
  when a server answers and the built-in brains (Ollama's native
  API, the local model file, the free online brain, the offline
  brain) when none does.

## Wiring

`lilbear_brain` tries the connector **first, only when it is
enabled** in the settings — it is **off by default**, so installing
this changes nothing until Solo turns it on
(`brain_connector_set` with `enable='on'`, or edit
`~/.jarvis/brain_connector.json`; env override for the settings
path: `JARVIS_BRAIN_CONNECTOR`).

## Tools

- `brain_connector_status` — on/off, endpoint, whether a server
  answers, its models, the per-persona choices.
- `brain_connector_models` — the models the server offers right now.
- `brain_connector_set` — set the endpoint, a default model, a
  per-persona model, or turn the connector on/off.
- `brain_connector_ask` — ask the connected local brain a question
  directly (with fallback to the built-in brains).

## Honest limits

- The connector speaks to a server **on the same computer**. The
  phone keeps using its own on-device brain and the phone-link; it
  does not proxy through the PC's connector.
- A model only thinks as well as it runs: a small model on a small
  machine answers slowly. `model_picker.py` (see
  docs/BRAIN-LAYERS.md) recommends a size the machine can carry.
- Native tool-calling depends on the model/server supporting it;
  the brains' JSON reply protocol works either way.
