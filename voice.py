"""Voice in and out, all free and offline when possible.

Speech out:  Piper (free neural voices, best quality) if configured, then the optional
             edge-tts voices (free Microsoft neural voices, need internet) when you
             pick them, otherwise pyttsx3 (uses the voices already installed on your
             computer).
Speech in:   Vosk (free, offline) if a model is configured, then faster-whisper if
             installed, then Windows Speech on Windows (built in, offline, no key —
             merged from Clicker), and only then Google's free recognizer through
             the SpeechRecognition package (needs internet).
If no audio packages are installed, Jarvis falls back to typing.
"""
import json
import os
import platform
import queue
import shutil
import subprocess
import tempfile
import threading
import time

from config import ANIME_PITCH, PIPER_MODEL, VOICE_STYLE, VOSK_MODEL

_engine = None
_vosk_model = None

# ------------------------------------------------------------ speech thread
#
# pyttsx3 on Windows talks to SAPI5 through COM, and COM objects
# belong to the thread that created them: the old code kept one
# global engine and used it from whichever random thread spoke
# first, so speech failed with wrong-thread COM errors — silently,
# because every caller swallowed the exception and the windowed exe
# throws its printed output away. Now all pyttsx3 work runs on ONE
# dedicated speech thread that initialises COM (STA) itself, owns
# its engine, and reports every failure back to the caller: speak()
# returns whether anything was actually heard, and
# last_speech_error() says why not when it wasn't.

_last_error = ""
_speech_queue = None
_speech_thread = None
_speech_lock = threading.Lock()
_stop_requested = threading.Event()
_engine_reset = threading.Event()


def last_speech_error():
    """Why the last speak() could not be heard, or "" when it spoke."""
    return _last_error


def _record_error(message):
    global _last_error
    _last_error = str(message or "")


class _SpeechJob:
    __slots__ = ("segments", "done", "error")

    def __init__(self, segments):
        self.segments = segments
        self.done = threading.Event()
        self.error = None


def _worker_engine():
    """The speech thread's own pyttsx3 engine (created on that thread)."""
    global _engine
    import pyttsx3
    if _engine is None or _engine_reset.is_set():
        _engine_reset.clear()
        try:
            if _engine is not None:
                _engine.stop()
        except Exception:
            pass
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
    return _engine


def _worker_speak(segments):
    """Speak segments with pyttsx3. Runs ONLY on the speech thread."""
    engine = _worker_engine()
    for segment in segments:
        if _stop_requested.is_set():
            break
        if segment["pause_ms"]:
            time.sleep(min(segment["pause_ms"], 1000) / 1000.0)
        if segment["text"]:
            engine.setProperty("rate", int(round(segment["rate"])))
            engine.say(segment["text"])
            engine.runAndWait()


def _speech_worker():
    try:  # COM apartment for this thread: STA, as SAPI5 expects.
        import comtypes
        comtypes.CoInitialize()
    except Exception:
        pass
    while True:
        job = _speech_queue.get()
        if job == "stop":
            try:
                if _engine is not None:
                    _engine.stop()
            except Exception:
                pass
            continue
        try:
            _worker_speak(job.segments)
        except Exception as exc:
            job.error = str(exc)
        job.done.set()


def _ensure_speech_thread():
    global _speech_queue, _speech_thread
    with _speech_lock:
        if _speech_thread is None or not _speech_thread.is_alive():
            _speech_queue = queue.Queue()
            _speech_thread = threading.Thread(
                target=_speech_worker, daemon=True, name="jarvis-speech")
            _speech_thread.start()
    return _speech_queue


def _speak_pyttsx3(segments, timeout=180.0):
    """Speak via the dedicated speech thread; wait for it to finish.

    Returns (spoken, error). The wait keeps speak() honest for its
    callers (the HUD shows 'Speaking...' until the line is done).
    """
    try:
        import pyttsx3  # noqa: F401 - presence check before queueing
    except Exception as exc:
        return False, "pyttsx3 is not installed: %s" % exc
    _stop_requested.clear()
    job = _SpeechJob(segments)
    _ensure_speech_thread().put(job)
    if not job.done.wait(timeout):
        return False, "Speech took too long and was left running in the background."
    if job.error:
        return False, job.error
    return True, ""

# Selectable voice styles (original presets: pitch + speed + reply flavour).
# "lilbear" is warm, upbeat, playful and a little sassy, like lilbear —
# a feminine preset made from pitch/speed only, not a clone of any person.
VOICE_STYLES = {
    "normal": {"label": "Bear Jarvis", "pitch": 1.0, "rate": 185},
    "anime": {"label": "Anime Bright", "pitch": None, "rate": 200},  # pitch = ANIME_PITCH
    "lilbear": {"label": "Lilbear Playful", "pitch": 1.12, "rate": 195},
    # Persona presets (see personas.py): pitch/speed only, like the others.
    "ultron": {"label": "Ultron Deep", "pitch": 0.82, "rate": 158},
    "friday": {"label": "Friday Warm", "pitch": 1.06, "rate": 190},
    # Found-roster persona presets (see personas/ + docs/PERSONAS.md):
    # pitch/speed only, same as the others.
    "edith": {"label": "Edith Steady", "pitch": 0.95, "rate": 172},
    "vision": {"label": "Vision Clear", "pitch": 1.0, "rate": 178},
    "karen": {"label": "Karen Quick", "pitch": 1.08, "rate": 205},
    "oracle": {"label": "Oracle Calm", "pitch": 0.94, "rate": 165},
    "gecko": {"label": "Gecko Crisp", "pitch": 1.02, "rate": 180},
    "veronica": {"label": "Veronica Lively", "pitch": 1.10, "rate": 196},
    "forge": {"label": "Forge Sturdy", "pitch": 0.90, "rate": 175},
    "heimdall": {"label": "Heimdall Deep", "pitch": 0.80, "rate": 150},
    "agata": {"label": "Agata Warm", "pitch": 1.07, "rate": 192},
    # Research personas (2026-12-31, jarvis-others sweep #4): pitch/speed
    # only, same as the others. Wren paces like a storyteller, Sage is the
    # slowest and clearest (she reads tests and forms aloud), Nona is calm.
    "wren": {"label": "Wren Warm", "pitch": 1.04, "rate": 168},
    "sage": {"label": "Sage Clear", "pitch": 1.0, "rate": 150},
    "nona": {"label": "Nona Gentle", "pitch": 1.05, "rate": 165},
    # Blip (2027-01-01): the tiny drone companion — bright and quick.
    # Pitch/speed only, like every preset here.
    "blip": {"label": "Blip Bright", "pitch": 1.18, "rate": 208},
    # Ada & Maya (2027-01-01, persona sweep; Maya re-grounded the same
    # day in the desktop-assistant project actually named Maya): the
    # programming companion (clear, steady) and the desktop companion
    # (warm, unhurried).
    "ada": {"label": "Ada Clear", "pitch": 1.02, "rate": 182},
    "maya": {"label": "Maya Warm", "pitch": 1.06, "rate": 172},
    # Stark (2027-01-01, Solo's ask): the inventor — fast talker, quick
    # and dry. Pitch/speed only, like every preset here.
    "stark": {"label": "Stark Quick", "pitch": 0.98, "rate": 200},
    # Hitachi & Sasuke (2027-01-02, Solo's ask): the day-keeper with
    # the eye (clear, steady, unhurried) and the anime game maker
    # (cool, spare). Pitch/speed only, like every preset here.
    "hitachi": {"label": "Hitachi Clear", "pitch": 1.0, "rate": 168},
    "sasuke": {"label": "Sasuke Cool", "pitch": 0.92, "rate": 174},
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
    global _style
    name = str(name or "").strip().lower()
    if name not in VOICE_STYLES:
        return None
    _style = name
    _engine_reset.set()  # the speech thread re-creates its engine with the new style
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


# ------------------------------------------------- edge-tts voices (from Clicker)
# Optional extra speech-out voices: Microsoft's free neural voices through the
# edge-tts package (pip install edge-tts). They need internet. The offline voices
# (Piper, then your computer's own voices) always stay as the fallback — edge-tts
# is only used when you pick it with set_tts_engine("edge") or JARVIS_TTS=edge.
EDGE_VOICES = {
    "aria": "en-US-AriaNeural",
    "jenny": "en-US-JennyNeural",
    "ana": "en-US-AnaNeural",
    "sonia": "en-GB-SoniaNeural",
    "natasha": "en-AU-NatashaNeural",
    "guy": "en-US-GuyNeural",
    "christopher": "en-US-ChristopherNeural",
    "ryan": "en-GB-RyanNeural",
}
_edge_voice = None


def _edge_file(name):
    from pathlib import Path
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return Path(base) / "Jarvis" / name


def tts_engine():
    """Which speech-out engine to prefer: 'edge' for edge-tts, otherwise 'local'."""
    saved = ""
    try:
        saved = _edge_file("tts_engine.txt").read_text(encoding="utf-8").strip().lower()
    except Exception:
        pass
    return saved or os.environ.get("JARVIS_TTS", "local").strip().lower()


def set_tts_engine(name):
    """Remember the speech-out engine ('edge' or 'local'). Returns True when saved."""
    name = str(name or "").strip().lower()
    if name not in ("edge", "local"):
        return False
    try:
        path = _edge_file("tts_engine.txt")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name, encoding="utf-8")
        return True
    except Exception:
        return False


def edge_voice():
    """Current edge-tts voice id (a friendly name from EDGE_VOICES also works)."""
    global _edge_voice
    if _edge_voice:
        return _edge_voice
    saved = ""
    try:
        saved = _edge_file("edge_voice.txt").read_text(encoding="utf-8").strip()
    except Exception:
        pass
    saved = saved or os.environ.get("JARVIS_EDGE_VOICE", "aria")
    _edge_voice = EDGE_VOICES.get(saved.lower(), saved if "Neural" in saved else EDGE_VOICES["aria"])
    return _edge_voice


def set_edge_voice(name):
    """Pick an edge-tts voice by friendly name or full voice id. Returns the id or None."""
    global _edge_voice
    key = str(name or "").strip()
    voice_id = EDGE_VOICES.get(key.lower(), key if "Neural" in key else None)
    if not voice_id:
        return None
    _edge_voice = voice_id
    try:
        path = _edge_file("edge_voice.txt")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(voice_id, encoding="utf-8")
    except Exception:
        pass
    return voice_id


def list_edge_voices():
    """Friendly name -> voice id for every built-in edge-tts voice."""
    return dict(EDGE_VOICES)


def _play_mp3(path):
    system = platform.system()
    if system == "Windows":
        ps = ("Add-Type -AssemblyName presentationCore; "
              "$p = New-Object System.Windows.Media.MediaPlayer; "
              f"$p.Open([uri]'{path}'); $p.Play(); "
              "while (-not $p.NaturalDuration.HasTimeSpan) { Start-Sleep -Milliseconds 100 }; "
              "Start-Sleep -Seconds $p.NaturalDuration.TimeSpan.TotalSeconds; $p.Close()")
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False)
    elif shutil.which("ffplay"):
        subprocess.run(["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", path], check=False)
    elif shutil.which("mpv"):
        subprocess.run(["mpv", "--really-quiet", path], check=False)
    elif system == "Darwin" and shutil.which("afplay"):
        subprocess.run(["afplay", path], check=False)
    else:
        raise RuntimeError("No MP3 player found for edge-tts output.")


def _edge_speak(text, rate_pct=0):
    """Say text with edge-tts. Raises when edge-tts is missing or fails.

    rate_pct is the delivery plan's rate change in percent (edge-tts
    speaks in relative prosody, not words per minute)."""
    import asyncio

    import edge_tts

    async def _make(path):
        kwargs = {}
        if rate_pct:
            kwargs["rate"] = "%+d%%" % max(-50, min(50, int(rate_pct)))
        communicate = edge_tts.Communicate(text, edge_voice(), **kwargs)
        await communicate.save(path)

    fd, mp3 = tempfile.mkstemp(suffix=".mp3")
    os.close(fd)
    try:
        asyncio.run(_make(mp3))
        _play_mp3(mp3)
    finally:
        if os.path.exists(mp3):
            os.remove(mp3)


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


def _active_persona_id():
    """The active persona's id for delivery settings; '' when unknown."""
    try:
        import personas
        return personas.active_persona_id()
    except Exception:
        return ""


def _delivery_segments(text):
    """The voice-delivery plan for this line (voice_delivery.py).

    Returns [{text, pitch, rate, pause_ms}, ...] — usually one segment.
    Falls back to a single flat segment when the delivery module is
    unavailable, so speaking never depends on it.
    """
    style = VOICE_STYLES[voice_style()]
    base_pitch = style["pitch"]
    if voice_style() == "anime":
        base_pitch = ANIME_PITCH
    base_rate = style["rate"]
    try:
        import voice_delivery
        return voice_delivery.plan(text, _active_persona_id(),
                                   base_pitch=base_pitch or 1.0,
                                   base_rate=base_rate)
    except Exception:
        return [{"text": text, "pitch": base_pitch, "rate": base_rate,
                 "pause_ms": 0}]


def _speak_piper(segment):
    """Speak one segment with Piper. False when Piper could not run it."""
    fd, wav = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        subprocess.run(["piper", "--model", PIPER_MODEL, "--output_file", wav],
                       input=segment["text"].encode("utf-8"), check=True,
                       capture_output=True)
        pitch = segment["pitch"]
        if pitch and pitch != 1.0:
            _anime_wav(wav, pitch)
        _play_wav(wav)
        return True
    except (subprocess.CalledProcessError, OSError):
        return False
    finally:
        if os.path.exists(wav):
            os.remove(wav)


def speak(text):
    """Say text out loud. Always prints it too, so you can read along.

    The line is performed through the persona's voice-delivery plan
    (voice_delivery.py): emotion blend, per-segment pitch/rate, and
    [sigh] / [laugh] / [whisper] beats when the line carries them.
    With no delivery settings and no beats it is exactly the old
    single-shot speak.

    Returns True when a speech engine actually spoke the line, and
    False when nothing could be heard — with the reason kept in
    last_speech_error(), so the app can SAY it could not speak
    instead of failing in silence like it used to.
    """
    if voice_style() == "lilbear":
        text = playful_reply(text)
    print(f"Jarvis: {text}")
    if not text.strip():
        return False
    segments = _delivery_segments(text)
    base_rate = VOICE_STYLES[voice_style()]["rate"]
    if os.path.exists(PIPER_MODEL) and shutil.which("piper"):
        spoken = True
        for segment in segments:
            if segment["pause_ms"]:
                time.sleep(min(segment["pause_ms"], 1000) / 1000.0)
            if segment["text"] and not _speak_piper(segment):
                spoken = False
                break
        if spoken:
            _record_error("")
            return True
        # Piper failed mid-line: fall through and read the whole line flat.
    if tts_engine() == "edge":
        try:
            for segment in segments:
                if segment["pause_ms"]:
                    time.sleep(min(segment["pause_ms"], 1000) / 1000.0)
                if segment["text"]:
                    pct = (segment["rate"] / base_rate - 1.0) * 100 if base_rate else 0
                    _edge_speak(segment["text"], rate_pct=pct)
            _record_error("")
            return True
        except Exception as exc:  # edge-tts missing or offline: fall back to local voices
            _record_error("edge-tts unavailable: %s" % exc)
            print(f"(edge-tts unavailable, using local voice: {exc})")
    spoken, error = _speak_pyttsx3(segments)
    if spoken:
        _record_error("")
        return True
    _record_error("Speech output unavailable: %s" % error)
    print(f"(Speech output unavailable: {error})")
    return False


def self_test():
    """Speak one test line through the real speech chain.

    Honest by construction: it reports success only when speak()
    actually spoke, and otherwise returns the recorded reason.
    """
    line = "Hello Solo, this is Jarvis. This is my voice, testing out loud."
    if speak(line):
        return ("Jarvis spoke the test line out loud in his %s voice. "
                "If you heard it, his voice works."
                % VOICE_STYLES[voice_style()]["label"])
    return ("Jarvis could not speak out loud: %s"
            % (last_speech_error() or "no speech engine answered."))


def speech_status():
    """What speech-out this computer actually has, for status panels.

    Engines are listed only when present — never faked. Includes the
    last speech error ("" when the last line spoke fine) and whether
    the house speech server is answering.
    """
    status = {"style": VOICE_STYLES[voice_style()]["label"],
              "engine_preference": tts_engine(),
              "piper": bool(os.path.exists(PIPER_MODEL)
                            and shutil.which("piper")),
              "last_error": _last_error,
              "server_running": False}
    try:
        import pyttsx3  # noqa: F401
        status["pyttsx3"] = True
    except Exception:
        status["pyttsx3"] = False
    try:
        import speech_server
        _models, error = speech_server.server_models(timeout=1)
        status["server_running"] = not error
    except Exception:
        pass
    return status


def stop_speaking():
    """Interrupt Jarvis mid-sentence (call Interrupt / End call)."""
    _stop_requested.set()
    try:
        if _speech_thread is not None and _speech_thread.is_alive():
            _speech_queue.put("stop")
    except Exception:
        pass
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


# ------------------------------------------------------- local speech in (from Clicker)

_whisper_model = None


def _has_faster_whisper():
    import importlib.util
    try:
        return importlib.util.find_spec("faster_whisper") is not None
    except Exception:
        return False


def windows_speech_available():
    """True when Windows built-in speech recognition can run here (no key, offline)."""
    if platform.system() != "Windows":
        return False
    return bool(shutil.which("powershell.exe") or shutil.which("powershell"))


def transcribe_windows_speech(wav_bytes):
    """Turn WAV bytes into text with Windows built-in speech recognition (from Clicker).

    Free and offline: it uses System.Speech, which ships with Windows. Accuracy is
    lower than Whisper, but it needs no download and no key. Raises RuntimeError
    with a plain-language message when it cannot listen.
    """
    ps = shutil.which("powershell.exe") or shutil.which("powershell")
    if platform.system() != "Windows" or not ps:
        raise RuntimeError("Windows Speech is not available on this computer.")
    folder = tempfile.mkdtemp(prefix="jarvis_stt_win_")
    try:
        wav_path = os.path.join(folder, "speech.wav")
        with open(wav_path, "wb") as fh:
            fh.write(wav_bytes)
        script_path = os.path.join(folder, "listen.ps1")
        script = (
            "param([string]$Wav)\n"
            "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8\n"
            "Add-Type -AssemblyName System.Speech\n"
            "$rec = New-Object System.Speech.Recognition.SpeechRecognitionEngine\n"
            "$rec.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))\n"
            "$rec.SetInputToWaveFile($Wav)\n"
            "$result = $rec.Recognize()\n"
            "if ($result -and $result.Text) { [Console]::Out.WriteLine($result.Text) }\n"
            "$rec.Dispose()\n"
        )
        with open(script_path, "w", encoding="utf-8") as fh:
            fh.write(script)
        kwargs = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "timeout": 45}
        if os.name == "nt":
            kwargs["creationflags"] = 0x08000000
        proc = subprocess.run([ps, "-NoProfile", "-ExecutionPolicy", "Bypass",
                               "-File", script_path, wav_path], **kwargs)
        stdout = proc.stdout.decode("utf-8", "replace").strip()
        stderr = proc.stderr.decode("utf-8", "replace").strip()
        if proc.returncode != 0:
            raise RuntimeError("Windows Speech could not listen: %s"
                               % (stderr or ("error %d" % proc.returncode))[:160])
        text = " ".join(stdout.split())
        if not text:
            raise RuntimeError("Windows Speech could not understand the recording.")
        return text
    except subprocess.TimeoutExpired:
        raise RuntimeError("Windows Speech took too long to listen.")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def transcribe_faster_whisper(wav_bytes, model_name=""):
    """Turn WAV bytes into text with faster-whisper (optional install, offline)."""
    global _whisper_model
    from faster_whisper import WhisperModel
    model_name = (model_name or os.environ.get("JARVIS_WHISPER_MODEL") or "base").strip() or "base"
    fd, path = tempfile.mkstemp(prefix="jarvis_stt_", suffix=".wav")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(wav_bytes)
        if _whisper_model is None:
            _whisper_model = WhisperModel(model_name, device="cpu", compute_type="int8")
        segments, _info = _whisper_model.transcribe(path)
        return "".join(getattr(seg, "text", "") for seg in segments).strip()
    finally:
        if os.path.exists(path):
            os.remove(path)


def local_stt_available():
    """True when an offline speech-to-text option can run here (Vosk, faster-whisper or Windows Speech)."""
    return bool(VOSK_MODEL or _has_faster_whisper() or windows_speech_available())


def listen(timeout=8, phrase_limit=12):
    """Record one spoken phrase and return the text (lower-case). Returns '' if nothing heard."""
    import speech_recognition as sr
    recognizer = sr.Recognizer()
    # Patient endpointing (Solo, 2027-01-02): 1.6s of silence ends a
    # phrase, up from 0.8s — she may pause mid-thought and must not be
    # cut off. One phrase is also the hard bound: a listen turn can
    # never grow into an open-ended recording.
    recognizer.pause_threshold = 1.6
    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.4)
        # Noise gate: after learning the room's ambient level, require
        # clearly-above-the-room energy before anything counts as
        # speech, so the TV and room noise don't trigger or pollute
        # listening. (SpeechRecognition's recognizer applies its own
        # noise handling on top of this threshold.)
        recognizer.energy_threshold = max(
            recognizer.energy_threshold * 1.5, 300)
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
    # Local options merged from Clicker: faster-whisper, then Windows Speech.
    wav = None
    if _has_faster_whisper():
        try:
            if wav is None:
                wav = audio.get_wav_data(convert_rate=16000, convert_width=2)
            text = transcribe_faster_whisper(wav)
            if text:
                return text.lower()
        except Exception as exc:
            print(f"(faster-whisper error: {exc})")
    if windows_speech_available():
        try:
            if wav is None:
                wav = audio.get_wav_data(convert_rate=16000, convert_width=2)
            text = transcribe_windows_speech(wav)
            if text:
                return text.lower()
        except Exception as exc:
            print(f"(Windows Speech error: {exc})")
    try:
        return recognizer.recognize_google(audio).lower()
    except sr.UnknownValueError:
        return ""
    except sr.RequestError as exc:
        print(f"(Speech recognition unavailable: {exc})")
        return ""
