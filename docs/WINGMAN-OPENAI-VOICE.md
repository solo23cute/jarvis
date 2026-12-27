# Jarvis Wingman + optional OpenAI voice

## What Wingman means in Jarvis

Wingman is the voice-led desktop co-pilot mode. It uses Jarvis's existing screen-reading and desktop-action loop, with spoken narration, visible step-by-step guidance, mouse-takeover detection, Escape stop, and the existing one-action-at-a-time approval gate. Guide mode remains non-interactive; dry-run remains plan-only.

Set the action mode with the existing `agent_mode` tool or:
```powershell
$env:JARVIS_AGENT_MODE="wingman"
python desktop_agent.py "organize these project files"
``

Risky actions (such as sending, submitting, purchasing, deleting, or closing unsaved work) must receive a fresh, explicit approval for that exact action. Silence, ambiguity, or a refusal must fail closed. A voice conversation alone is not authorization to act.

## Optional OpenAI Realtime voice

Jarvis keeps its offline voice and local brain as the default. To opt into OpenAI speech-to-speech voice, configure `OPENAI_API_KEY` on the trusted Jarvis PC/server (never in the Android app, browser, repository, or client settings). Optional settings:

- `JARVIS_OPENAI_REALTIME_MODEL` (default: `gpt-realtime-2.1`)
- `JARVIS_OPENAI_VOICE` (default: `marin`)

The paired Jarvis server accepts the phone's WebRTC SDP offer at `POST /api/tablet/voice-session`, then creates the Realtime call directly with OpenAI using the server-side API key. The phone receives only the SDP answer and call ID; neither the permanent API key nor an ephemeral bearer token crosses the local Wi-Fi connection. The endpoint requires a currently valid tablet pairing session.

On Windows, set the key privately on the PC before starting Jarvis. For the current PowerShell window only:
```powershell
$env:OPENAI_API_KEY = Read-Host "OpenAI API key"
python launcher.py
```
For a persistent Windows user environment variable, use the Windows Environment Variables settings and restart Jarvis afterward. Never paste the key into a chat, GitHub issue, source file, APK, or log.

This branch adds the Android WebRTC microphone/player client and an approval-gated task handoff. The existing local/offline voice path remains available and unchanged.

## Safety and limitations

- OpenAI Realtime voice is an optional paid API feature; usage is billed by OpenAI under the configured account.
- The API key must be stored as an environment variable or protected server secret.
- Realtime voice does not grant desktop, phone, tablet, GitHub, or file permissions.
- Jarvis's existing action system remains responsible for actions and explicit approvals.
- Screen capture and device control remain platform/permission dependent. Phone control uses Android accessibility permissions; desktop control requires local OS permissions.
- This is an original Jarvis integration using OpenAI's documented API, not an OpenAI certification or endorsement.

Official implementation references:
- https://developers.openai.com/api/docs/guides/realtime
- https://developers.openai.com/api/docs/guides/voice-webrtc
- https://developers.openai.com/api/docs/guides/voice-server-controls


## OpenAI Live Wingman client (Android)
The mobile app now has an optional OpenAI Live voice path:
1. Pair the phone with the Jarvis PC using the existing same-WiFi pairing flow.
2. Set `OPENAI_API_KEY` only in the Jarvis PC/server environment.
3. Tap **OpenAI Live Wingman**. Android asks for microphone permission; the phone sends its WebRTC offer to the paired PC, which establishes the Realtime session server-side.
4. If the voice model proposes a computer task, Jarvis displays the exact task. The user must tap **Approve this task** before the desktop Wingman agent starts.
5. The desktop agent continues to request its own explicit approval for risky individual actions. Mouse takeover, Escape, and the desktop failsafe remain available.

The mobile client never receives the permanent API key or an ephemeral bearer token. The WebRTC negotiation endpoint is available only to a currently paired device on the private LAN. The Live Voice session is optional; local/offline Jarvis voice remains available.

OpenAI Realtime use may incur API charges. The mobile WebView's microphone permission is limited to audio capture from the bundled app asset origin. Camera access is not granted.

## Current limits
- Live speech-to-speech and approval-gated task handoff are implemented in this branch, but require Android WebView/device testing with a configured OpenAI API key.
- The desktop vision/action loop still uses Jarvis's configured local vision model. OpenAI Live is the conversational voice interface; it does not silently bypass desktop action approvals.
- This is an integration using OpenAI APIs, not OpenAI certification or endorsement.


## SkyDrive-style phone co-pilot
OpenAI Live Wingman can also use the existing Android accessibility agent:
- **Point at a phone control:** the model requests a one-time approval, then Jarvis draws the existing circle/arrow overlay around the named control without tapping it.
- **Read phone screen:** the model must request a one-time screen-read approval. Only after the user taps Allow does Jarvis send the current screen text to the live session. Password accessibility nodes are excluded and common email, national-ID-like number, OTP/passcode, and bearer-token patterns are redacted. Banking/payment screens remain blocked by the Android accessibility service.
- **Operate phone:** the model proposes a goal and a short ordered list of visible button labels. Jarvis shows the exact list and waits for the user to approve it. The Android agent taps only those labels, in order, with a step limit. Login, payment, purchase, send, delete, and transfer actions are rejected or stopped; the agent is called with risky approval disabled.
- **Stop:** the Live Wingman Stop control signals both the phone accessibility agent and the paired desktop agent.

This is intentionally a constrained UI-label workflow, not unrestricted remote control. It depends on the user enabling Jarvis Accessibility on Android and on the active app exposing readable labels. OpenAI Live receives accessibility text only after the one-time approval; it does not receive a live phone screenshot stream. Desktop screen interpretation remains in Jarvis's local vision/action loop.
