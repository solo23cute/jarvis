# Google Calendar + Gmail Read-Aloud

Jarvis reads Solo's calendar and email aloud — "what's on my calendar
today", "read my latest emails" — through his own voice. **Read-only,
always**: the only access Jarvis ever requests is Google's
`calendar.readonly` and `gmail.readonly` scopes. There is no code path
that can send, delete, create or change anything.

Free: a personal Google Cloud project plus these two read-only APIs
cost nothing at this scale. No third-party Python packages either —
`google_read.py` uses only the standard library.

## One-time setup (Solo does this once, with lilbear)

1. Go to <https://console.cloud.google.com/> and sign in with Solo's
   Google account.
2. Create a **new project** (any name, e.g. "Jarvis Read"). Creating a
   project is free.
3. In that project, open **APIs & Services → Library** and enable both:
   - **Google Calendar API**
   - **Gmail API**
4. Open **APIs & Services → OAuth consent screen**, choose
   **External**, and fill in the app's name (e.g. "Jarvis"). Add Solo's
   own email as a **test user**. (While the app is in "Testing" mode
   this is all that is needed — only listed test users can connect,
   which is exactly right for a personal Jarvis.)
5. Open **APIs & Services → Credentials → Create Credentials → OAuth
   client ID**, choose application type **Desktop app**, and create it.
6. Download the client's JSON file.
7. Save that file as:

   ```
   ~/.jarvis/google_client_secret.json
   ```

   (On Windows: `C:\Users\<you>\.jarvis\google_client_secret.json`.)
   **Never put this file in the Jarvis code folder or on GitHub** —
   the repo's `.gitignore` blocks it as a backstop.
8. Tell Jarvis to connect (the `google_read_connect` tool). A browser
   opens Google's consent page; approve it once. Jarvis saves the
   token next to the client file (`~/.jarvis/google_token.json`) and
   refreshes it silently from then on.

Then just ask: "Jarvis, what's on my calendar today?" or "read my
latest emails."

## Tools

- `google_read_status` — set up? connected? What's the next step?
- `google_read_connect` — the one-time consent (step 8 above).
- `google_calendar_read` — today / tomorrow / the next 7 days, spoken.
- `google_gmail_read` — newest emails: sender, subject, short preview;
  optional search word. Spoken.

## Honest limits

- **Not yet connected**: until the setup above is done, the tools
  answer with these steps instead of calendar or email content. No
  fake data is ever read aloud.
- **Consent expires in Testing mode**: Google expires refresh tokens
  for "Testing" consent screens after about 7 days. If Jarvis says the
  connection lapsed, just run `google_read_connect` again and approve
  — nothing else needs redoing. (Publishing the consent screen to
  "Production" removes the expiry; for a personal app that step is
  optional and entirely Solo's choice.)
- Reading is capped (25 events, up to 20 emails) so answers stay
  listenable. Email bodies are not read in full — sender, subject and
  Google's short preview only.
- Times are spoken in each event's own timezone as Google reports it.
- Everything runs on Solo's PC: the token never leaves the computer,
  and the client file and token live in `~/.jarvis`, outside the code.
