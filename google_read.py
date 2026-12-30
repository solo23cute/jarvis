"""Google read-aloud: Jarvis reads Solo's calendar and email out loud.

READ-ONLY, by construction. The only Google scopes this module will
ever request are calendar.readonly and gmail.readonly, and it exposes
no send, delete, create or modify function of any kind. Jarvis can
answer "what's on my calendar today" and "read my latest emails" —
he cannot change anything in the account.

How it works, with no third-party packages (standard library only):

  * Solo's OAuth Desktop client file lives OUTSIDE this repo at
    ~/.jarvis/google_client_secret.json (env override
    JARVIS_GOOGLE_CLIENT_SECRET). It is never committed — see
    .gitignore — and neither is the token it produces.
  * The first connect (google_read_connect, run once with Solo present)
    opens Google's consent page in the browser, catches the reply on a
    tiny localhost listener, and saves the resulting token to
    ~/.jarvis/google_token.json (env override JARVIS_GOOGLE_TOKEN).
    Later runs refresh that token silently; Google only ever sees the
    two read-only scopes.
  * Calendar and Gmail are then plain HTTPS GETs (urllib) whose JSON
    is turned into words and spoken through Jarvis's existing free
    local voice (voice.speak).

If the client-secret file is missing — the normal state until Solo does
the free setup in docs/GOOGLE-READ.md — every tool answers with those
setup steps in plain words instead of an error. Tests use a fake HTTP
transport: no network, no real account, no credentials anywhere near
this repo.

Free: a personal Google Cloud project and these two read-only APIs
cost nothing at this scale. Original implementation.
"""
import json
import os
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

_LOCK = threading.RLock()

SCOPES = (
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/gmail.readonly",
)

CALENDAR_API = "https://www.googleapis.com/calendar/v3"
GMAIL_API = "https://gmail.googleapis.com/gmail/v1"

SETUP_STEPS = (
    "Google read-aloud is not set up yet. It is free and takes a few "
    "minutes, done once, with lilbear: "
    "1) In a free Google Cloud project, enable the Google Calendar API "
    "and the Gmail API. "
    "2) Create an OAuth client of type 'Desktop app' and download its JSON. "
    "3) Save that file as ~/.jarvis/google_client_secret.json. "
    "4) Ask Jarvis to connect (the google_read_connect tool) and approve "
    "the consent page once — Jarvis only ever asks for read-only access: "
    "he can read your calendar and email aloud, never send, delete or "
    "change anything. The full steps live in docs/GOOGLE-READ.md."
)


# --------------------------------------------------------------------- paths

def secret_path():
    override = (os.environ.get("JARVIS_GOOGLE_CLIENT_SECRET") or "").strip()
    if override:
        return override
    return str(Path.home() / ".jarvis" / "google_client_secret.json")


def token_path():
    override = (os.environ.get("JARVIS_GOOGLE_TOKEN") or "").strip()
    if override:
        return override
    return str(Path.home() / ".jarvis" / "google_token.json")


# ---------------------------------------------------------------- transport

def _urllib_http(method, url, headers=None, body=None):
    """Default transport: one HTTPS request, returns (status, json|text)."""
    data = None
    hdrs = dict(headers or {})
    if body is not None:
        data = urllib.parse.urlencode(body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/x-www-form-urlencoded")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8", "replace")
            try:
                return resp.status, json.loads(raw)
            except ValueError:
                return resp.status, raw
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            return exc.code, json.loads(raw)
        except ValueError:
            return exc.code, raw


# -------------------------------------------------------------------- reader

class GoogleReader:
    """Calendar + Gmail reading over an injectable transport.

    http is a callable (method, url, headers, body) -> (status, parsed).
    Tests pass a fake; production uses urllib. speak is injectable too.
    """

    def __init__(self, http=None, speak=None, secret_file=None,
                 token_file=None, now_fn=None):
        self._http = http or _urllib_http
        self._speak = speak or self._default_speak
        self._secret_file = secret_file or secret_path()
        self._token_file = token_file or token_path()
        self._now = now_fn or time.time

    @staticmethod
    def _default_speak(text):
        import voice
        voice.speak(text)

    # -- setup state

    def _load_secret(self):
        try:
            with open(self._secret_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            client = data.get("installed") or data.get("web") or {}
            if client.get("client_id") and client.get("client_secret"):
                return client
        except (OSError, ValueError):
            pass
        return None

    def _load_token(self):
        try:
            with open(self._token_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and data.get("access_token"):
                return data
        except (OSError, ValueError):
            pass
        return None

    def _save_token(self, token):
        with _LOCK:
            folder = os.path.dirname(self._token_file)
            if folder:
                os.makedirs(folder, exist_ok=True)
            tmp = self._token_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(token, f, indent=2)
            os.replace(tmp, self._token_file)

    def status(self):
        """'ready', 'needs_setup' (no client file) or 'needs_connect'."""
        if self._load_secret() is None:
            return "needs_setup"
        if self._load_token() is None:
            return "needs_connect"
        return "ready"

    # -- OAuth (desktop loopback flow)

    def connect(self, open_browser=None, wait_seconds=180):
        """Run the one-time consent flow. Returns plain words.

        Opens Google's consent page (read-only scopes only), listens on
        127.0.0.1 for the redirect, exchanges the code, saves the token.
        Only call this with Solo present — she approves the consent.
        """
        client = self._load_secret()
        if client is None:
            return SETUP_STEPS
        import http.server
        import webbrowser

        captured = {}

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802 - stdlib handler name
                query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                if query.get("code"):
                    captured["code"] = query["code"][0]
                    note = "Connected. You can close this tab and go back to Jarvis."
                else:
                    captured["error"] = (query.get("error") or ["unknown"])[0]
                    note = "Google did not approve the connection. You can close this tab."
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.end_headers()
                self.wfile.write(note.encode("utf-8"))

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        redirect_uri = f"http://127.0.0.1:{port}/"
        auth_url = (client.get("auth_uri", "https://accounts.google.com/o/oauth2/auth")
                    + "?" + urllib.parse.urlencode({
                        "client_id": client["client_id"],
                        "redirect_uri": redirect_uri,
                        "response_type": "code",
                        "scope": " ".join(SCOPES),
                        "access_type": "offline",
                        "prompt": "consent",
                    }))
        opener = open_browser or webbrowser.open
        opener(auth_url)
        server.timeout = 5
        deadline = time.time() + wait_seconds  # wall clock: a real wait
        try:
            while "code" not in captured and "error" not in captured and time.time() < deadline:
                server.handle_request()
        finally:
            server.server_close()
        if "code" not in captured:
            return ("The consent page did not come back in time, so nothing "
                    "was connected. Run google_read_connect again when you "
                    "are ready to approve it.")
        status, payload = self._http("POST", client.get(
            "token_uri", "https://oauth2.googleapis.com/token"), {}, {
                "code": captured["code"],
                "client_id": client["client_id"],
                "client_secret": client["client_secret"],
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            })
        if status != 200 or not isinstance(payload, dict) or not payload.get("access_token"):
            return ("Google answered the sign-in but did not hand over a "
                    f"token (status {status}). Nothing was saved; the setup "
                    "file may need re-downloading from the Cloud console.")
        token = {
            "access_token": payload["access_token"],
            "refresh_token": payload.get("refresh_token", ""),
            "expires_at": self._now() + float(payload.get("expires_in", 3600)),
            "scope": payload.get("scope", " ".join(SCOPES)),
        }
        self._save_token(token)
        return ("Connected. Jarvis can now read your calendar and email "
                "aloud — read-only, always. The token is saved on this "
                "computer only, never in the Jarvis code folder.")

    def _access_token(self):
        """A live access token, refreshing when needed. None if unusable."""
        client = self._load_secret()
        token = self._load_token()
        if client is None or token is None:
            return None
        if float(token.get("expires_at") or 0) > self._now() + 60:
            return token["access_token"]
        if not token.get("refresh_token"):
            return None
        status, payload = self._http("POST", client.get(
            "token_uri", "https://oauth2.googleapis.com/token"), {}, {
                "client_id": client["client_id"],
                "client_secret": client["client_secret"],
                "refresh_token": token["refresh_token"],
                "grant_type": "refresh_token",
            })
        if status != 200 or not isinstance(payload, dict) or not payload.get("access_token"):
            return None
        token["access_token"] = payload["access_token"]
        token["expires_at"] = self._now() + float(payload.get("expires_in", 3600))
        self._save_token(token)
        return token["access_token"]

    def _get(self, url):
        token = self._access_token()
        if token is None:
            return None, "not_connected"
        status, payload = self._http("GET", url,
                                     {"Authorization": f"Bearer {token}"}, None)
        if status == 401:
            return None, "auth_expired"
        if status != 200 or not isinstance(payload, dict):
            return None, f"http_{status}"
        return payload, ""

    # -- calendar

    def calendar_events(self, when="today"):
        """Events for today / tomorrow / the next 7 days ('week').

        Returns (events, problem): events are plain dicts with summary,
        start text and location; problem is '' or a friendly reason key.
        """
        import datetime
        state = self.status()
        if state != "ready":
            return [], state
        now = datetime.datetime.now().astimezone()
        day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        label = str(when or "today").strip().lower()
        if label == "tomorrow":
            start = day + datetime.timedelta(days=1)
            end = start + datetime.timedelta(days=1)
        elif label in ("week", "this week", "next 7 days", "7 days"):
            start = day
            end = day + datetime.timedelta(days=7)
        else:
            label = "today"
            start = day
            end = day + datetime.timedelta(days=1)
        query = urllib.parse.urlencode({
            "timeMin": start.isoformat(),
            "timeMax": end.isoformat(),
            "singleEvents": "true",
            "orderBy": "startTime",
            "maxResults": "25",
        })
        payload, problem = self._get(f"{CALENDAR_API}/calendars/primary/events?{query}")
        if payload is None:
            return [], problem
        events = []
        for raw in payload.get("items", []):
            start_raw = raw.get("start", {})
            when_text = _friendly_event_time(start_raw.get("dateTime") or start_raw.get("date") or "")
            events.append({
                "summary": str(raw.get("summary") or "(no title)"),
                "when": when_text,
                "location": str(raw.get("location") or ""),
            })
        return events, ""

    def read_calendar(self, when="today"):
        events, problem = self.calendar_events(when)
        text = _calendar_words(events, when, problem, self.status())
        self._speak(text)
        return text

    # -- gmail

    def latest_emails(self, count=5, query=""):
        """The newest emails: sender, subject, snippet. Read-only."""
        state = self.status()
        if state != "ready":
            return [], state
        count = max(1, min(int(count or 5), 20))
        params = {"maxResults": str(count)}
        if query:
            params["q"] = str(query)
        payload, problem = self._get(
            f"{GMAIL_API}/users/me/messages?" + urllib.parse.urlencode(params))
        if payload is None:
            return [], problem
        emails = []
        for stub in payload.get("messages", [])[:count]:
            detail, prob = self._get(
                f"{GMAIL_API}/users/me/messages/{stub.get('id')}?format=metadata"
                "&metadataHeaders=From&metadataHeaders=Subject&metadataHeaders=Date")
            if detail is None:
                continue
            headers = {}
            for h in (detail.get("payload", {}) or {}).get("headers", []) or []:
                headers[str(h.get("name", "")).lower()] = str(h.get("value", ""))
            emails.append({
                "from": _sender_name(headers.get("from", "")),
                "subject": headers.get("subject", "") or "(no subject)",
                "snippet": str(detail.get("snippet", "")).strip(),
                "unread": "UNREAD" in (detail.get("labelIds") or []),
            })
        return emails, ""

    def read_emails(self, count=5, query=""):
        emails, problem = self.latest_emails(count, query)
        text = _email_words(emails, problem, self.status())
        self._speak(text)
        return text


# ------------------------------------------------------------------ wording

def _friendly_event_time(raw):
    import datetime
    text = str(raw or "")
    if not text:
        return "time not given"
    try:
        if "T" in text:
            moment = datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
            return moment.strftime("%A %I:%M %p").lstrip("0")
        day = datetime.date.fromisoformat(text)
        return day.strftime("%A (all day)")
    except ValueError:
        return text


def _sender_name(from_header):
    text = str(from_header or "").strip()
    if "<" in text:
        name = text.split("<", 1)[0].strip().strip('"')
        return name or text.split("<", 1)[1].rstrip(">").strip()
    return text or "unknown sender"


def _problem_words(problem, state):
    if problem == "needs_setup" or state == "needs_setup":
        return SETUP_STEPS
    if problem in ("needs_connect", "not_connected", "auth_expired") or state == "needs_connect":
        return ("Google read-aloud is nearly set up: the client file is in "
                "place, but Jarvis has not been connected yet. Run the "
                "google_read_connect tool once and approve the consent page; "
                "after that, calendar and email reading just works.")
    if problem:
        return (f"Google did not answer just now ({problem}). Nothing was "
                "changed — reading is all this can do — so try again in a "
                "little while.")
    return ""


def _calendar_words(events, when, problem, state):
    blocked = _problem_words(problem, state)
    if blocked:
        return blocked
    label = {"today": "today", "tomorrow": "tomorrow"}.get(
        str(when or "today").strip().lower(), "over the next 7 days")
    if not events:
        return f"Your calendar is clear {label}. Nothing scheduled."
    lines = [f"You have {len(events)} event(s) {label}."]
    for ev in events:
        line = f"{ev['when']}: {ev['summary']}"
        if ev["location"]:
            line += f" at {ev['location']}"
        lines.append(line + ".")
    return " ".join(lines)


def _email_words(emails, problem, state):
    blocked = _problem_words(problem, state)
    if blocked:
        return blocked
    if not emails:
        return "No emails came back. Your inbox may be empty, or the search found nothing."
    lines = [f"Here are your {len(emails)} latest email(s)."]
    for em in emails:
        line = f"From {em['from']}: {em['subject']}"
        if em["unread"]:
            line += " (unread)"
        if em["snippet"]:
            line += f". {em['snippet']}"
        lines.append(line.rstrip(".") + ".")
    return " ".join(lines)


# --------------------------------------------------------------------- tools

_READER = None


def get_reader():
    global _READER
    if _READER is None:
        _READER = GoogleReader()
    return _READER


def google_read_status():
    """Hear whether Google calendar/email read-aloud is set up and connected, and what the next step is if it is not. Jarvis's access is read-only: he can never send, delete or change anything."""
    state = get_reader().status()
    if state == "ready":
        return ("Google read-aloud is connected and ready. Ask me 'what's "
                "on my calendar today' or 'read my latest emails'. My "
                "access is read-only — I cannot send, delete or change "
                "anything in the account.")
    if state == "needs_connect":
        return ("Nearly there: the Google client file is in place, but the "
                "one-time consent has not been approved yet. Run "
                "google_read_connect with Solo present; she approves once "
                "and it stays connected.")
    return SETUP_STEPS


def google_read_connect():
    """Connect Jarvis to Google for read-only calendar and email reading. Run once, with Solo present: it opens Google's consent page in the browser for her to approve. Jarvis asks only for read-only access and can never send, delete or change anything."""
    return get_reader().connect()


def google_calendar_read(when="today"):
    """Read the calendar aloud: 'today', 'tomorrow', or 'week' for the next 7 days. Read-only — nothing is added, moved or deleted."""
    return get_reader().read_calendar(when)


def google_gmail_read(count=5, query=""):
    """Read the latest emails aloud: who they are from, the subject, and a short preview. Optionally a Gmail search word (like a sender name). Read-only — nothing is sent, deleted or changed."""
    return get_reader().read_emails(count, query)


TOOLS = {
    "google_read_status": google_read_status,
    "google_read_connect": google_read_connect,
    "google_calendar_read": google_calendar_read,
    "google_gmail_read": google_gmail_read,
}
