# Uncensored and open-source Jarvis ecosystem

Research snapshot: 2026-12-27. This is a curated set of publicly discoverable projects, not a claim that every Jarvis fork or uncensored assistant on the internet has been found.

## Meaning of "uncensored" in this Jarvis

Jarvis should be frank, imaginative and nonjudgmental for lawful creative work. That includes adult fictional themes, dark humor, fictional violence, mature game/art direction, software engineering, reverse engineering of the user's own projects, and authorized security education. It should not lecture or refuse merely because a topic is mature or unconventional.

Creative freedom is not a blanket removal of execution boundaries. Jarvis must still avoid enabling real-world harm, exploitation, unauthorized intrusion, credential theft, destructive malware or abuse. It must ask before publishing, purchases, deletion, account changes, privileged actions and other consequential external side effects. Model tone and tool permissions are separate controls.

Jarvis's current base persona already states that uncensored mode is on for lawful requests. This integration adds a source catalog and makes the brain consult it; it does not claim a new no-limits model has been trained.

## Projects reviewed

| Project | License from GitHub metadata | Relevant capabilities and integration decision |
|---|---|---|
| [OpenHoof](https://github.com/OpenHoof-AI/OpenHoof) | MIT | Local-first gateway, many messaging channels, voice wake/talk, multi-agent routing, skills and live canvas. Reuse architecture ideas; do not adopt its blanket no-guardrails execution stance. |
| [Ship-Systems/Jarvis](https://github.com/Ship-Systems/Jarvis) | ISC | Isolated YOLO-mode conversation thread with separate model, history, workspace, read-only tools and audit log. Strong design reference for a separately labeled creative sandbox; no automatic access to private accounts or external side effects. |
| [Jarvis Workshop](https://github.com/vyva360-byte/jarvis-workshop) | MIT | Swappable brains, voice switching, MCP, desktop tools, role presets, memory and background coding jobs. Reference for model profiles and customizable expert roles. |
| [OpenJarvis](https://github.com/open-jarvis/OpenJarvis) | Apache-2.0 | Stanford local-first personal AI framework, on-device inference, model routing, evaluation and local learning traces. Reference for efficient local model selection and evaluation. |
| [Open.Jarvis](https://github.com/dmrr35/Open.Jarvis) | MIT | Windows-first voice/text assistant, local command routing, provider fallback, diagnostics and privacy controls. Reference for provider routing and diagnostics. |
| [PersonalJarvis](https://github.com/Robee99/PersonalJarvis) | Apache-2.0 | Multi-agent orchestration, coding CLIs, browser/desktop agents, plugins, MCP, background tasks and inspectable approvals. Reference for delegated project work. |
| [jarvis-local-public](https://github.com/Dpungee/jarvis-local-public) | Apache-2.0 | Persistent chats, governed memory, multi-agent coordination and permission-scoped tools. Reference for memory and scoped agent permissions. |
| [Daan298261/Jarvis / ANZU](https://github.com/Daan298261/Jarvis) | Not verified (GitHub API did not return repository metadata) | Research result describes a local-first desktop agent with HUD, local GGUF models, voice, browser, Office and Android companion. Verify the repository and license before code reuse. |
| [Open-source abliterated model discussion](https://github.com/Daan298261/Jarvis/issues/198) | Issue discussion, not a model license | Proposes a small presentation worker for language, tone, humor and response length. Useful architecture idea: presentation can adjust tone without changing factual content or tool calls. |

## What is actually added in this branch

- `uncensored_ecosystem.py`: two callable brain tools. One explains the researched open-source projects and their status; the other gives Jarvis its creative-freedom policy.
- `tools.py`: registers the catalog and policy tools in Jarvis's shared tool registry.
- `brain.py`: instructs Jarvis to consult the catalog when asked about uncensored Jarvis projects and to apply the creative-freedom policy to lawful creative requests.

## Model choices versus application projects

An uncensored/abliterated model checkpoint is not the same thing as an assistant application. Jarvis should support configurable local model profiles rather than hard-code an unverified checkpoint. Before offering a model for installation, check its publisher, model card, license, quantization, context size, memory/VRAM requirements, download size and provenance. Never download or execute arbitrary model or repository code without user approval.

The user's documented Windows baseline (i7-9750H, 16 GB RAM, GTX 1660 Ti Max-Q 6 GB VRAM) makes small quantized local models a practical starting point; large 20B+ models may be slow or exceed available memory. Remote inference, if configured, must be clearly identified as remote.

## Local model profile management added

Jarvis now has `list_local_models` and `select_local_model` tools:
- Inventory reads installed Ollama model tags from the local Ollama service and reports the configured GGUF file.
- Ollama switching accepts only an exact model already installed locally.
- GGUF switching accepts only an existing `.gguf` file path.
- The selected identifier is saved in Jarvis's assistant data folder and restored on next startup.
- This does not download model weights, execute repository scripts, or enable cloud inference. If the chosen local model becomes unavailable, Jarvis's existing backend fallback behavior still applies.

On the documented 6 GB VRAM / 16 GB RAM PC, start with small quantized 3B–7B models and benchmark before attempting larger models. The tool reports actual installed models when it runs on the user's computer; this development session cannot inspect that PC's local Ollama installation.

## Future integration targets

1. Add a separately named **Creative / Unfiltered** model profile with its own conversation history and clear model identity. Do not silently switch the default Jarvis brain.
2. Add a local model compatibility scan and benchmark for the actual PC before recommending/downloading model weights.
3. Add configurable presentation controls: directness, warmth, humor, verbosity and language. These must not rewrite code, JSON, commands or factual content.
4. Add sandboxed agent workspaces and per-tool permission scopes inspired by isolated YOLO-thread and governed-agent designs.
5. Add multi-agent orchestration that delegates research, coding, art, animation, 3D and testing tasks, then verifies outputs before reporting completion.

These future targets are not claimed complete merely because they are documented here.

## License and provenance

The Jarvis repository is MIT licensed. This branch adds no copied third-party source code; it adds project descriptions and integration guidance. If code is imported later, preserve the upstream license/NOTICE, review dependencies and security, and keep each project isolated where practical. GitHub metadata licenses are a first-pass indicator, not a substitute for reviewing the actual license files.
