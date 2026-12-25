"""Command registry: one place that names what Jarvis listens for.

Other Jarvis projects keep a registry of commands so help text, tests and
the voice loop all read the same list instead of drifting apart. Each entry
is plain data: a name, what it does in plain words, and the phrases that
trigger it.
"""

COMMANDS = (
    {
        "name": "exit",
        "does": "Stop Jarvis and say goodbye.",
        "phrases": ("goodbye", "shut down", "exit", "quit", "stop jarvis"),
    },
    {
        "name": "screen_helper",
        "does": "Open the screen helper so you can ask about your screen.",
        "phrases": (
            "vision",
            "screen helper",
            "start screen helper",
            "open screen helper",
            "start vision",
            "open vision",
        ),
    },
    {
        "name": "desktop_task",
        "does": "Drive this computer by voice. Risky steps ask first.",
        "prefixes": ("on my computer", "control my computer", "drive my computer"),
    },
    {
        "name": "quick",
        "does": "Instant answers: time, date, joke, flip a coin, open notepad/calculator/YouTube/Twitch, weather, news, search, reminders, remember.",
        "phrases": ("what time is it", "tell me a joke", "open notepad", "weather", "news"),
    },
    {
        "name": "second_brain",
        "does": "Jarvis has two brains: his own, plus Lilbear from Lil-Bear AI Studio. Ask Lilbear a question, switch which brain answers, or ask both brains at once.",
        "phrases": ("ask lilbear", "switch brain", "ask both brains", "lilbear brain", "which brain"),
    },
    {
        "name": "yes",
        "does": "Say yes when Jarvis asks for approval.",
        "phrases": ("yes", "yeah", "yep", "sure", "do it", "go ahead", "okay", "confirm"),
    },
)


def phrases(name):
    """Trigger phrases for one command, as a tuple."""
    for command in COMMANDS:
        if command["name"] == name:
            return tuple(command.get("phrases", ()))
    return ()


def prefixes(name):
    """Trigger prefixes for one command, as a tuple."""
    for command in COMMANDS:
        if command["name"] == name:
            return tuple(command.get("prefixes", ()))
    return ()


def help_lines():
    """Plain-words help: one line per command, for --check and docs."""
    lines = []
    for command in COMMANDS:
        triggers = command.get("phrases") or command.get("prefixes") or ()
        example = triggers[0] if triggers else ""
        lines.append(f"- Say \"{example}\": {command['does']}")
    return lines
