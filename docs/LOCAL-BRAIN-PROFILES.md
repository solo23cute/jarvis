# Local brain profiles

Jarvis can add another independent local model without replacing its existing brain, tools, memory, voice, or personas.

## Add a model

Use the `install_ollama_model` tool with:
- `source`: the model identifier from a trusted Hugging Face or Ollama model card.
- `alias`: a short local name Jarvis will use, for example `jarvis-creative:4b`.
- `approved=true`: only after the user has explicitly approved downloading the model.

The installer uses Ollama's local API on this computer. It does not use a paid API, store a cloud key, run a shell command, or send conversation content to a hosted inference service. It downloads the weights, copies them to the chosen local alias, verifies the alias appears in Ollama, and switches Jarvis to it. The user's choice is saved in the normal model profile.

## Switch between brains

- Ask Jarvis to list local models.
- Select the desired installed model using `select_local_model`.
- The existing model picker and per-persona model overrides continue to work.
- Switching back to the previous model does not delete either model.
- The existing voice, memory, tools, project workspace, and approval settings remain shared and unchanged.

## Suggested profile for modest hardware

A 4B instruction model in Q4_K_M format is a practical optional profile for a Windows PC with 16 GB system RAM and a 6 GB graphics card. Its model file is about 2.5 GB; context cache and other running applications need additional memory. Start with a moderate context size and test responsiveness before making it the default.

The local alias `jarvis-creative:4b` is a display name only. It does not identify the upstream model's publisher or replace that model's own license. Keep the original model card and Apache 2.0 license notice with any redistributed weights. Model weights are downloaded separately by the user and are not committed to this repository.

## Boundaries

A model's response style and the assistant's permissions are separate. A different model does not receive extra access to files, accounts, devices, or external services. Existing approval prompts for consequential actions remain in force.
