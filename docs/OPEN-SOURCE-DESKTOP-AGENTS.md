# Open-source screen agents, dictation and computer-use capabilities

Updated 2026-12-27. This is a curated integration register, not a claim that every repository on GitHub has been discovered. The ecosystem changes quickly; review upstream releases, security advisories and licenses before adopting additional code.

## What Jarvis already had

Jarvis already includes several of the core ideas:
- `desktop_agent.py`: screenshot → vision-model decision → validated click/type/key/scroll action → inspect again. It has guide, dry-run, drive and background modes, an Esc stop listener and approval for risky steps.
- `jarvis_vision.py`: local screen question answering with a pointer overlay.
- `walkthrough.py`, `buddy_draw.py` and `routines.py`: guided tutorials, on-screen circles/arrows/sketches and scheduled voice routines.
- `voice.py`: Vosk, faster-whisper, Windows Speech and optional Google recognition; Piper/system/optional Edge TTS.
- `mcp_server.py` and `mcp_tools.py`: MCP server/client foundations.

This expansion exposes these through one shared tool adapter, so the Jarvis model can call them from the normal conversation flow.

## Projects reviewed

| Project | License | Useful capabilities | Jarvis treatment |
|---|---|---|---|
| [Clicky / HeyClicky open-source base](https://github.com/farzaa/clicky) | MIT | Push-to-talk, screen capture, spoken answers, cursor overlays and point-to-element tags | Feature/architecture reference; native Jarvis screen helper and pointer already provide overlapping functionality. No source copied. |
| [Clicky-HeyClicky](https://github.com/Pendia/Clicky-HeyClicky) | MIT | Community fork of the Clicky base | Track as a fork, not a separate engine to bundle. |
| [ClickyX](https://github.com/unn-Known1/clickyX) | MIT | Cross-platform companion, overlay, computer-use runtime, local bridge and skills | Further feature reference; do not run a second desktop agent alongside Jarvis. |
| [clicky-win](https://github.com/jaysprogram/clicky-win) | No license detected | Windows screen Q&A and cursor pointers | Reference only; do not copy or redistribute code without a license. |
| [OpenWhispr](https://github.com/OpenWhispr/openwhispr) | MIT | Cross-platform dictation, local Whisper/Parakeet, cloud opt-in, translation, meeting transcripts, diarization, voice assistant and notes | Integrate compatible local dictation and transcription workflows into Jarvis; keep cloud use opt-in. Do not import the full Electron application. |
| [OpenWhisper](https://github.com/sagivo/openwhisper) | MIT | Fully local Whisper.cpp transcription, local LLM cleanup, hotkey, clipboard insertion and cross-platform desktop shell | Reference for local-first dictation and cleanup; Jarvis keeps its Python voice stack. |
| [Open Skydive](https://github.com/Anil-matcha/open-skydive) | MIT | Voice/screen computer-use agent, visual planning, typed actions, dry-run, step checks and MCP tools | Reference for step validation, task logs, stop/takeover and MCP control. Jarvis uses its existing desktop agent instead of running two competing agents. |
| [openSkydive](https://github.com/ThinkFlowLab/openSkydive) | Apache-2.0 | Cross-platform agent, MCP, local or hosted models, step checks and native platform adapters | Architecture reference; Windows/macOS/Linux adapters and accessibility-tree work are future improvements. |
| [Opensky](https://github.com/saadkamal/opensky) | MIT | Voice/text desktop control, pointing, local model options, multilingual input and app automation | Reference for model/provider flexibility, languages and user-facing workflows. |
| [OpenSkydive (early project)](https://github.com/openskydive/skydive) | No license detected | Local-first Rust architecture proposal and platform adapters | Research only; work in progress and no license found, so no code copied. |
| [Open Skydive (Valen Team)](https://github.com/Valen-Team/open-skydive) | Apache-2.0 | Cross-platform screen/voice desktop agent | Additional implementation to review for compatible platform patterns. |

## Implemented in Jarvis branch

- `dictation.py`: system-wide dictation with spoken punctuation, new lines, paragraphs, undo/delete phrase, clipboard restore and OS-specific paste shortcut. It reuses configured Vosk, faster-whisper and Windows Speech. Google recognition is disabled unless the user explicitly sets `JARVIS_DICTATION_ALLOW_CLOUD=1`.
- `computer_use.py`: normal Jarvis tools for inspecting the current screen, starting/status/stopping a desktop task, starting/status/stopping dictation, and reporting current capabilities.
- `tools.py`: registers these tools into the shared command registry used by Jarvis's conversation flow.
- `brain.py`: its dynamic system prompt reads the live tool registry, so the model sees newly added commands rather than a stale list.
- Screen inspection uses Jarvis's local Ollama vision model. It captures the primary display only in the current implementation.

## How to ask Jarvis

- "Jarvis, look at my screen and show me where the export button is."
- "Jarvis, walk me through setting up this application."
- "Jarvis, start dictation. Type what I say into this document."
- "Jarvis, stop dictation."
- "Jarvis, plan how to organize these files, but don't change anything." (guide/dry-run)
- "Jarvis, open the settings and change the display brightness." (desktop drive task; approval is still required for risky actions)
- "Jarvis, show me the current desktop task status."
- "Jarvis, stop what you're doing."

## Safety and privacy

- Screen inspection happens only when requested. The current vision path sends the screenshot to the configured local Ollama model; it does not upload it to a cloud vision provider.
- Dictation is local-first. Cloud recognition is off by default and requires the explicit environment opt-in above.
- Desktop drive mode is a real mouse/keyboard operator. Guide and dry-run modes do not perform clicks or typing.
- Risky actions (send, submit, pay, purchase, delete, erase, and similar) require separate approval. The user can stop the desktop agent with Esc.
- The agent must pause when the user takes over the mouse. Never defeat app permissions, OS security prompts or authentication safeguards.
- Do not automate payments, purchases, credential entry, or sensitive account changes without explicit approval at the point of action.
- Never silently install third-party applications, models or services.

## Known gaps before calling this complete

- The screen helper currently captures one primary display; multi-monitor support needs a tested capture/coordinate adapter.
- Native accessibility-tree querying (Windows UI Automation, macOS AXUIElement, Linux AT-SPI) is not yet integrated.
- Parakeet model download/selection and the full OpenWhispr meeting suite (speaker diarization, voice fingerprinting, meeting calendar detection, translation hotkeys and semantic notes) are not yet ported as full features.
- Meeting diarization, voice fingerprinting, meeting calendar detection, translation hotkeys and semantic note search are not yet ported as full features.
- Jarvis's screen/desktop actions and dictation need physical Windows testing; Linux/macOS require platform-specific permission and input tests.
- Do not claim upstream application features are present merely because their repositories are listed here.

## License and provenance

No third-party source files are copied by this integration. The table records upstream licenses as found in GitHub repository metadata on 2026-12-27. MIT and Apache-2.0 projects can be considered for future code-level reuse only after reviewing the exact files, dependencies, notices, patents and attribution requirements. Projects with no detected license are research references only. Preserve each upstream project's attribution and license if code is ever imported.
