"""Tests for the HeyClicky-style extras (feat/heyclicky-extras).

Covers: buddy_draw command builders + tool argument parsing, the walkthrough
step state machine + step parsing + banking/payment block, and routine
parsing, scheduling maths, the ask-first safety gate and due firing with
fake say/run/confirm callbacks (no screen, voice or mouse needed).
"""
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import buddy_draw
import routines
import walkthrough


class BuddyDrawTests(unittest.TestCase):
    def test_circle_command(self):
        cmd = buddy_draw.circle_at(100, 200, "Save", radius=30)
        self.assertEqual(cmd, {"kind": "circle", "x": 100, "y": 200,
                               "radius": 30, "label": "Save"})

    def test_marker_number_clamped(self):
        self.assertEqual(buddy_draw.step_marker(5, 6, 0)["number"], 1)
        self.assertEqual(buddy_draw.step_marker(5, 6, 250)["number"], 99)

    def test_sketch_needs_two_points(self):
        with self.assertRaises(ValueError):
            buddy_draw.sketch_stroke([[1, 2]])
        cmd = buddy_draw.sketch_stroke([[1, 2], [3, 4], [5, 6]])
        self.assertEqual(cmd["kind"], "sketch")
        self.assertEqual(len(cmd["points"]), 3)

    def test_parse_points(self):
        self.assertEqual(buddy_draw.parse_points("10,20; 30,40"), [[10, 20], [30, 40]])
        with self.assertRaises(ValueError):
            buddy_draw.parse_points("10;20")

    def test_card_lines_cleaned(self):
        cmd = buddy_draw.picture_card(1, 2, "Step 2", ["", "  Click   OK ", "Done"])
        self.assertEqual(cmd["lines"], ["Click OK", "Done"])

    def test_normalize_rejects_unknown_kind(self):
        with self.assertRaises(ValueError):
            buddy_draw.normalize_commands([{"kind": "laser", "x": 1, "y": 2}])

    def test_normalize_round_trip(self):
        cmds = buddy_draw.normalize_commands([
            {"kind": "circle", "x": 1, "y": 2},
            {"kind": "marker", "x": 3, "y": 4, "number": 2, "label": "OK"},
            {"kind": "card", "x": 5, "y": 6, "title": "Hi", "lines": ["a"]},
        ])
        self.assertEqual([c["kind"] for c in cmds], ["circle", "marker", "card"])

    def test_tool_bad_action(self):
        self.assertIn("Unknown buddy_draw action", buddy_draw.buddy_draw(action="laser"))


class WalkthroughParseTests(unittest.TestCase):
    def test_step_lines_with_targets(self):
        steps = walkthrough.parse_steps(
            "STEP: Click the File menu | TARGET: File menu\n"
            "STEP: Click Save | TARGET: Save")
        self.assertEqual(len(steps), 2)
        self.assertEqual(steps[0]["target"], "File menu")
        self.assertEqual(steps[1]["say"], "Click Save")

    def test_numbered_and_plain_lines(self):
        steps = walkthrough.parse_steps("1. Open Settings :: Settings\n- Then scroll down")
        self.assertEqual(steps[0]["target"], "Settings")
        self.assertEqual(steps[1], {"say": "Then scroll down", "target": ""})

    def test_target_none_becomes_empty(self):
        steps = walkthrough.parse_steps("STEP: Look at the top bar | TARGET: none")
        self.assertEqual(steps[0]["target"], "")

    def test_step_cap(self):
        text = "\n".join("Do thing %d" % i for i in range(30))
        self.assertEqual(len(walkthrough.parse_steps(text)), walkthrough.MAX_STEPS)


class WalkthroughStateTests(unittest.TestCase):
    def setUp(self):
        self.wt = walkthrough.Walkthrough("open settings", [
            {"say": "Open Settings", "target": "Settings"},
            {"say": "Click Sound", "target": "Sound"},
            {"say": "Move the slider", "target": ""},
        ])

    def test_spoken_step(self):
        self.assertEqual(self.wt.spoken_step(), "Step 1 of 3. Open Settings")

    def test_advance_and_finish(self):
        self.assertTrue(self.wt.advance())
        self.assertEqual(self.wt.current()["say"], "Click Sound")
        self.assertTrue(self.wt.advance())
        self.assertFalse(self.wt.advance())
        self.assertEqual(self.wt.status, "done")
        self.assertIsNone(self.wt.current())

    def test_back_and_repeat(self):
        self.wt.advance()
        self.assertEqual(self.wt.repeat()["say"], "Click Sound")
        self.assertEqual(self.wt.back()["say"], "Open Settings")
        self.assertEqual(self.wt.back()["say"], "Open Settings")  # cannot go before step 1

    def test_stop(self):
        self.wt.stop()
        self.assertEqual(self.wt.status, "stopped")
        self.assertIsNone(self.wt.current())

    def test_empty_walkthrough_is_done(self):
        wt = walkthrough.Walkthrough("nothing", [])
        self.assertEqual(wt.status, "done")
        self.assertIsNone(wt.current())


class WalkthroughSafetyTests(unittest.TestCase):
    def test_blocked_words_found(self):
        self.assertEqual(walkthrough.blocked_context("open my bank app"), "bank")
        self.assertEqual(walkthrough.blocked_context("PayPal checkout"), "paypal")

    def test_clean_text_passes(self):
        self.assertEqual(walkthrough.blocked_context("open OBS settings"), "")

    def test_start_refuses_bank_task(self):
        reply = walkthrough.walkthrough(action="start", task="walk me through my bank transfer")
        self.assertIn("never walked through", reply)

    def test_fingerprint_change(self):
        base = bytes([100] * 100)
        same = bytes([100] * 100)
        moved = bytes([200] * 100)
        self.assertEqual(walkthrough.fingerprint_change(base, same), 0.0)
        self.assertEqual(walkthrough.fingerprint_change(base, moved), 1.0)
        self.assertEqual(walkthrough.fingerprint_change(None, moved), 0.0)


class RoutineParseTests(unittest.TestCase):
    def test_tuesday_at_five_defaults_pm(self):
        parsed = routines.parse_routine("every Tuesday at five, check my stream schedule")
        self.assertEqual(parsed["days"], [1])
        self.assertEqual((parsed["hour"], parsed["minute"]), (17, 0))
        self.assertEqual(parsed["action"], "check my stream schedule")

    def test_weekday_morning_time(self):
        parsed = routines.parse_routine("every weekday at 8:30 am, read me the news")
        self.assertEqual(parsed["days"], [0, 1, 2, 3, 4])
        self.assertEqual((parsed["hour"], parsed["minute"]), (8, 30))
        self.assertEqual(parsed["action"], "read me the news")

    def test_action_first_phrasing(self):
        parsed = routines.parse_routine("water the plants every morning at 7")
        self.assertEqual(parsed["days"], [0, 1, 2, 3, 4, 5, 6])
        self.assertEqual(parsed["hour"], 7)
        self.assertEqual(parsed["action"], "water the plants")

    def test_two_days_and_remind_me(self):
        parsed = routines.parse_routine(
            "every Tuesday and Thursday at 5 pm remind me to post the clip")
        self.assertEqual(parsed["days"], [1, 3])
        self.assertEqual(parsed["hour"], 17)
        self.assertEqual(parsed["action"], "post the clip")

    def test_24h_time(self):
        parsed = routines.parse_routine("every day at 17:45, check the stream")
        self.assertEqual((parsed["hour"], parsed["minute"]), (17, 45))

    def test_missing_time_rejected(self):
        with self.assertRaises(ValueError):
            routines.parse_routine("every Tuesday, check the schedule")

    def test_missing_action_rejected(self):
        with self.assertRaises(ValueError):
            routines.parse_routine("every Tuesday at five")


class RoutineScheduleTests(unittest.TestCase):
    def setUp(self):
        self.routine = {"days": [1], "hour": 17, "minute": 0, "action": "check",
                        "created": "2026-12-21T09:00:00", "last_run": ""}

    def test_next_run_same_week(self):
        monday = datetime(2026, 12, 21, 10, 0)  # a Monday
        self.assertEqual(routines.next_run(self.routine, monday),
                         datetime(2026, 12, 22, 17, 0))

    def test_next_run_rolls_a_week(self):
        tuesday_late = datetime(2026, 12, 22, 18, 0)
        self.assertEqual(routines.next_run(self.routine, tuesday_late),
                         datetime(2026, 12, 29, 17, 0))

    def test_describe_schedule(self):
        self.assertEqual(routines.describe_schedule(self.routine),
                         "every Tuesday at 5:00 PM")
        daily = {"days": [0, 1, 2, 3, 4, 5, 6], "hour": 7, "minute": 5}
        self.assertEqual(routines.describe_schedule(daily), "every day at 7:05 AM")


class RoutineSafetyAndFiringTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("JARVIS_ROUTINES")
        os.environ["JARVIS_ROUTINES"] = os.path.join(self.tmp.name, "routines.json")
        self.said = []
        self.ran = []

    def tearDown(self):
        if self._old is None:
            os.environ.pop("JARVIS_ROUTINES", None)
        else:
            os.environ["JARVIS_ROUTINES"] = self._old
        self.tmp.cleanup()

    def _add_due(self, text):
        routine = routines.add_routine(text)
        # Pretend it was created long ago so it is due right now.
        data = routines._load()
        for item in data["routines"]:
            item["created"] = "2026-01-01T00:00:00"
        routines._save(data)
        return routine

    def test_classify(self):
        self.assertEqual(routines.classify_action("buy more bits"), "ask_first")
        self.assertEqual(routines.classify_action("delete the old file"), "ask_first")
        self.assertEqual(routines.classify_action("log in to my account"), "ask_first")
        self.assertEqual(routines.classify_action("play my favourite game"), "auto")
        self.assertEqual(routines.classify_action("tell me the weather"), "auto")

    def test_auto_routine_runs(self):
        self._add_due("every day at 6 am, tell me the weather")
        fired = routines.run_due(now=datetime(2026, 12, 25, 12, 0),
                                  say=self.said.append, run_command=self.ran.append)
        self.assertEqual(len(fired), 1)
        self.assertEqual(self.ran, ["tell me the weather"])
        # Second tick straight away: not due again.
        fired = routines.run_due(now=datetime(2026, 12, 25, 12, 1),
                                  say=self.said.append, run_command=self.ran.append)
        self.assertEqual(fired, [])

    def test_risky_routine_skipped_without_confirm(self):
        self._add_due("every day at 6 am, buy more bits")
        fired = routines.run_due(now=datetime(2026, 12, 25, 12, 0),
                                  say=self.said.append, run_command=self.ran.append)
        self.assertEqual(len(fired), 1)
        self.assertEqual(self.ran, [])
        self.assertTrue(any("needs your approval" in line for line in self.said))
        self.assertEqual(routines.list_routines()[0]["last_status"], "skipped_needs_approval")

    def test_risky_routine_runs_with_approval(self):
        self._add_due("every day at 6 am, buy more bits")
        fired = routines.run_due(now=datetime(2026, 12, 25, 12, 0),
                                  say=self.said.append, run_command=self.ran.append,
                                  confirm=lambda question: True)
        self.assertEqual(len(fired), 1)
        self.assertEqual(self.ran, ["buy more bits"])

    def test_add_list_delete_by_voice_tool(self):
        reply = routines.routine(action="add",
                                 text="every Friday at 8 pm, post the clip")
        self.assertIn("Routine", reply)
        self.assertIn("every Friday at 8:00 PM", reply)
        listed = routines.routine(action="list")
        self.assertIn("post the clip", listed)
        rid = routines.list_routines()[0]["id"]
        deleted = routines.routine(action="delete", id=rid)
        self.assertIn("Deleted routine", deleted)
        self.assertEqual(routines.list_routines(), [])


if __name__ == "__main__":
    unittest.main()
