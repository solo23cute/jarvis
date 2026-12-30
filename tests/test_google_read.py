"""Google read-aloud: friendly setup states, read-only API use, wording.

A FakeHttp stands in for Google: it serves canned Calendar/Gmail/token
responses, records every request, and the tests assert Jarvis only ever
GETs the two APIs and only ever asks for the two read-only scopes.
No network, no real account, no credentials.
"""
import json
import os
import tempfile
import time
import unittest
import urllib.parse

import google_read as gr


SECRET = {"installed": {
    "client_id": "fake-client-id",
    "client_secret": "fake-client-secret",
    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
    "token_uri": "https://oauth2.googleapis.com/token",
    "redirect_uris": ["http://localhost"],
}}

EVENTS = {"items": [
    {"summary": "Dr. Lewis appointment",
     "start": {"dateTime": "2026-12-29T11:00:00-06:00"},
     "location": "Google Meet"},
    {"summary": "Stream night", "start": {"date": "2026-12-29"}},
]}

MESSAGES = {"messages": [{"id": "m1"}, {"id": "m2"}]}
MESSAGE_1 = {"labelIds": ["INBOX", "UNREAD"],
             "snippet": "Your appointment is confirmed for Tuesday",
             "payload": {"headers": [
                 {"name": "From", "value": "Texas Children's <noreply@example.org>"},
                 {"name": "Subject", "value": "Appointment confirmed"}]}}
MESSAGE_2 = {"labelIds": ["INBOX"],
             "snippet": "Your stream summary is ready",
             "payload": {"headers": [
                 {"name": "From", "value": "twitch@example.org"},
                 {"name": "Subject", "value": "Stream summary"}]}}


class FakeHttp:
    """Records requests; serves canned Google responses. No network."""

    def __init__(self):
        self.calls = []  # (method, url, body)
        self.events_payload = EVENTS

    def __call__(self, method, url, headers=None, body=None):
        self.calls.append((method, url, body))
        if url.startswith("https://oauth2.googleapis.com/token"):
            return 200, {"access_token": "fresh-token", "expires_in": 3600,
                         "refresh_token": "refresh-1"}
        if "/calendars/primary/events" in url:
            return 200, self.events_payload
        if url.endswith("/messages?maxResults=5") or "/messages?" in url and "format=" not in url:
            return 200, MESSAGES
        if "/messages/m1" in url:
            return 200, MESSAGE_1
        if "/messages/m2" in url:
            return 200, MESSAGE_2
        return 404, {"error": "not found"}


def write_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)


class ReaderCase(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.secret_file = os.path.join(self.folder.name, "secret.json")
        self.token_file = os.path.join(self.folder.name, "token.json")
        self.spoken = []
        self.http = FakeHttp()

    def reader(self, with_secret=True, with_token=True, now=2_000_000_000.0):
        if with_secret:
            write_json(self.secret_file, SECRET)
        if with_token:
            write_json(self.token_file, {
                "access_token": "saved-token", "refresh_token": "refresh-1",
                "expires_at": now + 3600})
        return gr.GoogleReader(http=self.http, speak=self.spoken.append,
                               secret_file=self.secret_file,
                               token_file=self.token_file,
                               now_fn=lambda: now)


class SetupStateTests(ReaderCase):
    def test_no_secret_file_means_setup_steps_not_an_error(self):
        reader = self.reader(with_secret=False, with_token=False)
        self.assertEqual(reader.status(), "needs_setup")
        out = reader.read_calendar()
        self.assertIn("google_client_secret.json", out)
        self.assertIn("read-only", out)
        self.assertEqual(self.http.calls, [])  # nothing was even attempted

    def test_secret_without_token_means_needs_connect(self):
        reader = self.reader(with_token=False)
        self.assertEqual(reader.status(), "needs_connect")
        out = reader.read_emails()
        self.assertIn("google_read_connect", out)
        self.assertEqual(self.http.calls, [])

    def test_ready_when_secret_and_token_exist(self):
        self.assertEqual(self.reader().status(), "ready")


class CalendarTests(ReaderCase):
    def test_events_are_read_aloud_in_words(self):
        out = self.reader().read_calendar("today")
        self.assertIn("Dr. Lewis appointment", out)
        self.assertIn("11:00 AM", out)
        self.assertIn("Google Meet", out)
        self.assertIn("Stream night", out)
        self.assertEqual(self.spoken[-1], out)

    def test_calendar_request_is_a_scoped_get(self):
        self.reader().calendar_events("week")
        gets = [c for c in self.http.calls if c[0] == "GET"]
        self.assertEqual(len(gets), 1)
        query = urllib.parse.parse_qs(urllib.parse.urlparse(gets[0][1]).query)
        self.assertEqual(query["singleEvents"], ["true"])

    def test_empty_calendar_says_so(self):
        self.http.events_payload = {"items": []}
        out = self.reader().read_calendar()
        self.assertIn("clear", out)


class GmailTests(ReaderCase):
    def test_latest_emails_are_read_aloud_in_words(self):
        out = self.reader().read_emails(2)
        self.assertIn("Texas Children's", out)
        self.assertIn("Appointment confirmed", out)
        self.assertIn("(unread)", out)
        self.assertIn("Stream summary", out)
        self.assertEqual(self.spoken[-1], out)

    def test_only_gets_ever_leave_the_reader(self):
        reader = self.reader()
        reader.read_calendar()
        reader.read_emails(2)
        methods = {c[0] for c in self.http.calls}
        self.assertEqual(methods, {"GET"})  # token still fresh: no POSTs at all


class TokenTests(ReaderCase):
    def test_expired_token_is_refreshed_via_post(self):
        now = 2_000_000_000.0
        write_json(self.secret_file, SECRET)
        write_json(self.token_file, {"access_token": "stale",
                                     "refresh_token": "refresh-1",
                                     "expires_at": now - 10})
        reader = gr.GoogleReader(http=self.http, speak=self.spoken.append,
                                 secret_file=self.secret_file,
                                 token_file=self.token_file, now_fn=lambda: now)
        events, problem = reader.calendar_events()
        self.assertEqual(problem, "")
        self.assertEqual(len(events), 2)
        posts = [c for c in self.http.calls if c[0] == "POST"]
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0][2]["grant_type"], "refresh_token")
        with open(self.token_file, encoding="utf-8") as f:
            saved = json.load(f)
        self.assertEqual(saved["access_token"], "fresh-token")

    def test_scopes_are_read_only(self):
        self.assertTrue(all(s.endswith(".readonly") for s in gr.SCOPES))
        self.assertEqual(len(gr.SCOPES), 2)


class ConnectTests(ReaderCase):
    def test_connect_without_secret_gives_setup_steps(self):
        reader = self.reader(with_secret=False, with_token=False)
        out = reader.connect(open_browser=lambda url: None)
        self.assertIn("google_client_secret.json", out)

    def test_connect_runs_loopback_consent_and_saves_token(self):
        import threading
        import urllib.request

        reader = self.reader(with_token=False)
        opened = []

        def fake_browser(url):
            opened.append(url)
            # Act as Google redirecting back to the loopback listener.
            query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            redirect = query["redirect_uri"][0]

            def hit():
                time.sleep(0.3)
                with urllib.request.urlopen(redirect + "?code=test-code") as resp:
                    resp.read()
            threading.Thread(target=hit, daemon=True).start()

        out = reader.connect(open_browser=fake_browser, wait_seconds=30)
        self.assertIn("Connected", out)
        # The consent URL asked only for the two read-only scopes.
        scope = urllib.parse.parse_qs(
            urllib.parse.urlparse(opened[0]).query)["scope"][0]
        self.assertEqual(scope, " ".join(gr.SCOPES))
        # The code was exchanged and the token saved outside any repo path.
        with open(self.token_file, encoding="utf-8") as f:
            saved = json.load(f)
        self.assertEqual(saved["access_token"], "fresh-token")
        self.assertEqual(reader.status(), "ready")


class ToolsTests(ReaderCase):
    def test_tools_exposed(self):
        self.assertEqual(set(gr.TOOLS), {"google_read_status", "google_read_connect",
                                         "google_calendar_read", "google_gmail_read"})

    def test_sender_name_parsing(self):
        self.assertEqual(gr._sender_name("Texas Children's <noreply@example.org>"),
                         "Texas Children's")
        self.assertEqual(gr._sender_name("twitch@example.org"), "twitch@example.org")


if __name__ == "__main__":
    unittest.main()
