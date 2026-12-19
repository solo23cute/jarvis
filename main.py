"""Jarvis: a free, voice-first AI assistant and coding partner.

Run:            python main.py            (voice if microphone works, otherwise typing)
Type mode:      python main.py --text
Self-check:     python main.py --check   (tests the brain and tools, no audio needed)
"""
import argparse
import time

import brain
import tools
import voice
from config import CONVERSATION_WINDOW, OLLAMA_MODEL, WAKE_WORD
from agent import run_turn
from brain import BrainOffline, chat, parse_reply

MAX_STEPS = 5          # how many tool calls one request may chain together
EXIT_WORDS = ("goodbye", "shut down", "exit", "quit", "stop jarvis")
DESKTOP_PREFIXES = ("on my computer", "control my computer", "drive my computer")
YES_WORDS = ("yes", "yeah", "yep", "sure", "do it", "go ahead", "okay", "confirm")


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
        self.say(question)
        answer = self.hear("Approve? (yes/no): ").lower()
        return any(word in answer for word in YES_WORDS)


def handle(user_text, history, io):
    """One request from you. Jarvis may chain several tool calls before answering."""
    def emit(kind, text):
        if kind == "say":
            io.say(text)
        else:
            io.log(text if len(text) < 400 else text[:400] + "...")

    run_turn(user_text, history, emit)


def text_loop(io, history):
    io.say("Jarvis here, typing mode. Type 'exit' to quit.")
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
        print("NOT RUNNING. Run: python get_model.py   (or install Ollama and run: ollama pull " + OLLAMA_MODEL + ")")
    print("2) Tools:", tools.list_projects())
    print("3) Voice input:", "available" if voice.available() else "not installed (typing mode)")


def main():
    parser = argparse.ArgumentParser(description="Jarvis, your free AI assistant")
    parser.add_argument("--text", action="store_true", help="type instead of speaking")
    parser.add_argument("--check", action="store_true", help="run a self-check and exit")
    args = parser.parse_args()

    if args.check:
        self_check()
        return

    use_voice = not args.text and voice.available()
    io = IO(use_voice)
    tools.confirm_callback = io.ask_yes_no
    history = []
    try:
        if use_voice:
            voice_loop(io, history)
        else:
            text_loop(io, history)
    except KeyboardInterrupt:
        print("\nJarvis signing off.")


if __name__ == "__main__":
    main()
