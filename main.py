"""Jarvis: a free, voice-first AI assistant and coding partner.

Run:            python main.py            (voice if microphone works, otherwise typing)
Type mode:      python main.py --text
Self-check:     python main.py --check   (tests the brain and tools, no audio needed)
"""
import argparse
import platform
import threading
import time

import assistant
import commands
import brain
import tools
import voice
from config import CONVERSATION_WINDOW, OLLAMA_MODEL, REMINDER_CHECK_SECONDS, WAKE_WORD
from agent import run_turn
from brain import BrainOffline, chat, parse_reply

MAX_STEPS = 5          # how many tool calls one request may chain together
EXIT_WORDS = commands.phrases("exit")
DESKTOP_PREFIXES = commands.prefixes("desktop_task")
YES_WORDS = commands.phrases("yes")


class IO:
    """Hides whether we are talking (voice) or typing (text)."""

    def __init__(self, use_voice):
        self.use_voice = use_voice

    def say(self, text):
        if self.use_voice:
            voice.speak(text)
        else:
            print(f"Jarvis: {text}")

    def hear(self, prompt="You: "):
        if self.use_voice:
            return voice.listen()
        return input(prompt).strip()

    def log(self, text):
        print(f"  [tool] {text}")

    def ask_yes_no(self, question):
        """Ask for explicit, one-time spoken approval when voice mode is active."""
        from voice_approval import is_approval
        self.say(f"{question} Say 'yes, proceed' to approve, or 'no' to cancel.")
        answer = self.hear("Approve? (say yes, proceed / no): ")
        return is_approval(answer)


SCREEN_HELPER_WORDS = commands.phrases("screen_helper")


def handle(user_text, history, io):
    """One request from you. Jarvis may chain several tool calls before answering."""
    normalized = " ".join(str(user_text or "").lower().strip().split())
    if normalized in {"start dictation", "begin dictation", "turn on dictation", "voice type"}:
        try:
            import dictation
            dictation.run_session(io.say)
        except Exception as exc:
            io.say(f"Dictation could not start: {exc}")
        return
    try:
        import quick_commands
        reply = quick_commands.handle(user_text)
    except Exception:
        reply = None
    if reply:
        io.say(reply)
        return
    if user_text.strip().lower().rstrip(".!") in SCREEN_HELPER_WORDS:
        import jarvis_vision
        jarvis_vision.start_screen_helper(text_mode=not io.use_voice)
        if io.use_voice:
            io.say("Screen helper started in a new window. Hold Ctrl+Shift+Space and ask about your screen.")
        else:
            io.say("Screen helper started in a new window. Type your question there, or type 'exit' to close it.")
        return

    def emit(kind, text):
        if kind == "say":
            io.say(text)
        else:
            io.log(text if len(text) < 400 else text[:400] + "...")

    run_turn(user_text, history, emit)


def text_loop(io, history):
    io.say("Jarvis here, typing mode. Type 'exit' to quit. Type 'vision' to start the screen helper.")
    while True:
        try:
            line = io.hear("You: ")
        except (EOFError, KeyboardInterrupt):
            break
        if not line:
            continue
        if line.lower() in EXIT_WORDS:
            io.say("Goodbye.")
            break
        handle(line, history, io)


def voice_loop(io, history):
    io.say(f"Jarvis online. Say {WAKE_WORD} to start.")
    last_spoken = 0.0
    while True:
        heard = voice.listen(timeout=None if last_spoken == 0 else 15).lower().strip()
        if not heard:
            continue
        in_conversation = (time.time() - last_spoken) < CONVERSATION_WINDOW
        if WAKE_WORD not in heard and not in_conversation:
            continue  # not for us
        if any(word in heard for word in EXIT_WORDS):
            io.say("Goodbye.")
            break
        command = heard.split(WAKE_WORD, 1)[1].strip(" ,.") if WAKE_WORD in heard else heard
        if not command:
            io.say("Yes?")
            command = voice.listen(timeout=10).lower().strip()
            if not command:
                continue
        desktop_task = next((command[len(p):].strip(" ,.") for p in DESKTOP_PREFIXES if command.startswith(p)), None)
        if desktop_task is not None:
            run_desktop_task(desktop_task)
        else:
            handle(command, history, io)
        last_spoken = time.time()


def run_desktop_task(task):
    """Drive this PC by voice. Risky steps are confirmed by voice too."""
    import desktop_agent
    if not task:
        voice.speak("What should I do on your computer?")
        return
    try:
        desktop_agent.run_task(task, voice.speak, text_mode=False)
    except Exception as exc:
        voice.speak(f"I had to stop the computer task: {exc}")


def self_check():
    print("Checking Jarvis...")
    print("1) Brain (Ollama):", end=" ")
    try:
        reply = chat([{"role": "user", "content": 'Reply with {"say": "online"}'}])
        print("OK ->", parse_reply(reply)["say"])
    except BrainOffline:
        print("NOT REACHABLE. Jarvis tried Ollama, the local model and the free online brain. "
              "Check the internet connection, or run: python get_model.py (or install Ollama and run: ollama pull " + OLLAMA_MODEL + ")")
    print("2) Tools:", tools.list_projects())
    mic_ready = voice.available()
    print("3) Voice input (microphone):", "ready - Jarvis can hear you" if mic_ready else "not ready - typing mode still works")
    if not mic_ready and platform.system() == "Windows":
        print("   Windows fix: Settings > Privacy & security > Microphone.")
        print("   Turn on Microphone access and Let desktop apps access your microphone.")
        print("   Then close Jarvis, open it again, and run: py main.py --check")
        print("   Easy way: Jarvis.exe already includes the microphone parts.")
        print("   See docs/WINDOWS-SETUP.md")
    print("4) Commands Jarvis knows:")
    for line in commands.help_lines():
        print("  ", line)


def reminder_watcher(io):
    """Speak or print due reminders on this PC, once each."""
    while True:
        try:
            for reminder in assistant.take_due_reminders("pc"):
                io.say(f"Reminder: {reminder['text']}")
        except Exception:
            pass
        time.sleep(max(5, REMINDER_CHECK_SECONDS))


def main():
    parser = argparse.ArgumentParser(description="Jarvis, your free AI assistant")
    parser.add_argument("--text", action="store_true", help="type instead of speaking")
    parser.add_argument("--check", action="store_true", help="run a self-check and exit")
    args = parser.parse_args()

    if args.check:
        self_check()
        return

    # Jarvis's own brain: detect and start loading his embedded model
    # on a background thread, so startup never waits on it. The brain
    # lives inside Jarvis (own_brain.py) — no separate program — and
    # brain.chat uses it whenever it is awake, the built-in brains
    # whenever it is not.
    try:
        import own_brain

        threading.Thread(target=own_brain.warm_up, daemon=True).start()
    except Exception:
        pass

    use_voice = not args.text and voice.available()
    io = IO(use_voice)
    tools.confirm_callback = io.ask_yes_no
    history = []
    threading.Thread(target=reminder_watcher, args=(io,), daemon=True).start()
    try:
        import routines
        routines.start_scheduler(io.say, lambda text: handle(text, history, io), io.ask_yes_no)
    except Exception:
        pass  # routines are optional; reminders and everything else still work
    try:
        if use_voice:
            voice_loop(io, history)
        else:
            text_loop(io, history)
    except KeyboardInterrupt:
        print("\nJarvis signing off.")


if __name__ == "__main__":
    main()
