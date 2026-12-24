import commands

def test_exit_phrases():
    assert "exit" in commands.phrases("exit")
    assert "stop jarvis" in commands.phrases("exit")

def test_desktop_prefixes():
    assert commands.prefixes("desktop_task")[0] == "on my computer"

def test_unknown_command_is_empty():
    assert commands.phrases("nope") == ()

def test_help_lines_plain_words():
    lines = commands.help_lines()
    assert len(lines) == len(commands.COMMANDS)
    assert all(line.startswith("- Say") for line in lines)
