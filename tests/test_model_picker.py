"""Tests for the hardware-aware model picker: model_picker.py.

Covers the RAM tiers, machine profile with patched hardware reads,
recommendation precedence (saved override > persona definition >
biggest installed that fits > tier suggestion), installed-model size
parsing and capping, override save/clear, apply (only to installed
models, through the mocked switchers), and the tools. No real
hardware dependence, no server, no downloads.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import model_picker as mp  # noqa: E402


class PickerTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="jarvis-model-picker-test-")
        self._old_env = os.environ.get("JARVIS_MODEL_PICKER")
        os.environ["JARVIS_MODEL_PICKER"] = str(Path(self._tmp) / "picker.json")

    def tearDown(self):
        if self._old_env is None:
            os.environ.pop("JARVIS_MODEL_PICKER", None)
        else:
            os.environ["JARVIS_MODEL_PICKER"] = self._old_env

    def with_ram(self, gb):
        raw = None if gb is None else int(gb * (1024 ** 3))
        return mock.patch.object(mp, "_total_ram_bytes", return_value=raw)


class TierTests(PickerTestCase):
    def test_tiers(self):
        self.assertEqual(mp.tier_for_ram(3), "small")
        self.assertEqual(mp.tier_for_ram(8), "medium")
        self.assertEqual(mp.tier_for_ram(16), "large")
        self.assertEqual(mp.tier_for_ram(32), "xl")
        self.assertEqual(mp.tier_for_ram(None), "medium")

    def test_params_parsing(self):
        self.assertEqual(mp._params_billions("qwen2.5-coder:7b"), 7.0)
        self.assertEqual(mp._params_billions("llama3.2:3b"), 3.0)
        self.assertEqual(mp._params_billions("big-model:32B"), 32.0)
        self.assertIsNone(mp._params_billions("mystery-model"))


class RecommendTests(PickerTestCase):
    def test_biggest_installed_that_fits(self):
        installed = ["llama3.2:3b", "qwen2.5-coder:7b", "qwen2.5-coder:32b"]
        with self.with_ram(8), \
                mock.patch.object(mp, "installed_models", return_value=installed):
            rec = mp.recommend()
        self.assertEqual(rec["model"], "qwen2.5-coder:7b")
        self.assertEqual(rec["tier"], "medium")

    def test_xl_machine_takes_biggest(self):
        installed = ["llama3.2:3b", "qwen2.5-coder:32b"]
        with self.with_ram(32), \
                mock.patch.object(mp, "installed_models", return_value=installed):
            rec = mp.recommend()
        self.assertEqual(rec["model"], "qwen2.5-coder:32b")

    def test_small_machine_avoids_big_models(self):
        installed = ["qwen2.5-coder:7b", "qwen2.5-coder:32b"]
        with self.with_ram(4), \
                mock.patch.object(mp, "installed_models", return_value=installed):
            rec = mp.recommend()
        # Nothing fits the small cap: the smallest installed is chosen,
        # and the reason says the tier was small.
        self.assertEqual(rec["model"], "qwen2.5-coder:7b")
        self.assertEqual(rec["tier"], "small")

    def test_no_server_falls_back_to_tier_suggestion(self):
        with self.with_ram(16), \
                mock.patch.object(mp, "installed_models", return_value=[]):
            rec = mp.recommend()
        self.assertEqual(rec["model"], "qwen2.5-coder:14b")
        self.assertEqual(rec["source"], "hardware recommendation")

    def test_override_wins_over_hardware(self):
        mp.set_override("ultron", "pinned:70b")
        with self.with_ram(4), \
                mock.patch.object(mp, "installed_models",
                                  return_value=["llama3.2:3b"]):
            rec = mp.recommend("ultron")
        self.assertEqual(rec["model"], "pinned:70b")
        self.assertEqual(rec["source"], "your saved choice")
        # A different persona is not pinned.
        with self.with_ram(4), \
                mock.patch.object(mp, "installed_models",
                                  return_value=["llama3.2:3b"]):
            other = mp.recommend("friday")
        self.assertEqual(other["model"], "llama3.2:3b")


class OverrideAndApplyTests(PickerTestCase):
    def test_set_and_clear_override(self):
        mp.brain_model_set(persona="friday", model="quick:3b")
        self.assertEqual(mp.override_for("friday"), "quick:3b")
        saved = json.loads(Path(os.environ["JARVIS_MODEL_PICKER"]).read_text())
        self.assertEqual(saved["personas"]["friday"], "quick:3b")
        mp.brain_model_set(persona="friday", model="")
        self.assertEqual(mp.override_for("friday"), "")

    def test_apply_switches_only_when_installed(self):
        with self.with_ram(8), \
                mock.patch.object(mp, "installed_models",
                                  return_value=["qwen2.5-coder:7b"]), \
                mock.patch("model_profiles.select_local_model",
                           return_value="switched ok") as switch:
            out = mp.apply()
        self.assertEqual(out, "switched ok")
        switch.assert_called_once_with(backend="ollama", model="qwen2.5-coder:7b")

    def test_apply_refuses_uninstalled_without_downloading(self):
        with self.with_ram(16), \
                mock.patch.object(mp, "installed_models",
                                  return_value=["llama3.2:3b"]), \
                mock.patch.object(mp, "recommend",
                                  return_value={"persona": "", "model": "qwen2.5-coder:14b",
                                                "source": "hardware recommendation",
                                                "tier": "large", "ram_gb": 16.0,
                                                "cpus": 8, "reason": "test"}):
            out = mp.apply()
        self.assertIn("not installed", out)
        self.assertIn("nothing was downloaded", out)

    def test_tools_registered(self):
        for name in ("brain_model_recommendation", "brain_model_set",
                     "brain_model_apply"):
            self.assertIn(name, mp.TOOLS)

    def test_recommendation_tool_text(self):
        with self.with_ram(8), \
                mock.patch.object(mp, "installed_models",
                                  return_value=["qwen2.5-coder:7b"]):
            out = mp.brain_model_recommendation()
        self.assertIn("qwen2.5-coder:7b", out)
        self.assertIn("medium tier", out)


if __name__ == "__main__":
    unittest.main()
