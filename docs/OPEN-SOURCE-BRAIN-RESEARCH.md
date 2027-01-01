# Open-source assistant research and Jarvis specialist brains

Updated 2026-12-31. This is a curated, ongoing review of public projects—not a claim that every GitHub repository has been reviewed. Upstream features, licenses and maintenance status change; re-check the exact repository and release before any code-level reuse.

## Integration rule

Jarvis is the product. Other repositories are research references, not dependencies to bundle wholesale. Implement original Jarvis code and design, preserve Jarvis's existing UI/personas/tools, and retain upstream notices only if specific code is later reused under a compatible license. Do not import projects with no clear license. Never copy proprietary branding, assets, prompts, documentation or source code.

All specialist brains below are free features inside Jarvis. They reuse the configured Jarvis reasoning engine and tool registry; no additional public model, separate paid provider, second server or subscription is required. The quality and availability of generated reasoning still depend on the configured engine. This is not a promise of unlimited free inference.

## Projects reviewed and feature lessons

| Project | Relevant public capabilities | Jarvis use |
|---|---|---|
| [PersonalJarvis](https://github.com/wolfbomb/PersonalJarvis) | Voice-first personal assistant, coding CLIs, browser/app control, skills, MCP and persistent memory; Apache-2.0 per repository | Study agent handoff, desktop workflows and unified skill discovery; Jarvis already has PC/phone tools and MCP foundations. |
| [OpenAgent](https://github.com/the-open-agent/openagent) | Self-hosted assistant, RAG knowledge base, autonomous agent loops, browser/computer use and MCP; Apache-2.0 | Study unified tool orchestration and retrieval; avoid duplicating Jarvis's existing computer-use and knowledge modules. |
| [MIRA](https://github.com/Vexillon-ai/MIRA) | Self-hosted multi-channel agent, editable wiki, long-term memory, voice, automations, background sub-agents and audit trail | Study editable memory, channel boundaries, proactive check-ins and auditability. |
| [Linger](https://github.com/simplexai-labs/linger) | Local personal agent, wiki memory shared across agents, proactive work, task delegation, voice and agent teams | Study local-first shared knowledge and background task coordination. Its model/runtime requirements are not silently added to Jarvis. |
| [NearSide / NovaPersonalAgent](https://github.com/deepnovacore/NovaPersonalAgent) | Local-first phone/desktop assistant, dual conversational/background brains, voice, source-backed memory, scheduled tasks and device sync; GPL-3.0 | Study front-brain/back-brain separation, editable source-backed memory and user-steerable background work. GPL-3.0 source is not copied into MIT Jarvis. |
| [OpenClaw](https://github.com/openclaw/openclaw) | Personal agent gateway, channels, skills and computer/browser integrations | Study channel adapters and permissioned tool architecture; no wholesale import or unsafe always-on behavior. |
| [Open Interpreter](https://github.com/OpenInterpreter/open-interpreter) | Natural-language computer interaction and local execution | Study constrained execution and user-visible computer actions; Jarvis retains its own confirmation and stop controls. |
| [OpenHands](https://github.com/All-Hands-AI/OpenHands) | Software engineering agents, repository workspaces, planning and test loops | Study isolated repository work, test evidence and reviewable changes; Jarvis keeps its own repository tool adapter. |
| [Letta](https://github.com/letta-ai/letta) | Stateful agents and explicit long-term memory management | Study memory lifecycle and context management; do not add a second database/runtime without need. |
| [Mem0](https://github.com/mem0ai/mem0) | Persistent memory extraction and retrieval | Study fact-level memory retrieval and updates; Jarvis already has learning_memory and memory_engine. |
| [Khoj](https://github.com/khoj-ai/khoj) | Personal knowledge assistant, document search and offline/self-hosted options | Study personal knowledge retrieval and source-aware answers. |
| [Open WebUI](https://github.com/open-webui/open-webui) | Self-hosted model interface, tools, knowledge and pipelines | Study model/tool discoverability; preserve Jarvis's existing UI rather than replacing it. |
| [Leon](https://github.com/leon-ai/leon) | Open-source personal assistant with modular skills and voice interaction | Study skill modularity and voice workflows. |
| [OpenVoiceOS](https://github.com/OpenVoiceOS) | Modular voice assistant stack, skills and device integrations | Study voice pipeline separation and hardware adapters. |
| [Rhasspy](https://github.com/rhasspy/rhasspy) | Offline voice assistant components and intent handling | Study offline intent recognition; verify current maintenance and individual component licenses before adoption. |
| [Hermes Agent](https://github.com/NousResearch/hermes-agent) | Agentic workflows, tools, memory and skills | Study reusable skill packaging and long-running task continuity; verify current upstream license and dependency posture before reuse. |
| [MiMo Code](https://github.com/XiaomiMiMo/MiMo-Code) | Terminal-native coding agent with long-horizon task workflows | Study task-state preservation and multi-step engineering; verify exact source/license before reuse. |
| [Nod](https://github.com/n8n-io/nod) | Isolated computer environment, browser/file/app actions and persistent memory (new project; inspect maturity carefully) | Study sandboxing and app connectors. Do not adopt experimental credential vault behavior without security review. |

## Additional recent feature findings

The latest repository documentation reinforces several useful design patterns:

- PersonalJarvis describes agent workspaces, persistent per-agent instructions/tools/schedules/memory, side-by-side coding agents, wake-word voice, dictation, offline speech options, plugin/MCP discovery, and explicit risk levels for actions. Jarvis should adapt these as native modules rather than requiring users to install another Jarvis distribution.
- MIRA documents opt-in proactive briefings, quiet hours, editable wiki memory, atomic fact retrieval, per-user/channel policy, sandboxed code execution, audit trails, and backup/restore. Jarvis should add the user-controlled policy and audit surfaces while reusing its current memory and tools.
- Linger highlights cross-agent wiki retrieval, nightly knowledge filing, proactive follow-ups, task delegation and end-to-end evaluation on everyday tasks. Jarvis should adopt explicit evaluation scenarios and user-approved proactive follow-ups rather than unattended account actions.
- Nod's recent computer-agent direction highlights isolated workspaces, browser/app connectors and local speech options. Treat it as experimental; never store payment credentials or secrets in an unreviewed vault, and keep computer actions permissioned.

## Specialist brains added to Jarvis

These are original Jarvis profiles, not cloned upstream agents. Each has a dedicated identity, domain instructions and private memory partition while sharing Jarvis's configured reasoning engine and existing tools.

| Brain | Responsibility |
|---|---|
| Research Brain | Source evaluation, web research, fact checking and evidence summaries |
| Engineering Brain | Architecture, coding, debugging, tests and code review |
| Idea Brain | Original ideation, writing, visual direction and prototyping (separate from the existing Creative Brain) |
| Planning Brain | Roadmaps, dependencies, priorities, scheduling and truthful progress recaps |
| Knowledge Brain | Personal knowledge organization, recall and learning explanations |
| Automation Brain | Routines, event triggers, workflows, integrations and reliability |
| Voice Brain | Speech recognition, TTS, wake words, dictation and conversational UX |
| Computer Brain | Screen understanding, browser/desktop tasks, accessibility and stop/takeover behavior |
| Security Brain | Privacy reviews, defensive threat modeling and dependency audits |
| Game Design Brain | Gameplay, levels, worlds, progression, balance and accessibility |
| Productivity Brain | Tasks, notes, calendar workflows and briefings |
| Design Brain | UI/UX, accessibility, responsive behavior and design systems |

Existing Jarvis, Lilbear, Creative Brain, Ultron, Friday, Edith, Vision, Karen, Oracle, Gecko, Veronica, Forge, Heimdall, Agata, Jocasta and file-defined personas remain distinct. Specialist brains supplement rather than replace them.

## Existing Jarvis capability overlap

Jarvis already has substantial foundations: agent.py and agent_workflow.py; brain.py, free_brain.py, offline_brain.py and brain_connector.py; personas.py, lilbear_brain.py, creative_brain.py, named_agents.py; learning_memory.py and memory_engine.py; research.py, knowledge_base.py, mcp_tools.py; computer_use.py, desktop_agent.py, walkthrough.py, screen_watch.py; voice.py and dictation.py; routines.py, timers.py, integrations.py, notifications_aloud.py; plus game/design/build systems. Specialist profiles should call these existing capabilities instead of creating competing subsystems.

## Next integration priorities

1. A native brain directory/selector in Jarvis's existing interface, with role, status, memory scope and active engine visible.
2. Agent workspace sessions: named tasks, saved plans, resumable state, branch/worktree isolation and reviewable output.
3. A risk-policy and action audit layer shared by voice, browser, desktop, coding and automation tools.
4. Optional, opt-in proactive briefings with quiet hours and clear pause/stop controls.
5. Personal wiki and source-linked memory editing, export, backup and restore.
6. Voice pipeline settings with local STT/TTS options only when the user chooses to install/configure them; no silent model downloads.
7. A regression evaluation suite of representative personal-assistant and coding tasks, measuring completion and safety rather than relying on demos.

## Licensing and cost policy

- Jarvis remains under its existing MIT license.
- A public GitHub repository is not automatically open source. No clear license means no code copying or redistribution.
- GPL-family projects (including NearSide's GPL-3.0 repository) are feature/architecture references only unless a deliberate license-compatibility review approves a code import.
- MIT/Apache licenses still require review of exact files, dependency licenses, copyright notices, patent clauses and attribution.
- Free Jarvis features must not be gated behind subscriptions or paid feature flags. Optional external services, hosted models, cloud speech APIs and third-party accounts must be clearly optional and may have their own costs.
- Local model inference is not magically costless: it uses storage, RAM/VRAM, CPU/GPU and electricity. This specialist-brain layer itself installs no model.

## Safety and privacy invariants

- Each specialist has its own prompt and memory namespace; private memory is not automatically shared across specialists.
- Tool permissions remain the same as Jarvis's. A specialist cannot bypass confirmations or safety checks.
- Draft external communications; never send without approval.
- Ask before deletion, publishing, purchases, account changes, merges or other consequential external actions.
- No silent downloads, installs, credential collection or background microphone/screen capture.
- Show which engine and tools are actually available; clearly report offline limitations.
