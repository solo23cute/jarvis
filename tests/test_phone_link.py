import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import phone_link
import tablet_link

PHONE_IP = "192.168.1.20"


class PhoneLinkTests(unittest.TestCase):
    def setUp(self):
        fd, self.store = tempfile.mkstemp(suffix=".json")
        os.close(fd); os.unlink(self.store)
        tablet_link.reset_for_tests(self.store)
        phone_link.reset_for_tests()

    # ---- discovery ----
    def test_discovery_payload_has_no_code_or_token(self):
        payload = phone_link.discovery_payload("Solo PC", 8765)
        self.assertEqual(payload["app"], "jarvis")
        self.assertTrue(payload["phoneLink"])
        self.assertEqual(payload["pairing"], "allow")
        blob = json.dumps(payload).lower()
        self.assertNotIn("code", blob)
        self.assertNotIn("token", blob)
        parsed = phone_link.parse_discovery(json.dumps(payload).encode())
        self.assertEqual(parsed["name"], "Solo PC")
        self.assertEqual(parsed["port"], 8765)

    def test_parse_discovery_rejects_probes_and_strangers(self):
        self.assertIsNone(phone_link.parse_discovery(phone_link.DISCOVERY_MAGIC))
        self.assertIsNone(phone_link.parse_discovery(b"not json"))
        self.assertIsNone(phone_link.parse_discovery(
            json.dumps({"app": "other", "phoneLink": True, "port": 8765})))
        self.assertIsNone(phone_link.parse_discovery(
            json.dumps({"app": "jarvis", "port": 8765})))  # no phoneLink flag

    def test_server_discovery_reply_is_phone_discoverable(self):
        import server
        reply = server.discovery_reply()
        parsed = phone_link.parse_discovery(json.dumps(reply).encode())
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["device"], "pc")

    # ---- one-tap Connect + PC Allow ----
    def connect(self, device="Solo's phone"):
        result = phone_link.request_pair(PHONE_IP, device)
        self.assertTrue(result["ok"])
        return result["requestId"]

    def test_request_then_allow_gives_remembered_session_no_code(self):
        rid = self.connect()
        pending = phone_link.pending_requests()
        self.assertEqual([p["requestId"] for p in pending], [rid])
        self.assertEqual(pending[0]["device"], "Solo's phone")
        # Still only pending before Allow: no session yet.
        self.assertEqual(phone_link.request_status(PHONE_IP, rid)["status"], "pending")
        approved = phone_link.approve(rid)
        self.assertTrue(approved["ok"])
        got = phone_link.request_status(PHONE_IP, rid)
        self.assertTrue(got["ok"]); self.assertTrue(got["remembered"])
        token = got["session"]
        # Token handed over exactly once.
        self.assertEqual(phone_link.request_status(PHONE_IP, rid)["status"], "expired")
        # The session really works for commands, and survives a restart.
        self.assertTrue(tablet_link.status(PHONE_IP, token)["connected"])
        tablet_link.reset_for_tests(self.store)
        phone_link.reset_for_tests()
        self.assertTrue(tablet_link.status("192.168.1.99", token)["connected"])
        self.assertEqual(tablet_link.remembered_devices(), ["Solo's phone"])
        # Raw token never stored on disk.
        with open(self.store, encoding="utf-8") as fh:
            self.assertNotIn(token, fh.read())

    def test_deny_issues_no_session(self):
        rid = self.connect()
        self.assertTrue(phone_link.deny(rid)["ok"])
        got = phone_link.request_status(PHONE_IP, rid)
        self.assertFalse(got["ok"]); self.assertEqual(got["status"], "denied")
        self.assertEqual(tablet_link.remembered_devices(), [])

    def test_token_only_goes_to_the_requesting_ip(self):
        rid = self.connect()
        phone_link.approve(rid)
        other = phone_link.request_status("192.168.1.77", rid)
        self.assertNotIn("session", other)
        mine = phone_link.request_status(PHONE_IP, rid)
        self.assertIn("session", mine)

    def test_local_network_only_and_phone_never_tablet(self):
        self.assertFalse(phone_link.request_pair("8.8.8.8", "Solo's phone")["ok"])
        rid = self.connect(device="Solo tablet")  # mislabelled by caller
        pending = phone_link.pending_requests()
        self.assertEqual(pending[0]["device"], "Solo's phone")

    def test_link_status_text_is_truthful(self):
        status = phone_link.link_status(PHONE_IP, "")
        self.assertFalse(status["connected"])
        self.assertIn("not found", status["text"])
        rid = self.connect()
        phone_link.approve(rid)
        token = phone_link.request_status(PHONE_IP, rid)["session"]
        tablet_link.status(PHONE_IP, token)  # marks the phone as seen
        status = phone_link.link_status(PHONE_IP, token)
        self.assertTrue(status["connected"])
        self.assertIn("Phone connected", status["text"])

    def test_fallback_code_pairing_still_works_but_is_not_required(self):
        # Buried fallback: the old code flow in tablet_link still functions.
        code = tablet_link.pairing_code()
        result = tablet_link.pair(PHONE_IP, code, "Solo's phone")
        self.assertTrue(result["ok"])


if __name__ == "__main__":
    unittest.main()
