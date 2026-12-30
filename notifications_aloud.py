"""Notifications read aloud: Jarvis speaks Solo's notifications and
messages, and takes replies by voice.

How a notification gets here: the Jarvis phone app watches the phone's
notifications (an Android NotificationListenerService, JarvisNotification-
Listener.java) and posts each one to this PC over the home Wi-Fi
(POST /api/phone/notifications in server.py, token-checked like the rest
of the phone bridge). This module is the PC-side brain: it queues what
arrives, decides what may be spoken, speaks it through Jarvis's existing
free local voice (voice.speak — Piper first, then the computer's own
voices), and handles replies.

Rules Solo controls (settings in ~/.jarvis/notifications.json, env
override JARVIS_NOTIFICATIONS):

  * OFF by default. Nothing is stored or spoken until she turns it on.
    While it is off, anything the phone posts is dropped, not kept.
  * Per-app switches: an app she mutes is queued silently, never spoken
    on arrival. Apps she has not mentioned follow the master switch.
  * Quiet hours: inside the window, notifications queue silently and
    wait until she asks (or the window ends — they are NOT blasted out
    all at once afterwards).
  * Duplicates: the same app + title + text arriving again inside the
    dedupe window bumps a counter instead of being spoken twice.

Voice replies: reply_by_voice listens on the PC microphone through
voice.listen, which already routes to the free local backends (Vosk,
then faster-whisper, then Windows Speech). The reply text is then handed
to the phone bridge as a "notification_reply" command for the phone app
to deliver into the conversation's reply action. HONEST LIMIT: the
current phone app build does not implement that command yet — it does
not know how to press a notification's Reply button — so today the
reply is captured faithfully and the tool reports, in plain words, that
the phone could not deliver it. Nothing pretends otherwise, and the
captured text is kept on the notification so nothing is lost.

Free and local by construction: no service, no API key, no cost.
Original implementation.
"""
import json
import os
import threading
import time
from pathlib import Path

_LOCK = threading.RLock()

# ------------------------------------------------------------------ settings

DEFAULT_SETTINGS = {
    "enabled": False,          # master switch — OFF until Solo turns it on
    "apps": {},                # app name/package -> bool (spoken on arrival)
    "quiet_start": "",         # "22:00" — empty means no quiet hours
    "quiet_end": "",           # "07:00"
    "dedupe_seconds": 120,     # identical repeat inside this window is one announcement
    "cooldown_seconds": 5,     # minimum gap between spoken announcements
    "max_queue": 50,           # oldest unheard items fall off beyond this
    "include_body": True,      # speak the body text, not just the title
}


def settings_path():
    override = (os.environ.get("JARVIS_NOTIFICATIONS") or "").strip()
    if override:
        return override
    return str(Path.home() / ".jarvis" / "notifications.json")


def load_settings(path=None):
    settings = json.loads(json.dumps(DEFAULT_SETTINGS))
    try:
        with open(path or settings_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            for key in DEFAULT_SETTINGS:
                if key in data:
                    settings[key] = data[key]
    except (OSError, ValueError):
        pass
    if not isinstance(settings["apps"], dict):
        settings["apps"] = {}
    return settings


def save_settings(settings, path=None):
    with _LOCK:
        target = path or settings_path()
        folder = os.path.dirname(target)
        if folder:
            os.makedirs(folder, exist_ok=True)
        tmp = target + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2)
        os.replace(tmp, target)


# ------------------------------------------------------------------- helpers

def _parse_hhmm(text):
    try:
        hh, mm = str(text).strip().split(":")
        hh, mm = int(hh), int(mm)
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            return hh * 60 + mm
    except (ValueError, AttributeError):
        pass
    return None


def in_quiet_hours(settings, when=None):
    """True when `when` (a local datetime) falls inside the quiet window."""
    start = _parse_hhmm(settings.get("quiet_start", ""))
    end = _parse_hhmm(settings.get("quiet_end", ""))
    if start is None or end is None or start == end:
        return False
    import datetime
    moment = when or datetime.datetime.now()
    now = moment.hour * 60 + moment.minute
    if start < end:
        return start <= now < end
    return now >= start or now < end  # window wraps past midnight


def spoken_form(item, include_body=True):
    """How one notification sounds when Jarvis reads it aloud."""
    app = item.get("app_name") or item.get("app") or "an app"
    title = (item.get("title") or "").strip()
    text = (item.get("text") or "").strip()
    sender = (item.get("sender") or "").strip()
    count = int(item.get("count") or 1)
    if item.get("kind") == "message" and sender:
        head = f"Message from {sender}"
        if app:
            head += f" in {app}"
        body = text or title
    else:
        head = f"{app}: {title}" if title else app
        body = text if title else ""
    out = head
    if include_body and body and body != title:
        out += f". {body}"
    if count > 1:
        out += f" (arrived {count} times)"
    return out.strip()


# -------------------------------------------------------------------- centre

class NotificationCentre:
    """The queue + rules engine. speak/listen/send/now are injectable so
    tests run with fakes — no microphone, no phone, no network."""

    def __init__(self, speak=None, listen=None, send_reply=None, now_fn=None,
                 settings=None, path=None):
        self._speak = speak or self._default_speak
        self._listen = listen or self._default_listen
        self._send_reply = send_reply or self._default_send_reply
        self._now = now_fn or time.time
        self._path = path
        self.settings = settings if settings is not None else load_settings(path)
        self._items = []            # oldest first
        self._next_id = 1
        self._last_spoke_at = 0.0

    # -- defaults wired to Jarvis's real voice/phone stacks

    @staticmethod
    def _default_speak(text):
        import voice
        voice.speak(text)

    @staticmethod
    def _default_listen():
        import voice
        return voice.listen(timeout=10, phrase_limit=20)

    @staticmethod
    def _default_send_reply(item, text):
        import phone
        return phone.send("notification_reply", wait=10,
                          key=item.get("key", ""), app=item.get("app", ""),
                          text=text)

    # -- intake

    def ingest(self, raw):
        """Take one notification dict from any source (phone POST, tests).

        Returns a result dict: stored/announced flags and why not, so the
        caller (and Solo) can see exactly what happened to it.
        """
        if not isinstance(raw, dict):
            return {"stored": False, "announced": False, "reason": "not a notification"}
        item = {
            "app": str(raw.get("app") or raw.get("package") or "").strip(),
            "app_name": str(raw.get("app_name") or raw.get("appName") or "").strip(),
            "title": str(raw.get("title") or "").strip(),
            "text": str(raw.get("text") or raw.get("body") or "").strip(),
            "sender": str(raw.get("sender") or "").strip(),
            "kind": "message" if str(raw.get("kind") or "").lower() == "message" else "notification",
            "key": str(raw.get("key") or "").strip(),
            "when": float(raw.get("when") or self._now()),
        }
        if item["when"] > 1e12:  # Android post times arrive in milliseconds
            item["when"] = item["when"] / 1000.0
        if not (item["title"] or item["text"]):
            return {"stored": False, "announced": False, "reason": "empty notification"}
        if not self.settings.get("enabled"):
            return {"stored": False, "announced": False,
                    "reason": "notifications read-aloud is off; dropped, not kept"}
        with _LOCK:
            # Duplicate? Same app+title+text inside the dedupe window.
            window = float(self.settings.get("dedupe_seconds") or 0)
            for old in reversed(self._items):
                if (old["app"], old["title"], old["text"]) == (item["app"], item["title"], item["text"]) \
                        and self._now() - old["when"] <= window:
                    old["count"] = int(old.get("count") or 1) + 1
                    old["when"] = item["when"]
                    return {"stored": True, "announced": False, "duplicate": True,
                            "id": old["id"], "reason": "same as one just received; counted, not repeated"}
            item["id"] = self._next_id
            self._next_id += 1
            item["count"] = 1
            item["heard"] = False
            item["reply_text"] = ""
            self._items.append(item)
            limit = int(self.settings.get("max_queue") or 50)
            while len(self._items) > limit:
                self._items.pop(0)
        announced = self._maybe_announce(item)
        return {"stored": True, "announced": announced, "id": item["id"],
                "reason": "spoken on arrival" if announced else "queued silently"}

    def _app_allowed(self, item):
        apps = self.settings.get("apps") or {}
        for key in (item.get("app_name"), item.get("app")):
            if key and key in apps:
                return bool(apps[key])
        return True

    def _maybe_announce(self, item):
        if item.get("heard"):
            return False
        if not self._app_allowed(item):
            return False
        import datetime
        if in_quiet_hours(self.settings, datetime.datetime.now()):
            return False
        cooldown = float(self.settings.get("cooldown_seconds") or 0)
        if self._now() - self._last_spoke_at < cooldown:
            return False
        self._speak(spoken_form(item, bool(self.settings.get("include_body", True))))
        item["heard"] = True
        self._last_spoke_at = self._now()
        return True

    # -- reading

    def pending(self, app=""):
        """Unheard items, oldest first, optionally for one app only."""
        wanted = str(app or "").strip().lower()
        with _LOCK:
            items = [dict(it) for it in self._items if not it.get("heard")]
        if wanted:
            items = [it for it in items
                     if wanted in (it.get("app_name") or "").lower()
                     or wanted in (it.get("app") or "").lower()]
        return items

    def read_pending(self, limit=10, app=""):
        """Speak the waiting notifications and mark them heard.

        Returns the same words as text so the brain can show them too.
        """
        items = self.pending(app)[:max(1, int(limit or 10))]
        if not items:
            return "No new notifications waiting."
        lines = []
        if len(items) == 1:
            lines.append("One new notification.")
        else:
            lines.append(f"{len(items)} new notifications.")
        by_id = {it["id"]: it for it in self._items}
        for it in items:
            lines.append(spoken_form(it, bool(self.settings.get("include_body", True))))
            if it["id"] in by_id:
                by_id[it["id"]]["heard"] = True
        text = " ".join(lines)
        self._speak(text)
        self._last_spoke_at = self._now()
        return text

    # -- replies

    def find_reply_target(self, notification_id=""):
        """The notification a voice reply should go to: by id, else the
        most recent message, else the most recent item of any kind."""
        with _LOCK:
            items = list(self._items)
        if notification_id:
            for it in reversed(items):
                if str(it["id"]) == str(notification_id) or it.get("key") == str(notification_id):
                    return it
            return None
        for it in reversed(items):
            if it.get("kind") == "message":
                return it
        return items[-1] if items else None

    def reply_by_voice(self, notification_id=""):
        """Hear a reply and deliver it to the notification's conversation.

        Returns plain words about exactly what happened — including when
        the phone could not deliver the reply (see module docstring).
        """
        item = self.find_reply_target(notification_id)
        if item is None:
            return ("No notification to reply to yet. When a message comes "
                    "in and I have read it to you, say 'reply by voice' and "
                    "I will listen for your answer.")
        who = item.get("sender") or item.get("app_name") or item.get("app") or "that notification"
        heard = (self._listen() or "").strip()
        if not heard:
            return (f"I listened but did not catch a reply for {who}. "
                    "Nothing was sent. Try again and speak after the tone.")
        item["reply_text"] = heard
        result = self._send_reply(item, heard)
        if isinstance(result, dict) and result.get("error"):
            return (f"I heard your reply to {who}: \"{heard}\". "
                    f"But the phone could not deliver it: {result['error']} "
                    "The current phone app build cannot press a notification's "
                    "Reply button yet, so the reply is saved here with the "
                    "notification and nothing was sent on the phone.")
        if isinstance(result, dict) and result.get("ok"):
            return f"Reply sent to {who}: \"{heard}\""
        return (f"I heard your reply to {who}: \"{heard}\". The phone's "
                f"answer was unclear ({result!r}), so I cannot promise it "
                "was delivered. The reply is saved here with the notification.")


# ------------------------------------------------------------- module state

_CENTRE = None


def get_centre():
    global _CENTRE
    if _CENTRE is None:
        _CENTRE = NotificationCentre()
    return _CENTRE


def ingest_phone_notification(raw):
    """Entry point for server.py's POST /api/phone/notifications."""
    return get_centre().ingest(raw)


# --------------------------------------------------------------------- tools

def notifications_status():
    """Hear whether notification read-aloud is on or off, which apps are muted, the quiet hours, and how many notifications are waiting to be read."""
    centre = get_centre()
    s = centre.settings
    state = "ON" if s.get("enabled") else "OFF"
    parts = [f"Notification read-aloud is {state}."]
    muted = [name for name, on in (s.get("apps") or {}).items() if not on]
    spoken = [name for name, on in (s.get("apps") or {}).items() if on]
    if spoken:
        parts.append("Spoken on arrival: " + ", ".join(sorted(spoken)) + ".")
    if muted:
        parts.append("Muted (queued silently): " + ", ".join(sorted(muted)) + ".")
    if not spoken and not muted:
        parts.append("No per-app choices set; every app follows the master switch.")
    if s.get("quiet_start") and s.get("quiet_end"):
        parts.append(f"Quiet hours: {s['quiet_start']} to {s['quiet_end']} — "
                     "notifications queue silently then.")
    else:
        parts.append("No quiet hours set.")
    waiting = len(centre.pending())
    parts.append(f"{waiting} notification(s) waiting to be read." if waiting
                 else "Nothing waiting to be read.")
    if not s.get("enabled"):
        parts.append("While it is off, notifications the phone sends are "
                     "dropped, not stored. Turn it on with notifications_mode.")
    return " ".join(parts)


def notifications_mode(mode="", app="", quiet_start="", quiet_end=""):
    """Turn notification read-aloud on or off, mute or unmute one app, or set quiet hours. mode: 'on'/'off' for the master switch; with an app name, 'mute'/'speak' chooses whether that app is spoken on arrival. quiet_start/quiet_end like '22:00' and '07:00' set quiet hours; 'none' clears them."""
    centre = get_centre()
    s = centre.settings
    wanted = str(mode or "").strip().lower()
    app_name = str(app or "").strip()
    changed = []
    if str(quiet_start or "").strip().lower() == "none" or str(quiet_end or "").strip().lower() == "none":
        s["quiet_start"] = ""
        s["quiet_end"] = ""
        changed.append("quiet hours cleared")
    elif quiet_start or quiet_end:
        qs = str(quiet_start or s.get("quiet_start") or "").strip()
        qe = str(quiet_end or s.get("quiet_end") or "").strip()
        if _parse_hhmm(qs) is None or _parse_hhmm(qe) is None:
            return "Quiet hours need times like 22:00 and 07:00. Nothing was changed."
        s["quiet_start"], s["quiet_end"] = qs, qe
        changed.append(f"quiet hours set to {qs}–{qe}")
    if app_name and wanted in ("mute", "muted", "off", "silent", "queue"):
        apps = dict(s.get("apps") or {})
        apps[app_name] = False
        s["apps"] = apps
        changed.append(f"{app_name} will queue silently")
    elif app_name and wanted in ("speak", "unmute", "on", "aloud"):
        apps = dict(s.get("apps") or {})
        apps[app_name] = True
        s["apps"] = apps
        changed.append(f"{app_name} will be spoken on arrival")
    elif wanted in ("on", "true", "yes", "enable", "enabled"):
        s["enabled"] = True
        changed.append("notification read-aloud is ON")
    elif wanted in ("off", "false", "no", "disable", "disabled"):
        s["enabled"] = False
        changed.append("notification read-aloud is OFF — the phone's notifications will be dropped, not stored")
    elif wanted:
        return ("notifications_mode takes 'on' or 'off', or an app name with "
                "'mute' or 'speak'. Nothing was changed.")
    if changed:
        centre.settings = s
        save_settings(s, centre._path)
        return "Done: " + "; ".join(changed) + "."
    return notifications_status()


def read_notifications(app="", limit=10):
    """Read waiting notifications and messages aloud through Jarvis's voice. Optionally name one app to hear only its notifications. Marks what it reads as heard."""
    centre = get_centre()
    if not centre.settings.get("enabled"):
        return ("Notification read-aloud is off, so nothing has been kept. "
                "Turn it on with notifications_mode and new notifications "
                "will queue here to be read aloud.")
    return centre.read_pending(limit=limit, app=app)


def reply_by_voice(notification_id=""):
    """Reply to the latest message (or the notification with this id) by voice: Jarvis listens on the microphone, then sends what you said to the phone to deliver as the reply. If the phone cannot deliver it yet, you are told plainly and the reply text is kept."""
    centre = get_centre()
    if not centre.settings.get("enabled"):
        return ("Notification read-aloud is off, so there is nothing to "
                "reply to. Turn it on with notifications_mode first.")
    return centre.reply_by_voice(notification_id)


TOOLS = {
    "notifications_status": notifications_status,
    "notifications_mode": notifications_mode,
    "read_notifications": read_notifications,
    "reply_by_voice": reply_by_voice,
}
