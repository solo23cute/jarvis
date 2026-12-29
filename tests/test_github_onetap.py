"""One-tap GitHub connect: bundled public client id, device flow only,
no token-paste boxes anywhere (PC gui, mobile app, web app)."""
import io
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import config
import github_connect as gh

ROOT = os.path.join(os.path.dirname(__file__), "..")


def _read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def opener_for(routes, seen):
    def opener(req, timeout=30):
        body = req.data.decode() if req.data else ""
        seen.append((req.get_method(), req.full_url, body))
        for key, payload in routes.items():
            if key in req.full_url:
                return FakeResp(json.dumps(payload).encode())
        raise AssertionError("unexpected " + req.full_url)
    return opener


class BundledClientIdTests(unittest.TestCase):
    def test_config_has_bundled_client_id_placeholder(self):
        # Public, not a secret; empty until the OAuth App is registered once.
        self.assertTrue(hasattr(config, "GITHUB_CLIENT_ID"))
        self.assertEqual(config.GITHUB_CLIENT_ID,
                         os.environ.get("JARVIS_GH_CLIENT_ID", ""))

    def test_not_set_up_message_is_friendly(self):
        self.assertIn("not set up yet", gh.NOT_SET_UP)
        self.assertIn("never paste", gh.NOT_SET_UP)

    def test_device_flow_start_needs_no_paste_when_unset(self):
        old = gh.bundled_client_id
        gh.bundled_client_id = lambda: ""
        try:
            self.assertFalse(gh.signin_ready())
            with self.assertRaises(gh.GitHubError) as ctx:
                gh.device_flow_start(opener=opener_for({}, []))
            self.assertEqual(str(ctx.exception), gh.NOT_SET_UP)
            with self.assertRaises(gh.GitHubError):
                gh.device_flow_poll("", "dc", opener=opener_for({}, []))
        finally:
            gh.bundled_client_id = old

    def test_device_flow_uses_bundled_id_by_default(self):
        seen = []
        routes = {"login/device/code": {"device_code": "dc",
                                         "user_code": "WXYZ-9876",
                                         "verification_uri":
                                             "https://github.com/login/device",
                                         "interval": 5, "expires_in": 900},
                  "login/oauth/access_token": {"error": "authorization_pending"}}
        old = gh.bundled_client_id
        gh.bundled_client_id = lambda: "bundled-id-123"
        try:
            self.assertTrue(gh.signin_ready())
            start = gh.device_flow_start(opener=opener_for(routes, seen))
            self.assertEqual(start["user_code"], "WXYZ-9876")
            self.assertIn("client_id=bundled-id-123", seen[0][2])
            self.assertEqual(gh.device_flow_poll("", "dc",
                                                 opener=opener_for(routes, seen)), "")
            self.assertIn("client_id=bundled-id-123", seen[-1][2])
        finally:
            gh.bundled_client_id = old

    def test_explicit_id_still_wins(self):
        seen = []
        routes = {"login/device/code": {"device_code": "dc", "user_code": "U",
                                         "interval": 5, "expires_in": 900}}
        gh.device_flow_start("explicit-9", opener=opener_for(routes, seen))
        self.assertIn("client_id=explicit-9", seen[0][2])


class NoPasteBoxTests(unittest.TestCase):
    def test_gui_has_no_token_box(self):
        gui = _read("gui.py")
        self.assertNotIn("TOKEN_PAGE", gui)
        self.assertNotIn("Get a token", gui)
        self.assertNotIn("token (masked)", gui)
        self.assertNotIn("Paste your GitHub token", gui)
        self.assertNotIn("Paste your GitHub OAuth App client id", gui)
        self.assertIn("gh.device_flow_start()", gui)
        self.assertIn("gh.signin_ready()", gui)

    def test_github_connect_has_no_paste_demand(self):
        src = _read("github_connect.py")
        self.assertNotIn("TOKEN_PAGE", src)
        self.assertNotIn("Paste your", src)
        self.assertIn("SETUP_STEPS", src)
        self.assertNotIn("Get a token", gh.SETUP_STEPS)

    def test_mobile_has_no_paste_boxes(self):
        page = _read(os.path.join("mobile", "app", "src", "main",
                                  "assets", "index.html"))
        self.assertNotIn('id="ghToken"', page)
        self.assertNotIn('id="ghClientId"', page)
        self.assertNotIn("ghConnect(", page)
        self.assertNotIn("settings/tokens", page)
        self.assertIn("const GH_CLIENT_ID='';", page)
        self.assertIn("GH_NOT_SET_UP", page)
        self.assertIn("ghDeviceStart()", page)

    def test_web_has_no_paste_boxes(self):
        page = _read(os.path.join("web", "index.html"))
        self.assertNotIn('id="sGhToken"', page)
        self.assertNotIn('id="sGhClientId"', page)
        self.assertNotIn("ghSaveClientId", page)
        js = _read(os.path.join("web", "github.js"))
        self.assertIn('var GH_CLIENT_ID = "";', js)
        self.assertNotIn("setClientId", js)
        self.assertNotIn("jarvisGhClientId", js)


if __name__ == "__main__":
    unittest.main()
