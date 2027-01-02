"""Preview 5 fix regressions (Lady Bear's hands-on list, 2027-01-02).

1. The PC app window's page loads web/ui_styles.js through the PC
   server — the route was missing, so the look registry never
   loaded in the app window and no colour/design/face pick could
   ever show on the stage.
3. Out of the box, the brain choice is Jarvis's own brain with the
   bundled GGUF as its model — not the model picker's (possibly
   uninstalled) recommendation.
5. A chat turn has a hard time budget on the server.
6. The launcher waits for the web app to answer before opening the
   window, bounded.
"""
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_TMP = tempfile.mkdtemp(prefix="jarvis-preview5-")
os.environ["JARVIS_BRAIN_CHOICE"] = str(Path(_TMP) / "brain_choice.json")
os.environ["JARVIS_MODEL_PICKER"] = str(Path(_TMP) / "model_picker.json")
os.environ["JARVIS_PERSONA_STATE"] = str(Path(_TMP) / "persona_state.json")

# tests/test_personas.py points JARVIS_PERSONA_DIR at its own temp
# folder at import time; when both modules share a process, the file
# personas (maya, stark, hitachi, sasuke, ...) would vanish from the
# roster. Guard like tests/test_roster_and_shelf.py does: clear it
# for this module's run only, and put it back afterwards so
# test_personas still finds its own folder when its turn comes.
_SAVED_PERSONA_DIR = None


def setUpModule():
    global _SAVED_PERSONA_DIR
    _SAVED_PERSONA_DIR = os.environ.pop("JARVIS_PERSONA_DIR", None)


def tearDownModule():
    if _SAVED_PERSONA_DIR is not None:
        os.environ["JARVIS_PERSONA_DIR"] = _SAVED_PERSONA_DIR


class UiStylesRouteTest(unittest.TestCase):
    def test_ui_styles_js_is_served(self):
        import brain  # noqa: F401  (import order the app itself uses;
        # importing server first trips a pre-existing circular import)
        import server
        self.assertIn("/ui_styles.js", server.STATIC)
        name, _ctype = server.STATIC["/ui_styles.js"]
        self.assertTrue((server.WEB_DIR / name).is_file())


class BrainDefaultTest(unittest.TestCase):
    def test_default_choice_is_own_brain(self):
        import switcher
        self.assertEqual(switcher.brain_choice("")["choice"], "own")
        directive = switcher.chat_directive("")
        self.assertFalse(directive["skip_own"])

    def test_default_model_is_the_bundled_gguf_when_present(self):
        import config
        import switcher
        fake = Path(_TMP) / config.BUNDLED_MODEL_FILENAME
        fake.write_bytes(b"GGUF")
        saved_path, saved_name = config.BUNDLED_MODEL_PATH, config.BUNDLED_MODEL_FILENAME
        config.BUNDLED_MODEL_PATH = fake
        try:
            choice = switcher.brain_choice("")
            self.assertEqual(choice["model"], config.BUNDLED_MODEL_FILENAME)
            self.assertEqual(switcher.chat_directive("")["model"],
                             config.BUNDLED_MODEL_FILENAME)
        finally:
            config.BUNDLED_MODEL_PATH = saved_path
            config.BUNDLED_MODEL_FILENAME = saved_name


class ChatBudgetTest(unittest.TestCase):
    def test_chat_turn_timeout_is_bounded(self):
        import brain  # noqa: F401  (see UiStylesRouteTest)
        import server
        self.assertGreater(server.CHAT_TURN_TIMEOUT, 0)
        self.assertLessEqual(server.CHAT_TURN_TIMEOUT, 180)


class _OkHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


class LauncherWaitTest(unittest.TestCase):
    def test_wait_for_server_true_when_answering(self):
        import launcher
        httpd = HTTPServer(("127.0.0.1", 0), _OkHandler)
        port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            self.assertTrue(launcher._wait_for_server(
                "http://127.0.0.1:%d/" % port, timeout=5))
        finally:
            httpd.shutdown()

    def test_wait_for_server_false_when_silent(self):
        import launcher
        self.assertFalse(launcher._wait_for_server(
            "http://127.0.0.1:9/", timeout=0.6))


class VoiceSwitchTest(unittest.TestCase):
    """Voice-command switching (Solo, 2027-01-02): saying it switches
    it — through personas.set_active_persona, the same function the
    Switch persona button ends at."""

    def setUp(self):
        import personas
        personas.set_active_persona("jarvis")

    def test_switch_brains_to(self):
        import personas
        reply = personas.handle_command("switch brains to maya")
        self.assertIsNotNone(reply)
        self.assertEqual(personas.active_persona_id(), "maya")

    def test_talk_to_and_get_me(self):
        import personas
        self.assertIsNotNone(personas.handle_command("talk to stark"))
        self.assertEqual(personas.active_persona_id(), "stark")
        self.assertIsNotNone(personas.handle_command("get me friday"))
        self.assertEqual(personas.active_persona_id(), "friday")

    def test_jarvis_prefix_and_hitachi(self):
        import personas
        reply = personas.handle_command("Jarvis, switch to Hitachi")
        self.assertIsNotNone(reply)
        self.assertEqual(personas.active_persona_id(), "hitachi")
        reply = personas.handle_command("switch to Sasuke")
        self.assertIsNotNone(reply)
        self.assertEqual(personas.active_persona_id(), "sasuke")

    def test_unknown_name_gets_plain_reply_and_no_switch(self):
        import personas
        reply = personas.handle_command("switch to bob")
        self.assertIsNotNone(reply)
        self.assertIn("don't have a persona called 'Bob'", reply)
        self.assertIn("Hitachi", reply)  # the roster is listed
        self.assertIn("Sasuke", reply)
        self.assertEqual(personas.active_persona_id(), "jarvis")

    def test_ordinary_talk_is_not_hijacked(self):
        import personas
        self.assertIsNone(personas.handle_command(
            "talk to maya about the game"))
        self.assertIsNone(personas.handle_command("get me a coffee"))
        self.assertIsNone(personas.handle_command("be happy"))
        self.assertEqual(personas.active_persona_id(), "jarvis")

    def test_quick_commands_layer_routes_the_switch(self):
        import personas
        import quick_commands
        reply = quick_commands.handle("switch brains to sage")
        self.assertIsNotNone(reply)
        self.assertEqual(personas.active_persona_id(), "sage")


class ListeningFixesTest(unittest.TestCase):
    """Listening (Solo, 2027-01-02): bounded turns, patient
    endpointing, a noise gate, and no self-hearing."""

    def _page(self):
        return (Path(__file__).resolve().parents[1]
                / "web" / "index.html").read_text(encoding="utf-8")

    def test_mic_stays_closed_while_a_turn_runs(self):
        html = self._page()
        self.assertIn("let chatPending = false;", html)
        self.assertIn("!chatPending", html)  # hfCanRun gate

    def test_ambient_noise_gate_exists(self):
        html = self._page()
        self.assertIn("AMBIENT_FILLER", html)
        self.assertIn("Heard background noise — ignored.", html)
        self.assertIn("slice(0, 500)", html)  # bounded utterance

    def test_speech_end_reopens_the_mic_not_the_estimate(self):
        html = self._page()
        self.assertIn("speakGen", html)

    def test_android_endpointing_is_patient(self):
        java = (Path(__file__).resolve().parents[1] / "android" / "app"
                / "src" / "main" / "java" / "com" / "freebuff"
                / "jarvis" / "PhoneBridge.java").read_text(
                    encoding="utf-8")
        self.assertIn(
            "EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 3000L",
            java)
        self.assertIn(
            "EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, 2500L",
            java)
        self.assertIn("CONFIDENCE_SCORES", java)  # noise floor

    def test_pc_mic_listen_is_patient_and_gated(self):
        import voice
        src = Path(voice.__file__).read_text(encoding="utf-8")
        self.assertIn("recognizer.pause_threshold = 1.6", src)
        self.assertIn("energy_threshold * 1.5", src)


class AcceptanceBarTest(unittest.TestCase):
    """Solo's top bar (2027-01-02): the main UI opens red and black,
    every brain is built into Jarvis, and no code path lets Jarvis
    download a model on his own."""

    def test_no_download_tools_reach_the_agent(self):
        import brain_shelf
        import own_brain
        self.assertNotIn("own_brain_download_model", own_brain.TOOLS)
        self.assertNotIn("brain_shelf_download", brain_shelf.TOOLS)
        self.assertNotIn("brain_shelf_desktop_download",
                         brain_shelf.TOOLS)

    def test_default_look_is_bear_with_the_little_bear_face(self):
        import ui_styles
        self.assertEqual(ui_styles.DEFAULT_STYLE, "bear")
        self.assertEqual(ui_styles.DEFAULT_HOLOGRAM, "bearface")
        payload = ui_styles.web_payload()
        self.assertEqual(payload["holograms"]["bearface"]["face"],
                         "bear")
        self.assertEqual(payload["holograms"]["eye"]["face"], "eye")

    def test_hitachi_and_sasuke_are_built_in(self):
        import personas
        import ui_styles
        for pid, face in (("hitachi", "eye"),
                          ("sasuke", "orbgalaxy")):
            p = personas.get_persona(pid)
            self.assertIsNotNone(p, pid)
            # No model to select, ever — the built-in brain only.
            self.assertEqual(p["model"], "", pid)
            self.assertEqual(ui_styles.hologram_for_persona(pid),
                             face, pid)
            # The shared specialty is in the brief: anime games,
            # made and remade in other styles, always original.
            self.assertIn("anime", p["prompt"].lower(), pid)
            self.assertIn("original", p["prompt"].lower(), pid)
        self.assertEqual(ui_styles.hologram_for_persona("lilbear"),
                         "bearface")


if __name__ == "__main__":
    unittest.main()
