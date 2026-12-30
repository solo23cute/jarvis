"""Household sound alerts: Jarvis listens for important sounds at home
and says them out loud — doorbell, smoke alarm, knocking, crying, barking.

Original implementation, free and on-device only: no audio ever leaves the
computer, no service, no account, no API key. Classification is a small
rule-based listener over simple audio features (loudness, dominant pitch,
tonality, burst pattern). It is deliberately honest about its limits: it
recognises clear, typical examples of each sound and otherwise reports a
generic "loud sound". It is a helpful extra pair of ears, never a safety
device — a real smoke alarm's own job is unchanged.

Listening is OFF until Solo turns it on (tool: sound_alert_listen).
Settings live in ~/.jarvis/sound_alerts.json (env override:
JARVIS_SOUND_ALERTS_SETTINGS).
"""
import json
import math
import os
import struct
import threading
import time
from collections import deque
from pathlib import Path

SETTINGS_PATH = Path(os.environ.get(
    "JARVIS_SOUND_ALERTS_SETTINGS", Path.home() / ".jarvis" / "sound_alerts.json"))

SAMPLE_RATE = 16000
WINDOW_SECONDS = 0.25
WINDOW_SAMPLES = int(SAMPLE_RATE * WINDOW_SECONDS)

CATEGORIES = ("smoke_alarm", "doorbell", "knocking", "crying", "barking", "loud_sound")

ALERT_LINES = {
    "smoke_alarm": "That sounds like a smoke alarm. Please check it right away.",
    "doorbell": "I heard the doorbell.",
    "knocking": "I heard knocking at the door.",
    "crying": "I hear crying — it sounds like a baby crying.",
    "barking": "I hear a dog barking.",
    "loud_sound": "I heard a loud sound.",
}

# Priority when several readings compete: safety first.
_PRIORITY = {"smoke_alarm": 0, "doorbell": 1, "knocking": 2,
             "crying": 3, "barking": 4, "loud_sound": 5}

DEFAULT_SETTINGS = {
    "enabled": False,
    "categories": {name: True for name in CATEGORIES},
    "cooldown_seconds": 60,
    "smoke_alarm_cooldown_seconds": 30,
    "quiet_start": "",   # "HH:MM" local time; empty = no quiet hours
    "quiet_end": "",
}


# --------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------

def load_settings(path=SETTINGS_PATH):
    settings = json.loads(json.dumps(DEFAULT_SETTINGS))
    try:
        saved = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    if isinstance(saved, dict):
        for key, value in saved.items():
            if key == "categories" and isinstance(value, dict):
                settings["categories"].update(
                    {k: bool(v) for k, v in value.items() if k in CATEGORIES})
            elif key in settings:
                settings[key] = value
    return settings


def save_settings(settings, path=SETTINGS_PATH):
    try:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(settings, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass
    return settings


# --------------------------------------------------------------------------
# Audio features (pure stdlib; samples are ints in -32768..32767)
# --------------------------------------------------------------------------

_FREQ_GRID = list(range(150, 4200, 50))


def _goertzel(samples, sample_rate, freq):
    """Relative magnitude of one frequency in a window of float samples."""
    n = len(samples)
    if n == 0:
        return 0.0
    k = 2.0 * math.cos(2.0 * math.pi * freq / sample_rate)
    s_prev = s_prev2 = 0.0
    for x in samples:
        s = x + k * s_prev - s_prev2
        s_prev2 = s_prev
        s_prev = s
    power = s_prev2 * s_prev2 + s_prev * s_prev - k * s_prev * s_prev2
    return math.sqrt(max(power, 0.0)) / n


def window_features(samples, sample_rate=SAMPLE_RATE):
    """One short window -> loudness, pitch, tonality, harshness."""
    n = len(samples)
    if n == 0:
        return {"rms": 0.0, "peak": 0.0, "zcr": 0.0,
                "dominant_freq": 0.0, "tonality": 0.0,
                "sub_rms": [0.0, 0.0, 0.0, 0.0]}
    xs = [s / 32768.0 for s in samples]
    rms = math.sqrt(sum(x * x for x in xs) / n)
    peak = max(abs(x) for x in xs)
    # Loudness in 4 sub-blocks, so bursts shorter than a whole window
    # (knocks, barks, alarm beeps) still show their true shape.
    sub = max(1, n // 4)
    sub_rms = [math.sqrt(sum(x * x for x in xs[i * sub:(i + 1) * sub])
                         / max(1, len(xs[i * sub:(i + 1) * sub])))
               for i in range(4)]
    crossings = sum(1 for a, b in zip(xs, xs[1:]) if (a < 0) != (b < 0))
    zcr = crossings / n
    mags = [(f, _goertzel(xs, sample_rate, f)) for f in _FREQ_GRID]
    total = sum(m for _, m in mags) or 1e-9
    dom_freq, dom_mag = max(mags, key=lambda item: item[1])
    idx = _FREQ_GRID.index(dom_freq)
    neighbourhood = sum(m for f, m in mags if abs(_FREQ_GRID.index(f) - idx) <= 1)
    return {"rms": rms, "peak": peak, "zcr": zcr,
            "dominant_freq": float(dom_freq),
            "tonality": neighbourhood / total,
            "sub_rms": sub_rms}


# --------------------------------------------------------------------------
# Event classification
# --------------------------------------------------------------------------

SUB_BLOCKS = 4
SUB_SECONDS = WINDOW_SECONDS / SUB_BLOCKS


def _burst_seconds(windows):
    """Lengths (seconds) of the loud bursts inside one event.

    Measured on sub-blocks when they are available, so a 0.3 s gap between
    barks still splits them into separate bursts; falls back to whole
    windows for hand-built window dicts.
    """
    if any("sub_rms" in w for w in windows):
        loud = []
        for w in windows:
            threshold = w.get("threshold")
            if "sub_rms" in w and threshold is not None:
                loud.extend(sr > threshold for sr in w["sub_rms"])
            else:
                loud.extend([bool(w["loud"])] * SUB_BLOCKS)
        unit = SUB_SECONDS
    else:
        loud = [bool(w["loud"]) for w in windows]
        unit = WINDOW_SECONDS
    runs = []
    run = 0
    for flag in loud:
        if flag:
            run += 1
        elif run:
            runs.append(run * unit)
            run = 0
    if run:
        runs.append(run * unit)
    return runs


def classify_event(windows):
    """Classify one closed event (list of window dicts with features + 'loud').

    Returns (category, facts) — category is one of CATEGORIES.
    Rules are original, tuned for clear typical examples; anything unclear
    that was still loud comes back as 'loud_sound'.
    """
    loud = [w for w in windows if w["loud"]]
    if not loud:
        return "loud_sound", {}
    burst_seconds = _burst_seconds(windows)
    runs = [None] * len(burst_seconds)  # only the count is used below
    duration = len(windows) * WINDOW_SECONDS
    freqs = [w["dominant_freq"] for w in loud]
    med_freq = sorted(freqs)[len(freqs) // 2]
    tonality = sum(w["tonality"] for w in loud) / len(loud)
    zcr = sum(w["zcr"] for w in loud) / len(loud)
    distinct_freqs = len({round(f / 100.0) for f in freqs})
    freq_span = (max(freqs) - min(freqs)) if freqs else 0.0
    facts = {"duration_s": round(duration, 2), "bursts": len(runs),
             "median_freq": med_freq, "tonality": round(tonality, 3),
             "burst_seconds": [round(b, 2) for b in burst_seconds]}

    # Smoke alarm: high, pure, steady tone — beeping or continuous.
    if tonality >= 0.45 and med_freq >= 2400 and freq_span <= 400:
        return "smoke_alarm", facts
    # Doorbell: one or two stable mid tones, short total event.
    if (tonality >= 0.45 and 450 <= med_freq <= 1600 and distinct_freqs <= 3
            and duration <= 3.5 and len(runs) <= 3):
        return "doorbell", facts
    # Knocking: several very short, low, dull thumps.
    if (len(runs) >= 2 and all(b <= WINDOW_SECONDS + 0.01 for b in burst_seconds)
            and med_freq <= 450 and tonality < 0.6):
        return "knocking", facts
    # Crying: longer wails whose pitch wanders up and down.
    if (any(b >= 0.5 for b in burst_seconds) and freq_span >= 250
            and 300 <= med_freq <= 2200 and tonality >= 0.3):
        return "crying", facts
    # Barking: repeated short, harsh, low-mid bursts that are not tonal.
    if (len(runs) >= 2 and all(b <= 0.75 for b in burst_seconds)
            and tonality < 0.45 and 200 <= med_freq <= 1400 and zcr >= 0.04):
        return "barking", facts
    return "loud_sound", facts


# --------------------------------------------------------------------------
# Monitor
# --------------------------------------------------------------------------

class SoundAlertMonitor:
    """Groups windows into events, classifies them, speaks the alerts.

    source: callable returning the next window (list of int samples) or
    None when no audio is available right now. speak: callable(text).
    now_fn / hour_fn are injectable for tests.
    """

    def __init__(self, source=None, speak=None, settings=None,
                 now_fn=time.time, settings_path=SETTINGS_PATH):
        self.source = source
        self._speak = speak
        self.settings = settings if settings is not None else load_settings(settings_path)
        self.settings_path = settings_path
        self.now_fn = now_fn
        self.events = deque(maxlen=50)
        self._last_alert = {}
        self._noise_floor = 0.01
        self._open = []          # windows of the event currently open
        self._gap = 0            # quiet windows since the last loud one
        self._thread = None
        self._running = False
        self._lock = threading.Lock()

    # -- speech ------------------------------------------------------------
    def _say(self, text):
        if self._speak is not None:
            self._speak(text)
            return
        try:
            import voice
            voice.speak(text)
        except Exception:
            print(f"Jarvis sound alert: {text}")

    # -- settings helpers ----------------------------------------------------
    def _in_quiet_hours(self, when=None):
        start, end = self.settings.get("quiet_start", ""), self.settings.get("quiet_end", "")
        if not start or not end:
            return False
        moment = time.localtime(when if when is not None else self.now_fn())
        current = moment.tm_hour * 60 + moment.tm_min

        def parse(text):
            try:
                h, m = str(text).split(":")
                return int(h) * 60 + int(m)
            except (ValueError, TypeError):
                return None

        s, e = parse(start), parse(end)
        if s is None or e is None:
            return False
        if s <= e:
            return s <= current < e
        return current >= s or current < e

    def _cooldown_for(self, category):
        if category == "smoke_alarm":
            return float(self.settings.get("smoke_alarm_cooldown_seconds", 30))
        return float(self.settings.get("cooldown_seconds", 60))

    # -- window intake -------------------------------------------------------
    def process_window(self, samples):
        """Feed one window of samples. Returns a finished event dict or None."""
        feats = window_features(samples)
        loud_threshold = max(0.03, self._noise_floor * 3.5)
        feats["loud"] = feats["rms"] > loud_threshold
        feats["threshold"] = loud_threshold
        if not feats["loud"]:
            self._noise_floor = max(0.004, self._noise_floor * 0.95 + feats["rms"] * 0.05)
        finished = None
        with self._lock:
            if feats["loud"]:
                self._open.append(feats)
                self._gap = 0
            elif self._open:
                self._gap += 1
                self._open.append(feats)
                if self._gap >= 5:  # ~1.25 s of quiet closes the event
                    finished = self._close_event()
        return finished

    def flush(self):
        """Close any event still open (used when a source runs dry)."""
        with self._lock:
            if self._open:
                return self._close_event()
        return None

    def _close_event(self):
        windows, self._open, self._gap = self._open, [], 0
        # Trim trailing quiet windows kept only to measure the gap.
        while windows and not windows[-1]["loud"]:
            windows.pop()
        if not windows:
            return None
        category, facts = classify_event(windows)
        now = self.now_fn()
        event = {"time": now, "category": category, "facts": facts, "spoken": False}
        enabled = bool(self.settings.get("enabled", False))
        wanted = bool(self.settings.get("categories", {}).get(category, True))
        cooled = now - self._last_alert.get(category, -1e18) >= self._cooldown_for(category)
        quiet = self._in_quiet_hours(now) and category != "smoke_alarm"
        if enabled and wanted and cooled and not quiet:
            self._say(ALERT_LINES[category])
            event["spoken"] = True
            self._last_alert[category] = now
        self.events.append(event)
        return event

    # -- run loop --------------------------------------------------------------
    def run_once(self):
        """Pull one window from the source and process it."""
        if self.source is None:
            return None
        samples = self.source()
        if samples is None:
            return self.flush()
        return self.process_window(samples)

    def start(self):
        if self._thread and self._thread.is_alive():
            return False
        if self.source is None:
            self.source = microphone_source()
            if self.source is None:
                return False
        self._running = True

        def loop():
            while self._running:
                try:
                    self.run_once()
                except Exception:
                    time.sleep(0.2)

        self._thread = threading.Thread(target=loop, daemon=True,
                                        name="jarvis-sound-alerts")
        self._thread.start()
        return True

    def stop(self):
        self._running = False
        return True


def microphone_source(sample_rate=SAMPLE_RATE):
    """A window source backed by the default microphone (PyAudio).

    Returns None when PyAudio or a microphone is unavailable, so the rest
    of Jarvis never breaks on machines without one.
    """
    try:
        import pyaudio
    except Exception:
        return None
    try:
        audio = pyaudio.PyAudio()
        stream = audio.open(format=pyaudio.paInt16, channels=1, rate=sample_rate,
                            input=True, frames_per_buffer=WINDOW_SAMPLES)
    except Exception:
        return None

    def next_window():
        try:
            raw = stream.read(WINDOW_SAMPLES, exception_on_overflow=False)
        except Exception:
            return None
        return list(struct.unpack(f"<{WINDOW_SAMPLES}h", raw))

    return next_window


# --------------------------------------------------------------------------
# Shared monitor + tools
# --------------------------------------------------------------------------

_monitor = None
_monitor_lock = threading.Lock()


def get_monitor():
    global _monitor
    with _monitor_lock:
        if _monitor is None:
            _monitor = SoundAlertMonitor()
        return _monitor


def sound_alert_status():
    """Household sound alerts: whether listening is on, and what was heard lately."""
    monitor = get_monitor()
    settings = monitor.settings
    mic = "available" if microphone_source is not None else "unknown"
    lines = [f"Household sound alerts are {'ON' if settings.get('enabled') else 'OFF'} "
             f"(turn them on with sound_alert_listen)."]
    lines.append(f"Categories on: {', '.join(k for k, v in settings.get('categories', {}).items() if v) or 'none'}.")
    if settings.get("quiet_start") and settings.get("quiet_end"):
        lines.append(f"Quiet hours: {settings['quiet_start']}–{settings['quiet_end']} "
                     "(only a smoke alarm speaks then).")
    recent = list(monitor.events)[-3:]
    if recent:
        lines.append("Most recent sounds heard:")
        for event in recent:
            stamp = time.strftime("%H:%M:%S", time.localtime(event["time"]))
            lines.append(f"- {stamp}: {event['category'].replace('_', ' ')}"
                         f"{' (spoken)' if event['spoken'] else ' (logged only)'}")
    else:
        lines.append("No sounds logged yet this session.")
    lines.append(f"Microphone helper present: {mic}.")
    return "\n".join(lines)


def sound_alert_listen(on=True):
    """Turn household sound listening on or off ('on'/'off'). Off by default."""
    if isinstance(on, str):
        on = on.strip().lower() in ("on", "true", "yes", "1", "start")
    monitor = get_monitor()
    monitor.settings["enabled"] = bool(on)
    save_settings(monitor.settings, monitor.settings_path)
    if on:
        started = monitor.start()
        if not started:
            return ("Sound alerts are set ON, but no microphone could be opened "
                    "on this computer, so listening has not started.")
        return ("Household sound alerts are ON. Jarvis will say out loud when it "
                "hears the doorbell, a smoke alarm, knocking, crying or barking. "
                "All listening stays on this computer.")
    monitor.stop()
    return "Household sound alerts are OFF. Jarvis is no longer listening."


def sound_alert_recent(count=5):
    """The most recent household sounds Jarvis heard (newest first)."""
    monitor = get_monitor()
    try:
        count = max(1, min(20, int(count)))
    except (TypeError, ValueError):
        count = 5
    events = list(monitor.events)[-count:]
    if not events:
        return "No household sounds logged yet this session."
    lines = []
    for event in reversed(events):
        stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(event["time"]))
        lines.append(f"- {stamp}: {event['category'].replace('_', ' ')}"
                     f"{' — spoken aloud' if event['spoken'] else ' — logged only'}")
    return "\n".join(lines)


TOOLS = {
    "sound_alert_status": sound_alert_status,
    "sound_alert_listen": sound_alert_listen,
    "sound_alert_recent": sound_alert_recent,
}
