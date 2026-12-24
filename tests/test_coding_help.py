import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import coding_help as ch
import quick_commands as q


def test_explain_python():
    out = ch.explain_code("import math\ndef area(r):\n    return math.pi * r * r\nprint(area(2))")
    assert "Function area" in out and "math" in out


def test_fix_python_colon_hint():
    out = ch.fix_code("if x > 1\n    print(x)")
    assert "line 1" in out and "colon" in out


def test_fix_python_ok():
    assert "passed" in ch.fix_code("print('hi')")


def test_write_code_templates():
    assert "<html" in ch.write_code("a web page")
    assert "def greet" in ch.write_code("a function")
    assert "canvas" in ch.write_code("a game")


def test_knowledge_offline():
    assert "named box" in ch.knowledge_answer("what is a variable?")
    assert "snapshots" in ch.knowledge_answer("what is git?")


def test_email_calendar_honest_without_setup(monkeypatch=None):
    for key in ("JARVIS_GMAIL_USER", "JARVIS_GMAIL_APP_PASSWORD", "JARVIS_ICAL_URL"):
        os.environ.pop(key, None)
    assert "not connected" in ch.check_email()
    assert "JARVIS_GMAIL_APP_PASSWORD" in ch.check_email()


def test_capabilities_honest():
    out = ch.capabilities()
    assert "lilbear" in out and "do not send email" in out


def test_quick_commands_coding():
    assert "Function greet" in q.handle("explain this code: def greet(name):\n    return name")
    assert "colon" in q.handle("fix this code: if x\n    print(x)")
    assert "named box" in q.handle("what is a variable?")
    assert "not connected" in q.handle("check my email")
    assert q.handle("write me a poem about bears") is None
