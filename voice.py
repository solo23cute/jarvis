"""Voice in and out, all free and offline when possible.

Speech out:  Piper (free neural voices, best quality) if configured, otherwise pyttsx3
             (uses the voices already installed on your computer).
Speech in:   Vosk (free, offline) if a model is configured, otherwise Google's free
             recognizer through the SpeechRecognition package (needs internet).
If no audio packages are installed, Jarvis falls back to typing.
"""
import json
import os
import platform
import shutil
import subprocess
import tempfile

from config import ANIME_PITCH, PIPER_MODEL, VOICE_STYLE, VOSK_MODEL

_engine = None
_vosk_model = None

# Selectable voice styles (original presets: pitch + speed + reply flavour).
# "lilbear" is warm, upbeat, playful and a little sassy, like lilbear —
# a feminine preset made from pitch/speed only, not a clone of any person.
VOICE_STYLES = {
    "normal": {"label": "Bear Jarvis", "pitch": 1.0, "rate": 185},
    "anime": {"label": "Anime Bright", "pitch": None, "rate": 200},  # pitch = ANIME_PITCH
    "lilbear": {"label": "Lilbear Playful", "pitch": 1.12, "rate": 195},
}
_style = None


def _style_file():
    from pathlib import Path
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return Path(base) / "Jarvis" / "voice_style.txt"


def voice_style():
    """Current style name; Solo's saved choice wins over the env default."""
    global _style
    if _style in VOICE_STYLES:
        return _style
    try:
        saved = _style_file().read_text(encoding="utf-8").strip().lower()
    except Exception:
        saved = ""
    _style = saved if saved in VOICE_STYLES else (
        VOICE_STYLE if VOICE_STYLE in VOICE_STYLES else "normal")
    return _style


def set_voice_style(name):
    """Select + remember a voice style. Returns its label, or None if unknown."""
    global _style, _engine
    name = str(name or "").strip().lower()
    if name not in VOICE_STYLES:
        return None
    _style = name
    _engine = None  # re-init TTS so rate/voice changes apply
    try:
        path = _style_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name, encoding="utf-8")
    except Exception:
        pass
    return VOICE_STYLES[name]["label"]


def next_voice_style(name=None):
    names = list(VOICE_STYLES)
    cur = name or voice_style()
    return names[(names.index(cur) + 1) % len(names)] if cur in names else names[0]


_PLAYFUL_OPENERS = ("Ooh, ", "Yes! ", "Got you, Solo — ", "Hehe, okay — ")


def playful_reply(text):
    """Warm, upbeat, sassy reply flavour for the lilbear style.

    Only light-touch: short replies get a playful opener, longer ones are
    left alone so important information stays clear.
    """
    text = str(text or "").strip()
    if not text or len(text) > 140:
        return text
    if text.lower().startswith(("ooh", "yes!", "got you", "hehe")):
        return text
    opener = _PLAYFUL_OPENERS[sum(text.encode("utf-8")) % len(_PLAYFUL_OPENERS)]
    if opener.endswith(", "):
        return opener + text[0].lower() + text[1:]
    return opener + text


def available():
    """True when a microphone and speech recognition are usable."""
    try:
        import speech_recognition  # noqa: F401
        import pyaudio
    except ImportError:
        return False
    try:  # a computer without a microphone should fall back to typing, not crash
        audio = pyaudio.PyAudio()
        try:
            audio.get_default_input_device_info()
        finally:
            audio.terminate()
        return True
    except Exception:
        return False


def _play_wav(path):
    system = platform.system()
    if system == "Darwin" and shutil.which("afplay"):
        subprocess.run(["afplay", path], check=False)
    elif system == "Windows":
        ps = f"(New-Object Media.SoundPlayer '{path}').PlaySync()"
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False)
    elif shutil.which("aplay"):
        subprocess.run(["aplay", "-q", path], check=False)
    else:
        print("(No audio player found for Piper output.)")


def _anime_wav(path, factor):
    """Raise the pitch of a 16-bit mono WAV by resampling it (pure Python, no extra packages)."""
    import array
    import sys
    import wave
    with wave.open(path, "rb") as src:
        params = src.getparams()
        frames = src.readframes(params.nframes)
    if params.nchannels != 1 or params.sampwidth != 2 or factor <= 0:
        return
    samples = array.array("h", frames)
    if sys.byteorder == "big":
        samples.byteswap()
    count = int(len(samples) / factor)
    shifted = array.array("h", (samples[min(int(i * factor), len(samples) - 1)] for i in range(count)))
    if sys.byteorder == "big":
        shifted.byteswap()
    with wave.open(path, "wb") as dst:
        dst.setparams(params)
        dst.writeframes(shifted.tobytes())


def speak(text):
    """Say text out loud. Always prints it too, so you can read along."""
    global _engine
    if voice_style() == "lilbear":
        text = playful_reply(text)
    print(f"Jarvis: {text}")
    if not text.strip():
        return
    if os.path.exists(PIPER_MODEL) and shutil.which("piper"):
        fd, wav = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            subprocess.run(["piper", "--model", PIPER_MODEL, "--output_file", wav],
                           input=text.encode("utf-8"), check=True, capture_output=True)
            pitch = VOICE_STYLES[voice_style()]["pitch"]
            if voice_style() == "anime":
                pitch = ANIME_PITCH
            if pitch and pitch != 1.0:
                _anime_wav(wav, pitch)
            _play_wav(wav)
            return
        except (subprocess.CalledProcessError, OSError):
            pass  # fall through to pyttsx3
        finally:
            if os.path.exists(wav):
                os.remove(wav)
    try:
        import pyttsx3
        if _engine is None:
            _engine = pyttsx3.init()
            _engine.setProperty("rate", VOICE_STYLES[voice_style()]["rate"])
            if voice_style() == "lilbear":
                # Prefer a feminine system voice when one is installed.
                for v in _engine.getProperty("voices") or []:
                    name = (getattr(v, "name", "") + " " + getattr(v, "id", "")).lower()
                    if any(h in name for h in ("zira", "female", "woman", "aria",
                                               "jenny", "samantha", "amy", "lessac")):
                        _engine.setProperty("voice", v.id)
                        break
        _engine.say(text)
        _engine.runAndWait()
    except Exception as exc:  # no TTS engine available: text only
        print(f"(Speech output unavailable: {exc})")


def stop_speaking():
    """Interrupt Jarvis mid-sentence (call Interrupt / End call)."""
    global _engine
    try:
        if _engine is not None:
            _engine.stop()
    except Exception:
        pass


def _vosk():
    global _vosk_model
    if _vosk_model is None:
        from vosk import Model
        _vosk_model = Model(VOSK_MODEL)
    return _vosk_model


def listen(timeout=8, phrase_limit=12):
    """Record one spoken phrase and return the text (lower-case). Returns '' if nothing heard."""
    import speech_recognition as sr
    recognizer = sr.Recognizer()
    recognizer.pause_threshold = 0.8
    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.4)
        try:
            audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_limit)
        except sr.WaitTimeoutError:
            return ""
    if VOSK_MODEL:
        try:
            from vosk import KaldiRecognizer
            rec = KaldiRecognizer(_vosk(), 16000)
            rec.AcceptWaveform(audio.get_raw_data(convert_rate=16000, convert_width=2))
            return json.loads(rec.FinalResult()).get("text", "").strip()
        except Exception as exc:
            print(f"(Vosk error: {exc})")
    try:
        return recognizer.recognize_google(audio).lower()
    except sr.UnknownValueError:
        return ""
    except sr.RequestError as exc:
        print(f"(Speech recognition unavailable: {exc})")
        return ""
