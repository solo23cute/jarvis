# GitHub Connect — one tap, no token box

Jarvis connects to GitHub with **one tap**. Solo never pastes a token and
never pastes a client id, anywhere — not on the PC, not on the phone.

## How Solo connects

1. Tap **Connect GitHub** (PC window, phone app, or web app).
2. GitHub opens its device page and Jarvis shows a short code.
3. Type the code at github.com/login/device and approve.
4. Done. Jarvis remembers the sign-in on that device (Windows DPAPI on the
   PC, an encrypted store on the phone). Solo only does this once per device.

Jarvis asks first before anything risky — merge and delete always need
Solo's yes.

## The client id is public — and it ships inside Jarvis

Device flow needs a GitHub **OAuth App client id**. A client id is *public*
(it is not the client secret), so it is bundled in the app:

- PC: `GITHUB_CLIENT_ID` in `config.py` (override with the
  `JARVIS_GH_CLIENT_ID` environment variable).
- Phone/web: `GH_CLIENT_ID` in `web/github.js` and in the mobile app's
  `index.html`.

## One-time setup (done once, by whoever ships the build)

Until an OAuth App is registered, the bundled id is **empty** and Connect
GitHub shows a friendly "not set up yet" message. No error, no paste box.

To set it up (one time only):

1. Go to github.com/settings/applications/new and sign in.
2. Name: anything, e.g. "Jarvis by thatladybears".
3. Homepage URL and Authorization callback URL:
   `https://github.com/solo23cute/jarvis`
4. Tick **Enable Device Flow**, then **Register application**.
5. Copy the **Client ID** (never the client secret) into the three bundled
   spots above and rebuild. From then on, Connect GitHub just works.

## What changed

- Removed: the token paste box and "Get a token" button from the PC window,
  the token and client-id paste boxes from the phone app, and the client-id
  and token fields from the web app's Settings.
- The device flow is now the only way in, on every surface, and it uses the
  bundled public client id by default (`github_connect.device_flow_start()`
  with no arguments).
- Token storage is unchanged: DPAPI on Windows, otherwise a 0600 file in
  `~/.jarvis/`; on the phone it stays in the app's own encrypted store. The
  token is never shown or logged; status only reports the GitHub login name.
