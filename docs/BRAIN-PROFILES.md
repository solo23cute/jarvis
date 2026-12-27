# Jarvis brain profiles

Jarvis now has three selectable brain profiles across its PC conversation router and mobile interface.

| Profile | Role | Distinct capability |
|---|---|---|
| Jarvis | Core assistant and coding partner | PC/phone commands, project work, coding, games, personal-assistant workflows |
| Lilbear | Friendly Studio brain | App/game take-apart blueprints, simple explanations, playful red-and-black bear personality |
| Ultron | Strategic systems brain | Repository portfolio audits, architecture, dependency mapping, risk analysis, test/release planning |

## Shared engines, separate roles

These are distinct system prompts and roles, not three separately trained models or three separately billed providers. On PC, all profiles use Jarvis's configured Ollama/local GGUF/free-online model transport and the existing Jarvis tool registry. Lilbear keeps her deterministic Re-engineer blueprint layer and offline fallback. Ultron uses the shared transport with a dedicated strategic prompt.

On mobile, the brain selector stores the selected profile locally. Built-in replies work offline for the functions implemented in the app. If the user configures a model in the Agent tab, the selected profile's own system prompt is sent to that model. A mobile offline profile must not claim it inspected GitHub or a project it cannot access; real repository work requires the connected Jarvis PC tools.

## How to use

- Say switch brain to cycle Jarvis → Lilbear → Ultron → Jarvis.
- Use switch_brain with jarvis, lilbear, or ultron when using the PC tool interface.
- Ask one profile directly with ask_lilbear or ask_ultron.
- Use ask_both_brains to request all three perspectives; the legacy tool name is retained for compatibility.
- Ask which brain to identify the active profile.

## Direct, candid responses

Jarvis should be direct and useful for lawful adult, fictional, creative, and technical subjects without needless lecturing. A selectable persona is not an unrestricted or safety-free execution mode. The profiles must not provide actionable help for real-world harm, unauthorized access, malware deployment, weapon construction, or abuse. They retain approval gates for destructive actions, publishing, purchases, account changes, and external sharing.

## Screen awareness and project repair

- PC: Jarvis's existing screenshot and local vision helper remain available. Wingman tasks must be proposed and approved before the desktop action loop starts; Escape/mouse takeover remains available.
- Phone: the current Live Wingman path shares accessibility text only after explicit consent, excludes password fields, and redacts common sensitive patterns. It does not stream continuous screenshots.
- Mobile pointing/highlighting and ordered UI-label tasks remain approval-gated. Do not claim that phone screenshot streaming or arbitrary coordinate tapping is implemented.
- Project repair should use the connected PC workspace/GitHub tools, inspect actual files and CI, create small reviewable PRs, and preserve user data. Never merge, delete, rotate signing keys, or publish a release without approval.

Additional specialist profiles can be added through this same role/router pattern without removing Jarvis or Lilbear.
