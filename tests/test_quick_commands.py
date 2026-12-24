import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import quick_commands as q

def test_time_date_joke():
    assert "It is" in q.handle("what time is it")
    assert "Today is" in q.handle("what day is it")
    assert q.handle("tell me a joke")
    assert q.handle("flip a coin") in ("Heads.", "Tails.")

def test_open_allowlist():
    opened = []
    assert q.handle("open notepad", opener=opened.append) == "Opening notepad."
    assert opened == ["notepad.exe"]
    assert q.handle("open youtube", opener=opened.append) == "Opening youtube."
    assert q.handle("open something unknown", opener=opened.append) is None

def test_brain_fallback():
    assert q.handle("write me a poem about bears") is None

def test_drive_commands():
    opened = []
    assert "skydrive" in q.handle("open skydrive", opener=opened.append)
    assert q.handle("how much storage do I have")
    assert q.handle("list my recent files")
