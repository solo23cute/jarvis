"""Tests for the features merged in from Clicker — AI Buddy (feat/merge-clicker).

Covers: free_brain provider order + model-rename retry + plain-language errors,
voice local STT helpers + edge-tts catalog, timers/Pomodoro, deep research,
knowledge base (TF-IDF), MCP client + server, named agents, suggestions,
streamer coach, desktop-agent modes, and the Bluetooth Windows guard.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import assistant
import bluetooth_audio
import desktop_agent
import free_brain
import knowledge_base
import mcp_server
import mcp_tools
import named_agents
import research
import streamer_coach
import suggestions
import timers
import voice


class FreeBrainTests(unittest.TestCase):
    def setUp(self):
        free_brain._cache.clear()
        free_brain._cooldown.clear()
        self._orig_post = free_brain._post

    def tearDown(self):
        free_brain._post = self._orig_post
        free_brain._cache.clear()
        free_brain._cooldown.clear()

    def test_pollinations_primary_with_openai_fast(self):
        first = free_brain.PROVIDERS[0]
        self.assertEqual(first["id"], "pollinations")
        self.assertEqual(first["model"], "openai-fast")

    def test_ovhcloud_endpoints_present(self):
        models = {p["model"] for p in free_brain.PROVIDERS if p["id"].startswith("ovh")}
        self.assertEqual(models, {"gpt-oss-20b", "Qwen3.5-9B"})

    def test_model_rename_retry(self):
        calls = []

        def fake_post(provider, messages):
            calls.append(provider.get("model"))
            if provider["id"] == "pollinations" and provider["model"] == "openai-fast":
                return 400, '{"error": {"message": "invalid model"}}', ""
            if provider["id"] == "pollinations":
                body = json.dumps({"choices": [{"message": {"content": "hello"}}]})
                return 200, body, ""
            return 503, "", ""

        free_brain._post = fake_post
        reply = free_brain.ask([{"role": "user", "content": "hi there"}])
        self.assertEqual(reply, "hello")
        self.assertEqual(calls[:2], ["openai-fast", "openai"])

    def test_busy_error_is_plain_language(self):
        free_brain._post = lambda provider, messages: (429, "rate limited", "")
        with self.assertRaises(RuntimeError) as ctx:
            free_brain.ask([{"role": "user", "content": "a unique question 12345"}])
        self.assertIn("busy", str(ctx.exception))
        self.assertNotIn("429", str(ctx.exception))


class VoiceTests(unittest.TestCase):
    def test_windows_speech_unavailable_off_windows(self):
        if os.name == "nt":
            self.skipTest("Windows-only check")
        self.assertFalse(voice.windows_speech_available())
        with self.assertRaises(RuntimeError):
            voice.transcribe_windows_speech(b"not a wav")

    def test_local_stt_available_is_bool(self):
        self.assertIsInstance(voice.local_stt_available(), bool)

    def test_edge_voice_catalog_and_choice(self):
        catalog = voice.list_edge_voices()
        self.assertIn("aria", catalog)
        self.assertTrue(catalog["aria"].endswith("Neural"))
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("APPDATA")
            os.environ["APPDATA"] = tmp
            try:
                voice._edge_voice = None
                self.assertEqual(voice.set_edge_voice("jenny"), "en-US-JennyNeural")
                self.assertEqual(voice.edge_voice(), "en-US-JennyNeural")
                self.assertIsNone(voice.set_edge_voice("no-such-voice"))
                self.assertTrue(voice.set_tts_engine("edge"))
                self.assertEqual(voice.tts_engine(), "edge")
                self.assertFalse(voice.set_tts_engine("bogus"))
            finally:
                voice._edge_voice = None
                if old is None:
                    os.environ.pop("APPDATA", None)
                else:
                    os.environ["APPDATA"] = old


class FakeStore:
    def __init__(self):
        self.items = []
        self._next = 1

    def add_reminder(self, text, due_iso, repeat="none", kind="timer"):
        item = {"id": self._next, "text": text, "due": due_iso, "kind": kind, "repeat": repeat}
        self._next += 1
        self.items.append(item)
        return item

    def list_reminders(self):
        return list(self.items)

    def get_reminder(self, rid):
        for item in self.items:
            if str(item["id"]) == str(rid):
                return item
        return None

    def delete_reminder(self, rid):
        self.items = [i for i in self.items if str(i["id"]) != str(rid)]


class TimerTests(unittest.TestCase):
    def test_pomodoro_default_25_minutes(self):
        store = FakeStore()
        entry, total = timers.start(store=store, pomodoro=True)
        self.assertEqual(total, 25 * 60)
        self.assertEqual(entry["text"], "Pomodoro")

    def test_duration_text_and_cancel(self):
        store = FakeStore()
        out = timers.execute_timer({"action": "start", "duration": "1 hour 30 minutes", "label": "tea"}, store=store)
        self.assertIn("1 hour 30 minutes", out)
        self.assertEqual(len(timers.list_timers(store)), 1)
        rid = timers.list_timers(store)[0]["id"]
        out = timers.execute_timer({"action": "cancel", "id": rid}, store=store)
        self.assertIn("Canceled timer", out)
        self.assertEqual(timers.list_timers(store), [])

    def test_timer_lands_in_jarvis_reminder_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = assistant.ASSISTANT_DIR
            assistant.ASSISTANT_DIR = Path(tmp)
            try:
                out = timers.timer(action="start", minutes=2, label="stretch")
                self.assertIn("Timer", out)
                self.assertEqual(len(timers.list_timers()), 1)
                self.assertIn("stretch", assistant.list_reminders())
            finally:
                assistant.ASSISTANT_DIR = old


class ResearchTests(unittest.TestCase):
    def test_report_saved_with_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = research.deep_research(
                "bear facts", depth=1,
                search_fn=lambda q: "See https://example.com/bears and https://example.org/facts",
                page_fn=lambda url: "Bears are large mammals. " * 5,
                save_dir=tmp)
            self.assertIn("Research report saved", out)
            files = list(Path(tmp).glob("*.md"))
            self.assertEqual(len(files), 1)
            text = files[0].read_text(encoding="utf-8")
            self.assertIn("https://example.com/bears", text)
            self.assertIn("Bears are large mammals", text)


class KnowledgeBaseTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("JARVIS_KNOWLEDGE")
        os.environ["JARVIS_KNOWLEDGE"] = str(Path(self._tmp.name) / "kb.json")

    def tearDown(self):
        if self._old is None:
            os.environ.pop("JARVIS_KNOWLEDGE", None)
        else:
            os.environ["JARVIS_KNOWLEDGE"] = self._old
        self._tmp.cleanup()

    def test_add_search_delete(self):
        out = knowledge_base.knowledge_base(action="add_text", text="The bear den store lists free games.",
                                            title="Store note")
        self.assertIn("Saved to the knowledge base", out)
        results = knowledge_base.search("bear den store")
        self.assertTrue(results)
        self.assertEqual(results[0]["title"], "Store note")
        self.assertEqual(knowledge_base.stats()["documents"], 1)
        out = knowledge_base.knowledge_base(action="delete", title="Store note")
        self.assertIn("Deleted knowledge document", out)
        self.assertEqual(knowledge_base.stats()["documents"], 0)


FAKE_MCP_SERVER = r'''
import json, sys
for line in sys.stdin:
    try:
        msg = json.loads(line)
    except ValueError:
        continue
    method, rid = msg.get("method"), msg.get("id")
    if method == "initialize":
        print(json.dumps({"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": "2025-06-18", "capabilities": {}, "serverInfo": {"name": "fake", "version": "0"}}}), flush=True)
    elif method == "tools/list":
        print(json.dumps({"jsonrpc": "2.0", "id": rid, "result": {"tools": [{"name": "echo", "description": "Echo text back", "inputSchema": {"type": "object", "properties": {}}}]}}), flush=True)
    elif method == "tools/call":
        text = (msg.get("params") or {}).get("arguments", {}).get("text", "")
        print(json.dumps({"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": "echo: " + text}]}}), flush=True)
'''


class McpTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("JARVIS_MCP")
        os.environ["JARVIS_MCP"] = str(Path(self._tmp.name) / "mcp.json")
        self.server_py = Path(self._tmp.name) / "fake_server.py"
        self.server_py.write_text(FAKE_MCP_SERVER, encoding="utf-8")

    def tearDown(self):
        if self._old is None:
            os.environ.pop("JARVIS_MCP", None)
        else:
            os.environ["JARVIS_MCP"] = self._old
        self._tmp.cleanup()

    def test_client_round_trip(self):
        mcp_tools.add_server("fake", sys.executable, [str(self.server_py)])
        tools = mcp_tools.server_tools("fake", timeout=15)
        self.assertEqual([t["name"] for t in tools], ["echo"])
        out = mcp_tools.call_tool("fake", "echo", {"text": "hello"}, timeout=15)
        self.assertEqual(out, "echo: hello")

    def test_jarvis_mcp_server_lists_tools(self):
        # test_second_brain installs a lightweight fake tools module; remove it
        # temporarily so this integration test exercises Jarvis's real registry.
        fake_tools = sys.modules.pop("tools", None)
        try:
            import importlib
            real_tools = importlib.import_module("tools")
            resp = mcp_server._handle({"method": "initialize", "id": 1, "params": {}})
            self.assertEqual(resp["result"]["serverInfo"]["name"], "Jarvis")
            resp = mcp_server._handle({"method": "tools/list", "id": 2, "params": {}})
            names = {t["name"] for t in resp["result"]["tools"]}
            self.assertIn("timer", names)
            self.assertIn("knowledge_base", names)
        finally:
            if fake_tools is not None:
                sys.modules["tools"] = fake_tools


class NamedAgentTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old = {k: os.environ.get(k) for k in ("JARVIS_AGENTS", "JARVIS_AGENTS_DIR")}
        os.environ["JARVIS_AGENTS"] = str(Path(self._tmp.name) / "agents.json")
        os.environ["JARVIS_AGENTS_DIR"] = str(Path(self._tmp.name) / "Agents")

    def tearDown(self):
        for key, value in self._old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self._tmp.cleanup()

    def test_create_remember_recall_delete(self):
        out = named_agents.named_agents(action="create", name="Clipper", instructions="Cut stream clips", role="Editor")
        self.assertIn("Created agent Clipper", out)
        named_agents.named_agents(action="remember", name="Clipper", text="Solo likes 30 second clips")
        out = named_agents.named_agents(action="recall", name="Clipper", query="clips")
        self.assertIn("30 second clips", out)
        out = named_agents.named_agents(action="delete", name="Clipper")
        self.assertIn("Deleted agent Clipper", out)
        self.assertEqual(named_agents.list_agents(), [])


class SuggestionTests(unittest.TestCase):
    def test_generate_dismiss_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_dir = assistant.ASSISTANT_DIR
            old_path = os.environ.get("JARVIS_SUGGESTIONS")
            assistant.ASSISTANT_DIR = Path(tmp)
            os.environ["JARVIS_SUGGESTIONS"] = str(Path(tmp) / "suggestions.json")
            try:
                assistant.add_todo("test the new build")
                items = suggestions.generate()
                titles = [i["title"] for i in items]
                self.assertTrue(any(t.startswith("Work on:") for t in titles))
                self.assertIn("Plan my day", titles)
                day = next(i for i in items if i["title"] == "Plan my day")
                suggestions.dismiss(day["id"])
                titles = [i["title"] for i in suggestions.generate()]
                self.assertNotIn("Plan my day", titles)
                out = suggestions.suggestions(action="reset")
                self.assertIn("Reset", out)
            finally:
                assistant.ASSISTANT_DIR = old_dir
                if old_path is None:
                    os.environ.pop("JARVIS_SUGGESTIONS", None)
                else:
                    os.environ["JARVIS_SUGGESTIONS"] = old_path


class StreamerCoachTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("JARVIS_STREAMER")
        os.environ["JARVIS_STREAMER"] = str(Path(self._tmp.name) / "streamer.json")

    def tearDown(self):
        if self._old is None:
            os.environ.pop("JARVIS_STREAMER", None)
        else:
            os.environ["JARVIS_STREAMER"] = self._old
        self._tmp.cleanup()

    def test_save_and_review(self):
        out = streamer_coach.coach(action="save", name="ThatLadyBears", platform="Twitch", followers="179")
        self.assertIn("Saved your streamer profile", out)
        review = streamer_coach.coach(action="review")
        self.assertIn("honest truth", review)
        self.assertIn("ThatLadyBears", review)
        quality = streamer_coach.coach(action="quality")
        self.assertIn("Bitrate", quality)


class DesktopModeTests(unittest.TestCase):
    def test_normalize_mode_aliases(self):
        self.assertEqual(desktop_agent.normalize_mode("dry-run"), "dry_run")
        self.assertEqual(desktop_agent.normalize_mode("explain"), "guide")
        self.assertEqual(desktop_agent.normalize_mode("bg"), "background")
        self.assertEqual(desktop_agent.normalize_mode("nonsense"), "drive")

    def test_mode_and_speed_persist(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "agent_settings.json"
            orig = desktop_agent._settings_path
            desktop_agent._settings_path = lambda: target
            try:
                self.assertEqual(desktop_agent.set_mode("guide"), "guide")
                self.assertEqual(desktop_agent.current_mode(), "guide")
                self.assertEqual(desktop_agent.set_speed("deliberate"), "deliberate")
                self.assertEqual(desktop_agent.current_speed(), "deliberate")
                self.assertGreater(desktop_agent.step_delay(), desktop_agent.SPEED_DELAYS["balanced"])
                with self.assertRaises(ValueError):
                    desktop_agent.set_speed("ludicrous")
            finally:
                desktop_agent._settings_path = orig


class BluetoothGuardTests(unittest.TestCase):
    def test_non_windows_message(self):
        if os.name == "nt":
            self.skipTest("guard only fires off Windows")
        out = bluetooth_audio.execute_bluetooth({"action": "list"})
        self.assertIn("only work on Windows", out)

    def test_module_imports_without_winreg(self):
        self.assertTrue(hasattr(bluetooth_audio, "diagnose_bluetooth"))
        self.assertTrue(hasattr(bluetooth_audio, "repair_bluetooth"))


if __name__ == "__main__":
    unittest.main()
