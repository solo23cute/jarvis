import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tablet_link


class TabletLinkTests(unittest.TestCase):
    def setUp(self):
        tablet_link.reset_for_tests()

    def pair(self):
        code = tablet_link.pairing_code()
        self.assertEqual(len(code), 6)
        self.assertTrue(code.isdigit())
        result = tablet_link.pair("192.168.1.20", code, "Solo tablet")
        self.assertTrue(result["ok"])
        return result["session"]

    def test_pairing_code_required(self):
        tablet_link.pairing_code()
        bad = tablet_link.pair("192.168.1.20", "000000-wrong", "Tablet")
        # 000000 could theoretically be the code; use a definitely-wrong one too
        if bad["ok"]:
            tablet_link.reset_for_tests()
            code = tablet_link.pairing_code()
            wrong = "111111" if code != "111111" else "222222"
            bad = tablet_link.pair("192.168.1.20", wrong, "Tablet")
        self.assertFalse(bad["ok"])

    def test_local_network_only(self):
        code = tablet_link.pairing_code()
        self.assertFalse(tablet_link.pair("8.8.8.8", code)["ok"])
        self.assertTrue(tablet_link.is_local_address("192.168.1.5"))
        self.assertTrue(tablet_link.is_local_address("10.0.0.5"))
        self.assertTrue(tablet_link.is_local_address("172.16.0.5"))
        self.assertFalse(tablet_link.is_local_address("8.8.8.8"))
        self.assertFalse(tablet_link.is_local_address("example.com"))

    def test_status_command_disconnect(self):
        token = self.pair()
        self.assertTrue(tablet_link.status("192.168.1.20", token)["connected"])
        seen = []
        result = tablet_link.execute(
            "192.168.1.20", token, "open youtube",
            handler=lambda cmd: seen.append(cmd) or "Opening youtube.")
        self.assertTrue(result["ok"])
        self.assertEqual(seen, ["open youtube"])
        self.assertTrue(tablet_link.disconnect("192.168.1.20", token)["ok"])
        self.assertFalse(tablet_link.status("192.168.1.20", token)["connected"])
        self.assertFalse(tablet_link.execute(
            "192.168.1.20", token, "open youtube", handler=lambda c: "x")["ok"])

    def test_risky_needs_confirmation_and_refused_never_runs(self):
        token = self.pair()
        calls = []
        handler = lambda cmd: calls.append(cmd) or "done"
        ask = tablet_link.execute("192.168.1.20", token, "screenshot", handler=handler)
        self.assertTrue(ask["needsConfirmation"])
        self.assertEqual(calls, [])
        done = tablet_link.execute("192.168.1.20", token, "screenshot",
                                   confirmed=True, handler=handler)
        self.assertTrue(done["ok"])
        for cmd in ("shutdown computer", "delete my files", "buy this",
                    "open terminal", "log in for me"):
            refused = tablet_link.execute("192.168.1.20", token, cmd,
                                          confirmed=True, handler=handler)
            self.assertFalse(refused["ok"], cmd)
        self.assertEqual(calls, ["screenshot"])

    def test_speak_on_computer(self):
        token = self.pair()
        spoken = []
        result = tablet_link.execute("192.168.1.20", token, "say hello Solo",
                                     speaker=spoken.append)
        self.assertTrue(result["ok"])
        self.assertEqual(spoken, ["hello Solo"])

    def test_pair_attempt_lockout(self):
        code = tablet_link.pairing_code()
        wrong = "111111" if code != "111111" else "222222"
        for _ in range(tablet_link.MAX_PAIR_ATTEMPTS):
            self.assertFalse(tablet_link.pair("192.168.1.20", wrong)["ok"])
        locked = tablet_link.pair("192.168.1.20", code)
        self.assertFalse(locked["ok"])
        self.assertIn("Too many", locked["error"])


if __name__ == "__main__":
    unittest.main()


class VoiceStyleTests(unittest.TestCase):
    def test_lilbear_playful_preset(self):
        # voice.py imports config; stub it if the desktop config is absent.
        import types
        if "config" not in sys.modules:
            cfg = types.ModuleType("config")
            cfg.ANIME_PITCH = 1.2
            cfg.PIPER_MODEL = ""
            cfg.VOICE_STYLE = "normal"
            cfg.VOSK_MODEL = ""
            sys.modules["config"] = cfg
        import voice
        self.assertIn("lilbear", voice.VOICE_STYLES)
        preset = voice.VOICE_STYLES["lilbear"]
        self.assertGreater(preset["pitch"], 1.0)
        self.assertIn("Playful", preset["label"])
        self.assertEqual(voice.set_voice_style("lilbear"), "Lilbear Playful")
        self.assertEqual(voice.voice_style(), "lilbear")
        self.assertIsNone(voice.set_voice_style("not-a-style"))
        # playful flavour: short replies get an opener, long ones untouched
        short = voice.playful_reply("Opening YouTube.")
        self.assertNotEqual(short, "Opening YouTube.")
        long_text = "x" * 200
        self.assertEqual(voice.playful_reply(long_text), long_text)
        voice.set_voice_style("normal")
