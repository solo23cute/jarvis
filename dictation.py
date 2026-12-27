"""System-wide dictation for Jarvis, adapted from its WhisperFlow-style prototype.

Audio stays local by default. The Google SpeechRecognition fallback is disabled
unless JARVIS_DICTATION_ALLOW_CLOUD=1 is explicitly set by the user.
"""
import json
import os
import platform
import threading
import time
import re

from config import VOSK_MODEL

PUNCTUATION = {
    "period": ".", "full stop": ".", "comma": ",", "question mark": "?",
    "exclamation mark": "!", "exclamation point": "!", "colon": ":",
    "semicolon": ";", "dash": "—", "hyphen": "-", "open quote": '"',
    "close quote": '"', "open parenthesis": "(", "close parenthesis": ")",
}
STOP_PHRASES = {"stop dictation", "finish dictation", "end dictation", "jarvis stop dictation"}
COMMANDS = {
    "new line": "\n", "next line": "\n",
    "new paragraph": "\n\n", "paragraph": "\n\n", "tab": "\t",
}
_vosk_model = None


def format_spoken_text(text):
    """Convert spoken punctuation/formatting phrases without rewriting prose."""
    value = " ".join(str(text or "").strip().split())
    if not value:
        return ""
    lowered = value.lower()
    if lowered in COMMANDS:
        return COMMANDS[lowered]
    if lowered in PUNCTUATION:
        return PUNCTUATION[lowered]
    for spoken, symbol in sorted(PUNCTUATION.items(), key=lambda item: -len(item[0])):
        value = re.sub(r"(?i)\b" + re.escape(spoken) + r"\b", symbol, value)
    value = re.sub(r"\s+([,.?!:;])", r"\1", value)
    if value and not value.endswith(("\n", "\t", " ")):
        value += " "
    return value


def insert_at_cursor(text):
    """Paste Unicode text into the focused app, restoring the previous clipboard."""
    if not text:
        return False
    try:
        import pyautogui
        import pyperclip
    except ImportError as exc:
        raise RuntimeError("Install pyautogui and pyperclip to type into other apps.") from exc
    try:
        previous = pyperclip.paste()
    except Exception:
        previous = None
    pyperclip.copy(text)
    time.sleep(0.08)
    modifier = "command" if platform.system() == "Darwin" else "ctrl"
    pyautogui.hotkey(modifier, "v")
    time.sleep(0.15)
    if previous is not None:
        try:
            pyperclip.copy(previous)
        except Exception:
            pass
    return True


def transcribe_audio(audio):
    """Use configured offline engines first; cloud recognition requires opt-in."""
    global _vosk_model
    if VOSK_MODEL:
        try:
            from vosk import KaldiRecognizer, Model
            if _vosk_model is None:
                _vosk_model = Model(VOSK_MODEL)
            rec = KaldiRecognizer(_vosk_model, 16000)
            rec.AcceptWaveform(audio.get_raw_data(convert_rate=16000, convert_width=2))
            result = json.loads(rec.FinalResult())
            if result.get("text"):
                return result["text"].strip()
        except Exception:
            pass
    try:
        import voice
        wav = audio.get_wav_data(convert_rate=16000, convert_width=2)
        if voice._has_faster_whisper():
            result = voice.transcribe_faster_whisper(wav)
            if result:
                return result.strip()
        if voice.windows_speech_available():
            result = voice.transcribe_windows_speech(wav)
            if result:
                return result.strip()
    except Exception:
        pass
    if os.environ.get("JARVIS_DICTATION_ALLOW_CLOUD", "").strip().lower() not in {"1", "true", "yes"}:
        return ""
    try:
        import speech_recognition as sr
        return sr.Recognizer().recognize_google(audio).strip()
    except Exception:
        return ""


def refine_transcript(text):
    """Optionally clean a transcript with Jarvis's local Ollama model only."""
    original = str(text or "").strip()
    if not original or os.environ.get("JARVIS_DICTATION_REFINE", "1").strip().lower() in {"0", "false", "no", "off"}:
        return original
    try:
        from brain import _chat_ollama
        raw = _chat_ollama([
            {"role": "system", "content": "Clean up dictated text for punctuation, capitalization and obvious speech disfluencies. Preserve the exact meaning, names, numbers, and language. Do not answer the content or add facts. Return JSON only: {\\"text\\": \\"cleaned text\\"}."},
            {"role": "user", "content": original},
        ])
        result = json.loads(raw)
        cleaned = str(result.get("text", "")).strip()
        return cleaned or original
    except Exception:
        # Dictation must remain usable when Ollama is offline; never use a cloud fallback here.
        return original


def run_session(say=print, focus_delay=3, stop_event=None):
    """Listen until the spoken stop phrase or the supplied stop event is set."""
    try:
        import speech_recognition as sr
    except ImportError as exc:
        raise RuntimeError("Install SpeechRecognition and PyAudio to use dictation.") from exc
    say("Dictation is ready. Click the text field you want to write in. I will start listening in three seconds. Say stop dictation to finish.")
    time.sleep(max(0, focus_delay))
    recognizer = sr.Recognizer()
    recognizer.pause_threshold = 0.9
    inserted = 0
    say("Listening for dictation. Audio stays on this device unless you explicitly enable cloud recognition.")
    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.35)
        while stop_event is None or not stop_event.is_set():
            try:
                audio = recognizer.listen(source, timeout=2, phrase_time_limit=18)
            except sr.WaitTimeoutError:
                continue
            phrase = transcribe_audio(audio)
            if not phrase:
                continue
            normalized = " ".join(phrase.lower().split())
            if normalized in STOP_PHRASES:
                say("Dictation stopped.")
                return inserted
            if normalized in {"undo that", "undo last phrase"}:
                import pyautogui
                pyautogui.hotkey("command" if platform.system() == "Darwin" else "ctrl", "z")
                continue
            if normalized in {"delete that", "delete last phrase"}:
                import pyautogui
                pyautogui.press("backspace")
                continue
            spoken = normalized if normalized in COMMANDS or normalized in PUNCTUATION else refine_transcript(phrase)
            output = format_spoken_text(spoken)
            if output:
                insert_at_cursor(output)
                inserted += 1
    say("Dictation stopped.")
    return inserted
