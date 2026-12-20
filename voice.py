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
    print(f"Jarvis: {text}")
    if not text.strip():
        return
    if os.path.exists(PIPER_MODEL) and shutil.which("piper"):
        fd, wav = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            subprocess.run(["piper", "--model", PIPER_MODEL, "--output_file", wav],
                           input=text.encode("utf-8"), check=True, capture_output=True)
            if VOICE_STYLE == "anime":
                _anime_wav(wav, ANIME_PITCH)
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
            _engine.setProperty("rate", 185)
        _engine.say(text)
        _engine.runAndWait()
    except Exception as exc:  # no TTS engine available: text only
        print(f"(Speech output unavailable: {exc})")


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
