"""Lady Bear's voiceprint — local speaker enrolment + matching.

Solo's ask (2027-01-02): Jarvis should know HER voice from other
voices in the room. This is the honest, free, local version:

* Enrolment: she reads a few short lines once (the PC app walks her
  through it, speaking the prompts). The clips never leave the PC.
* A "voiceprint" here is a small spectral profile: for each voiced
  frame of a clip, the energy in 20 log-spaced frequency bands
  (Goertzel filters, stdlib only — no model download, no account),
  averaged and normalised. A new clip's profile is compared with
  hers by cosine similarity.
* The result is a SCORE and a plain status ("sounds like Lady
  Bear" / "doesn't sound like Lady Bear"), never a fake certainty:
  this is a lightweight heuristic profile, not a biometric-grade
  speaker-verification model. It is good enough to tell her voice
  from a TV or a different speaker in normal conditions, and the
  threshold is deliberately strict so a wrong "that's her" is rarer
  than a wrong "that's not her".

Storage: one JSON file (default ~/.jarvis/voiceprint.json,
JARVIS_VOICEPRINT overrides) holding only the averaged band
profile, the sample count and the threshold — no audio is kept.
"""
import json
import math
import os
import struct
import wave
from io import BytesIO
from pathlib import Path

MATCH_THRESHOLD = 0.86
_BANDS = 20
_LOW_HZ = 120.0
_HIGH_HZ = 3600.0
_TARGET_RATE = 8000
_FRAME = 512          # samples per frame at the target rate (~64 ms)
_MIN_VOICED_FRAMES = 6


def _state_path():
    override = (os.environ.get("JARVIS_VOICEPRINT") or "").strip()
    if override:
        return Path(override)
    return Path.home() / ".jarvis" / "voiceprint.json"


def _band_freqs():
    ratio = (_HIGH_HZ / _LOW_HZ) ** (1.0 / (_BANDS - 1))
    return [_LOW_HZ * (ratio ** i) for i in range(_BANDS)]


def _read_wav_samples(wav_bytes):
    """(samples as floats in -1..1, sample rate) from PCM WAV bytes."""
    with wave.open(BytesIO(wav_bytes), "rb") as wf:
        channels = wf.getnchannels()
        width = wf.getsampwidth()
        rate = wf.getframerate()
        frames = wf.readframes(wf.getnframes())
    if width != 2:
        raise ValueError("expected 16-bit PCM WAV")
    count = len(frames) // 2
    ints = struct.unpack("<%dh" % count, frames[:count * 2])
    if channels > 1:
        ints = ints[::channels]
    return [v / 32768.0 for v in ints], rate


def _downsample(samples, rate):
    if rate == _TARGET_RATE:
        return samples
    factor = rate / float(_TARGET_RATE)
    if factor < 1:
        return samples
    out = []
    step = int(factor)
    for i in range(0, len(samples) - step + 1, step):
        out.append(sum(samples[i:i + step]) / step)
    return out


def _goertzel(samples, freq, rate):
    """Magnitude of one frequency in a frame (Goertzel's algorithm)."""
    n = len(samples)
    k = int(0.5 + (n * freq) / rate)
    w = 2.0 * math.pi * k / n
    coeff = 2.0 * math.cos(w)
    s0 = s1 = s2 = 0.0
    for v in samples:
        s0 = v + coeff * s1 - s2
        s2 = s1
        s1 = s0
    power = s1 * s1 + s2 * s2 - coeff * s1 * s2
    return math.sqrt(power) / max(1, n)


def profile_from_wav(wav_bytes):
    """A normalised band-energy profile for one clip, or None when
    the clip has too little voiced audio to say anything."""
    samples, rate = _read_wav_samples(wav_bytes)
    samples = _downsample(samples, rate)
    freqs = _band_freqs()
    frames = []
    for start in range(0, len(samples) - _FRAME + 1, _FRAME // 2):
        frames.append(samples[start:start + _FRAME])
    if not frames:
        return None
    rms = [math.sqrt(sum(v * v for v in f) / len(f)) for f in frames]
    peak = max(rms) if rms else 0.0
    if peak <= 0:
        return None
    totals = [0.0] * _BANDS
    voiced = 0
    for frame, level in zip(frames, rms):
        if level < peak * 0.18:
            continue  # silence / room floor: not her voice, skip it
        voiced += 1
        for i, freq in enumerate(freqs):
            totals[i] += math.log1p(_goertzel(frame, freq, _TARGET_RATE) * 40.0)
    if voiced < _MIN_VOICED_FRAMES:
        return None
    profile = [v / voiced for v in totals]
    norm = math.sqrt(sum(v * v for v in profile)) or 1.0
    return [v / norm for v in profile]


def _cosine(a, b):
    return sum(x * y for x, y in zip(a, b))


def _load():
    try:
        return json.loads(_state_path().read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(data):
    path = _state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    tmp.replace(path)


def status():
    data = _load()
    template = data.get("template")
    return {
        "enrolled": bool(template),
        "samples": int(data.get("samples") or 0),
        "threshold": float(data.get("threshold") or MATCH_THRESHOLD),
    }


def enroll(wav_bytes):
    """Add one enrolment clip. Returns the new status, or raises
    ValueError when the clip has too little voice in it."""
    profile = profile_from_wav(wav_bytes)
    if profile is None:
        raise ValueError("that clip was too quiet or too short — "
                         "read the line again, a little closer")
    data = _load()
    old = data.get("template")
    count = int(data.get("samples") or 0)
    if old and len(old) == _BANDS:
        merged = [(o * count + p) / (count + 1)
                  for o, p in zip(old, profile)]
        norm = math.sqrt(sum(v * v for v in merged)) or 1.0
        template = [v / norm for v in merged]
    else:
        template = profile
        count = 0
    _save({"template": template, "samples": count + 1,
           "threshold": MATCH_THRESHOLD})
    return status()


def verify(wav_bytes):
    """Score one clip against the enrolled voiceprint.

    Returns {enrolled, score, match}: score/match are None when no
    voiceprint is enrolled or the clip has too little voice."""
    data = _load()
    template = data.get("template")
    if not template:
        return {"enrolled": False, "score": None, "match": None}
    profile = profile_from_wav(wav_bytes)
    if profile is None:
        return {"enrolled": True, "score": None, "match": None}
    score = _cosine(template, profile)
    threshold = float(data.get("threshold") or MATCH_THRESHOLD)
    return {"enrolled": True, "score": round(score, 3),
            "match": score >= threshold}


def clear():
    try:
        _state_path().unlink()
    except OSError:
        pass
    return status()


def match_line(result):
    """The plain-words line the app shows for a verify() result."""
    if not result.get("enrolled"):
        return "No voiceprint yet — enrol your voice and I can tell you apart from the room."
    if result.get("score") is None:
        return "I couldn't hear that clearly enough to compare voices."
    if result.get("match"):
        return "That sounds like Lady Bear (voice match %.2f)." % result["score"]
    return "That does NOT sound like Lady Bear (voice match %.2f)." % result["score"]


# ------------------------------------------------------- PC mic flow

ENROL_LINES = (
    "Jarvis, open my games and show me the bear den.",
    "The quick brown fox jumps over the lazy dog.",
    "Switch to my favourite persona and read my day to me.",
)


def record_clip(seconds=4):
    """Record one clip from the PC microphone; returns WAV bytes."""
    import speech_recognition as sr
    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.3)
        audio = recognizer.record(source, duration=seconds)
    return audio.get_wav_data(convert_rate=16000, convert_width=2)


def enroll_from_pc(speak=None):
    """The guided enrolment: speak each line, she reads it back,
    three clips are averaged into the voiceprint. Local only."""
    import voice
    say = speak or voice.speak
    say("Let's enrol your voice, Lady Bear. I will say a line, then "
        "you read it back out loud. Three lines, then we are done.")
    for i, line in enumerate(ENROL_LINES, 1):
        say("Line %d. Read this after the pause: %s" % (i, line))
        clip = record_clip(seconds=5)
        enroll(clip)
    say("All done. Your voice is enrolled on this PC only.")
    return status()


def verify_from_pc():
    """Record one clip and score it against the voiceprint."""
    clip = record_clip(seconds=4)
    result = verify(clip)
    result["line"] = match_line(result)
    return result
