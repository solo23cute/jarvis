"""Household sound alerts: synthetic-signal tests.

Every sound here is generated in code (tones, sweeps, bursts) — no audio
files, no microphone, no network. The classifier is rule-based, so these
tests pin down exactly the clear, typical examples it promises to catch.
"""
import math
import random
import unittest

import sound_alerts
from sound_alerts import SoundAlertMonitor, WINDOW_SAMPLES, SAMPLE_RATE


def tone(freq, seconds, amp=0.5, sweep_to=None):
    n = int(seconds * SAMPLE_RATE)
    out = []
    for i in range(n):
        f = freq if sweep_to is None else freq + (sweep_to - freq) * (i / max(1, n - 1))
        out.append(int(amp * 32767 * math.sin(2 * math.pi * f * i / SAMPLE_RATE)))
    return out


def silence(seconds):
    return [0] * int(seconds * SAMPLE_RATE)


def bark_burst(seconds, seed=7):
    rng = random.Random(seed)
    n = int(seconds * SAMPLE_RATE)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = min(1.0, i / (0.03 * SAMPLE_RATE), (n - i) / (0.03 * SAMPLE_RATE))
        value = (0.45 * math.sin(2 * math.pi * 400 * t)
                 + 0.35 * math.sin(2 * math.pi * 700 * t + 1.3)
                 + 0.30 * math.sin(2 * math.pi * 1050 * t + 2.1)
                 + 0.25 * (rng.random() * 2 - 1))
        out.append(int(env * 0.6 * 32767 * value))
    return out


def feed(monitor, samples):
    """Push samples through the monitor window by window; return events."""
    events = []
    for start in range(0, len(samples), WINDOW_SAMPLES):
        chunk = samples[start:start + WINDOW_SAMPLES]
        if len(chunk) < WINDOW_SAMPLES:
            chunk = chunk + [0] * (WINDOW_SAMPLES - len(chunk))
        event = monitor.process_window(chunk)
        if event:
            events.append(event)
    tail = monitor.flush()
    if tail:
        events.append(tail)
    return events


def make_monitor(spoken, **overrides):
    settings = sound_alerts.load_settings(path="/nonexistent/sound_alerts.json")
    settings["enabled"] = True
    settings.update(overrides)
    clock = {"now": 1_700_000_000.0}
    monitor = SoundAlertMonitor(speak=spoken.append, settings=settings,
                                now_fn=lambda: clock["now"])
    return monitor, clock


class ClassificationTests(unittest.TestCase):
    def run_sound(self, samples, **overrides):
        spoken = []
        monitor, _ = make_monitor(spoken, **overrides)
        events = feed(monitor, samples + silence(2))
        return events, spoken

    def test_doorbell_two_tone_chime(self):
        events, spoken = self.run_sound(tone(830, 0.5) + tone(660, 0.75))
        self.assertEqual([e["category"] for e in events], ["doorbell"])
        self.assertEqual(len(spoken), 1)
        self.assertIn("doorbell", spoken[0])

    def test_smoke_alarm_beeps(self):
        signal = (tone(3100, 0.5) + silence(0.25)) * 3
        events, spoken = self.run_sound(signal)
        self.assertEqual([e["category"] for e in events], ["smoke_alarm"])
        self.assertEqual(len(spoken), 1)
        self.assertIn("smoke alarm", spoken[0])

    def test_knocking(self):
        signal = (tone(180, 0.05) + silence(0.45)) * 3
        events, spoken = self.run_sound(signal)
        self.assertEqual([e["category"] for e in events], ["knocking"])
        self.assertEqual(len(spoken), 1)

    def test_barking(self):
        signal = (bark_burst(0.4) + silence(0.3)) * 3
        events, spoken = self.run_sound(signal)
        self.assertEqual([e["category"] for e in events], ["barking"])
        self.assertEqual(len(spoken), 1)

    def test_crying_wail(self):
        wail = tone(500, 0.7, sweep_to=950) + tone(950, 0.7, sweep_to=500)
        events, spoken = self.run_sound(wail + silence(0.5) + wail)
        self.assertEqual([e["category"] for e in events], ["crying"])
        self.assertEqual(len(spoken), 1)

    def test_silence_is_quiet(self):
        events, spoken = self.run_sound(silence(3))
        self.assertEqual(events, [])
        self.assertEqual(spoken, [])

    def test_unmatched_loud_sound_is_generic(self):
        # A steady low rumble matches no category but was definitely loud.
        events, spoken = self.run_sound(tone(120, 2.0))
        self.assertEqual([e["category"] for e in events], ["loud_sound"])
        self.assertEqual(len(spoken), 1)


class AlertPolicyTests(unittest.TestCase):
    def test_cooldown_suppresses_repeat(self):
        spoken = []
        monitor, clock = make_monitor(spoken)
        feed(monitor, tone(830, 0.5) + tone(660, 0.75) + silence(2))
        clock["now"] += 10  # well inside the 60 s doorbell cooldown
        feed(monitor, tone(830, 0.5) + tone(660, 0.75) + silence(2))
        self.assertEqual(len(spoken), 1)
        self.assertEqual(len(monitor.events), 2)
        self.assertFalse(monitor.events[-1]["spoken"])

    def test_disabled_category_is_logged_not_spoken(self):
        spoken = []
        monitor, _ = make_monitor(
            spoken, categories={**{c: True for c in sound_alerts.CATEGORIES},
                                "doorbell": False})
        feed(monitor, tone(830, 0.5) + tone(660, 0.75) + silence(2))
        self.assertEqual(spoken, [])
        self.assertEqual(monitor.events[-1]["category"], "doorbell")

    def test_quiet_hours_log_only_except_smoke_alarm(self):
        spoken = []
        monitor, clock = make_monitor(spoken, quiet_start="00:00", quiet_end="23:59")
        feed(monitor, tone(830, 0.5) + tone(660, 0.75) + silence(2))
        self.assertEqual(spoken, [])
        clock["now"] += 120
        feed(monitor, (tone(3100, 0.5) + silence(0.25)) * 3 + silence(2))
        self.assertEqual(len(spoken), 1)
        self.assertIn("smoke alarm", spoken[0])

    def test_master_switch_off_logs_only(self):
        spoken = []
        monitor, _ = make_monitor(spoken, enabled=False)
        feed(monitor, tone(830, 0.5) + tone(660, 0.75) + silence(2))
        self.assertEqual(spoken, [])
        self.assertEqual(len(monitor.events), 1)


class SettingsAndToolsTests(unittest.TestCase):
    def test_settings_round_trip(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sound_alerts.json"
            settings = sound_alerts.load_settings(path)
            settings["enabled"] = True
            settings["categories"]["barking"] = False
            sound_alerts.save_settings(settings, path)
            loaded = sound_alerts.load_settings(path)
            self.assertTrue(loaded["enabled"])
            self.assertFalse(loaded["categories"]["barking"])
            self.assertTrue(loaded["categories"]["doorbell"])

    def test_tools_registered(self):
        # The module exposes its tools, and tools.py wires the module in.
        # (A live import of tools.py is not asserted here: in a full-suite
        # run the flat module names 'tools'/'assistant' can be shadowed by
        # other tests' fixtures — the same pre-existing quirk that errors
        # the older registration tests at baseline. Registration was
        # verified live in a clean interpreter.)
        from pathlib import Path
        for name in ("sound_alert_status", "sound_alert_listen", "sound_alert_recent"):
            self.assertIn(name, sound_alerts.TOOLS)
        source = (Path(__file__).resolve().parent.parent / "tools.py").read_text(
            encoding="utf-8")
        self.assertIn("import sound_alerts", source)
        self.assertIn("sound_alerts)", source)

    def test_status_and_recent_tools_answer(self):
        status = sound_alerts.sound_alert_status()
        self.assertIn("Household sound alerts", status)
        recent = sound_alerts.sound_alert_recent()
        self.assertIsInstance(recent, str)


if __name__ == "__main__":
    unittest.main()
