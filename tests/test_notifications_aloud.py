"""Notifications read aloud: queue rules, spoken forms and voice replies.

Everything runs on fakes: a list stands in for Jarvis's voice, a lambda
for the microphone, a dict for the phone bridge. No microphone, no
phone, no network, no cost.
"""
import datetime
import json
import os
import tempfile
import unittest

import notifications_aloud as na


def make_centre(clock, spoken, heard_replies=None, send_result=None, **settings_over):
    settings = json.loads(json.dumps(na.DEFAULT_SETTINGS))
    settings["enabled"] = True
    settings["cooldown_seconds"] = 0
    settings.update(settings_over)

    def fake_listen():
        return heard_replies if heard_replies is not None else "see you at six"

    def fake_send(item, text):
        return send_result if send_result is not None else {"ok": True}

    return na.NotificationCentre(
        speak=spoken.append, listen=fake_listen, send_reply=fake_send,
        now_fn=lambda: clock[0], settings=settings)


MESSAGE = {"app": "com.whatsapp", "app_name": "WhatsApp", "kind": "message",
           "sender": "Aaron", "title": "Aaron", "text": "Running ten minutes late",
           "key": "0|com.whatsapp|1"}
ALERT = {"app": "com.weather", "app_name": "Weather", "kind": "notification",
         "title": "Rain warning", "text": "Heavy rain from 3pm", "key": "0|com.weather|7"}


class IntakeRulesTests(unittest.TestCase):
    def setUp(self):
        self.clock = [1000.0]
        self.spoken = []

    def test_off_by_default_and_drops_everything(self):
        centre = na.NotificationCentre(speak=self.spoken.append,
                                       now_fn=lambda: self.clock[0])
        self.assertFalse(centre.settings["enabled"])
        result = centre.ingest(dict(MESSAGE))
        self.assertFalse(result["stored"])
        self.assertEqual(centre.pending(), [])
        self.assertEqual(self.spoken, [])

    def test_message_is_spoken_on_arrival_when_on(self):
        centre = make_centre(self.clock, self.spoken)
        result = centre.ingest(dict(MESSAGE))
        self.assertTrue(result["stored"])
        self.assertTrue(result["announced"])
        self.assertEqual(len(self.spoken), 1)
        self.assertIn("Message from Aaron in WhatsApp", self.spoken[0])
        self.assertIn("Running ten minutes late", self.spoken[0])
        self.assertEqual(centre.pending(), [])  # already heard

    def test_muted_app_queues_silently(self):
        centre = make_centre(self.clock, self.spoken, apps={"WhatsApp": False})
        result = centre.ingest(dict(MESSAGE))
        self.assertTrue(result["stored"])
        self.assertFalse(result["announced"])
        self.assertEqual(self.spoken, [])
        self.assertEqual(len(centre.pending()), 1)

    def test_duplicate_counts_instead_of_repeating(self):
        centre = make_centre(self.clock, self.spoken)
        centre.ingest(dict(MESSAGE))
        self.clock[0] += 30  # inside the 120s dedupe window
        result = centre.ingest(dict(MESSAGE))
        self.assertTrue(result["duplicate"])
        self.assertEqual(len(self.spoken), 1)
        self.clock[0] += 300  # outside the window: a fresh copy is kept
        centre.ingest(dict(MESSAGE))
        self.assertEqual(len(centre._items), 2)
        self.assertEqual(centre._items[-1]["count"], 1)

    def test_cooldown_keeps_second_arrival_quiet(self):
        centre = make_centre(self.clock, self.spoken, cooldown_seconds=60)
        centre.ingest(dict(MESSAGE))
        result = centre.ingest(dict(ALERT))
        self.assertFalse(result["announced"])
        self.assertEqual(len(centre.pending()), 1)

    def test_quiet_hours_queue_silently(self):
        now = datetime.datetime.now()
        start = (now - datetime.timedelta(hours=1)).strftime("%H:%M")
        end = (now + datetime.timedelta(hours=1)).strftime("%H:%M")
        centre = make_centre(self.clock, self.spoken,
                             quiet_start=start, quiet_end=end)
        result = centre.ingest(dict(ALERT))
        self.assertTrue(result["stored"])
        self.assertFalse(result["announced"])
        self.assertEqual(len(centre.pending()), 1)

    def test_empty_notification_rejected(self):
        centre = make_centre(self.clock, self.spoken)
        result = centre.ingest({"app": "x", "title": "", "text": ""})
        self.assertFalse(result["stored"])

    def test_android_millisecond_times_normalised(self):
        centre = make_centre(self.clock, self.spoken)
        raw = dict(MESSAGE)
        raw["when"] = 1798574400000  # Android postTime: milliseconds
        centre.ingest(raw)
        self.assertLess(centre._items[0]["when"], 1e12)


class QuietHoursTests(unittest.TestCase):
    def test_wrapping_window(self):
        s = {"quiet_start": "22:00", "quiet_end": "07:00"}
        self.assertTrue(na.in_quiet_hours(s, datetime.datetime(2026, 1, 1, 23, 30)))
        self.assertTrue(na.in_quiet_hours(s, datetime.datetime(2026, 1, 1, 3, 0)))
        self.assertFalse(na.in_quiet_hours(s, datetime.datetime(2026, 1, 1, 12, 0)))

    def test_no_window_means_never_quiet(self):
        s = {"quiet_start": "", "quiet_end": ""}
        self.assertFalse(na.in_quiet_hours(s, datetime.datetime(2026, 1, 1, 3, 0)))


class ReadingTests(unittest.TestCase):
    def setUp(self):
        self.clock = [1000.0]
        self.spoken = []
        self.centre = make_centre(self.clock, self.spoken,
                                  apps={"WhatsApp": False, "Weather": False})
        self.centre.ingest(dict(MESSAGE))
        self.centre.ingest(dict(ALERT))

    def test_read_pending_speaks_all_and_marks_heard(self):
        text = self.centre.read_pending()
        self.assertIn("2 new notifications", text)
        self.assertIn("Aaron", text)
        self.assertIn("Rain warning", text)
        self.assertEqual(self.spoken[-1], text)
        self.assertEqual(self.centre.pending(), [])
        self.assertIn("No new notifications", self.centre.read_pending())

    def test_read_pending_filters_by_app(self):
        text = self.centre.read_pending(app="weather")
        self.assertIn("Rain warning", text)
        self.assertNotIn("Aaron", text)
        self.assertEqual(len(self.centre.pending()), 1)


class ReplyTests(unittest.TestCase):
    def setUp(self):
        self.clock = [1000.0]
        self.spoken = []

    def test_reply_sent_when_phone_accepts(self):
        centre = make_centre(self.clock, self.spoken)
        centre.ingest(dict(MESSAGE))
        out = centre.reply_by_voice()
        self.assertIn("Reply sent to Aaron", out)
        self.assertIn("see you at six", out)

    def test_reply_failure_is_honest_and_keeps_the_text(self):
        centre = make_centre(self.clock, self.spoken,
                             send_result={"error": "The phone did not answer in time."})
        centre.ingest(dict(MESSAGE))
        out = centre.reply_by_voice()
        self.assertIn("could not deliver", out)
        self.assertIn("see you at six", out)
        self.assertEqual(centre._items[-1]["reply_text"], "see you at six")

    def test_reply_with_nothing_heard_sends_nothing(self):
        sent = []
        centre = make_centre(self.clock, self.spoken, heard_replies="",
                             send_result=None)
        centre._send_reply = lambda item, text: sent.append(text) or {"ok": True}
        centre.ingest(dict(MESSAGE))
        out = centre.reply_by_voice()
        self.assertIn("did not catch a reply", out)
        self.assertEqual(sent, [])

    def test_reply_with_empty_queue(self):
        centre = make_centre(self.clock, self.spoken)
        self.assertIn("No notification to reply to", centre.reply_by_voice())


class SettingsAndToolsTests(unittest.TestCase):
    def test_settings_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "notifications.json")
            settings = na.load_settings(path)
            self.assertFalse(settings["enabled"])
            settings["enabled"] = True
            settings["apps"] = {"WhatsApp": False}
            na.save_settings(settings, path)
            again = na.load_settings(path)
            self.assertTrue(again["enabled"])
            self.assertEqual(again["apps"], {"WhatsApp": False})

    def test_tools_exposed(self):
        self.assertEqual(set(na.TOOLS), {"notifications_status", "notifications_mode",
                                         "read_notifications", "reply_by_voice"})

    def test_spoken_form_message_and_count(self):
        item = dict(MESSAGE)
        item["count"] = 3
        form = na.spoken_form(item)
        self.assertTrue(form.startswith("Message from Aaron"))
        self.assertIn("(arrived 3 times)", form)


if __name__ == "__main__":
    unittest.main()
