"""System-wide, hands-free dictation for Jarvis desktop.

Start from Jarvis with "start dictation". After the short focus delay, speak
naturally; finalized phrases are inserted at the active cursor. Say "stop
dictation" to return to Jarvis. Audio is processed locally when a local STT
backend is available; Google recognition is an optional online fallback.
"""
import json
import os
import time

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
    "new paragraph": "\n\n", "paragraph": "\n\n",
    "tab": "\t",
}


def format_spoken_text(text):
    """Convert common spoken punctuation/formatting phrases without rewriting prose."""
    value = " ".join(str(text or "").strip().split())
    if not value:
        return ""
    lowered = value.lower()
    if lowered in COMMANDS:
        return COMMANDS[lowered]
    if lowered in PUNCTUATION:
        return PUNCTUATION[lowered]
    # Replace punctuation phrases only when they occur at the end or as standalone tokens.
    import re
    for spoken, symbol in sorted(PUNCTUATION.items(), key=lambda item: -len(item[0])):
        value = re.sub(r"(?i)\\b" + re.escape(spoken) + r"\\b", symbol, value)
    value = re.sub(r"\\s+([,.?!:;])", r"\\1", value)
    if value and not value.endswith(("\\n", "\\t", " ")):
        value += " "
    return value


def insert_at_cursor(text):
    """Paste Unicode text into the currently focused app, restoring clipboard afterwards."""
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
    pyautogui.hotkey("ctrl", "v")
    time.sleep(0.12)
    if previous is not None:
        try:
            pyperclip.copy(previous)
        except Exception:
            pass
    return True


def transcribe_audio(audio):
    """Use Jarvis's configured offline recognizers first, then online fallback."""
    wav = None
    if VOSK_MODEL:
        try:
            from vosk import KaldiRecognizer, Model
            model = Model(VOSK_MODEL)
            rec = KaldiRecognizer(model, 16000)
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
    try:
        import speech_recognition as sr
        return sr.Recognizer().recognize_google(audio).strip()
    except Exception:
        return ""


def run_session(say=print, focus_delay=3):
    """Run until the user says stop dictation. Returns number of inserted phrases."""
    try:
        import speech_recognition as sr
    except ImportError as exc:
        raise RuntimeError("Install SpeechRecognition and PyAudio to use dictation.") from exc

    say("Dictation is ready. Click the text field you want to write in. I will start listening in three seconds. Say stop dictation to finish.")
    time.sleep(max(0, focus_delay))
    recognizer = sr.Recognizer()
    recognizer.pause_threshold = 0.9
    inserted = 0
    say("Listening for dictation.")
    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.35)
        while True:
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
                pyautogui.hotkey("ctrl", "z")
                continue
            if normalized in {"delete that", "delete last phrase"}:
                import pyautogui
                pyautogui.press("backspace")
                continue
            if normalized in {"new line", "next line", "new paragraph", "paragraph", "tab"}:
                output = format_spoken_text(normalized)
            else:
                output = format_spoken_text(phrase)
            if output:
                insert_at_cursor(output)
                inserted += 1
