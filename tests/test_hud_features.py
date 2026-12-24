import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import quick_commands as qc


def fake_actions(calls):
    return {
        "take_screenshot": lambda: calls.append(("shot",)) or "Saved screenshot: x.png",
        "control_volume": lambda a: calls.append(("vol", a)) or f"Volume {a}.",
        "control_media": lambda a: calls.append(("media", a)) or f"Media: {a}.",
        "lock_pc": lambda: calls.append(("lock",)) or "Locking your computer.",
        "set_brightness": lambda n: calls.append(("bright", n)) or f"Brightness set to {n}%.",
        "system_info": lambda: "OS: Windows 11",
    }


def test_screenshot_volume_media():
    calls = []
    a = fake_actions(calls)
    assert "screenshot" in qc.system_handle("take a screenshot", actions=a)
    qc.system_handle("volume up", actions=a)
    qc.system_handle("mute", actions=a)
    qc.system_handle("next song", actions=a)
    qc.system_handle("pause music", actions=a)
    assert calls == [("shot",), ("vol", "up"), ("vol", "mute"),
                     ("media", "next"), ("media", "play_pause")]


def test_lock_brightness_specs():
    calls = []
    a = fake_actions(calls)
    qc.system_handle("lock my computer", actions=a)
    qc.system_handle("brightness to 55", actions=a)
    assert qc.system_handle("pc specs", actions=a).startswith("OS:")
    assert calls == [("lock",), ("bright", 55)]


def test_play_and_search_web():
    opened = []
    opener = lambda url: opened.append(url) or True
    assert "lofi" in qc.system_handle("play lofi beats on youtube", opener=opener)
    assert "youtube.com/results" in opened[-1]
    qc.system_handle("play jazz on spotify", opener=opener)
    assert "open.spotify.com/search/jazz" in opened[-1]
    qc.system_handle("google bear facts", opener=opener)
    assert "google.com/search" in opened[-1]
    assert qc.system_handle("play music", opener=opener) == "Opening Spotify."
    assert opened[-1] == "spotify:"


def test_open_windows_apps_and_sites():
    opened = []
    opener = lambda target: opened.append(target) or True
    assert qc.handle("open spotify", opener=opener) == "Opening spotify."
    assert opened[-1] == "spotify:"
    assert qc.handle("open vs code", opener=opener) == "Opening vs code."
    assert opened[-1] == "code.exe"
    assert qc.handle("open netflix", opener=opener) == "Opening netflix."
    assert qc.handle("open notepad", opener=lambda t: False).startswith("I could not find")


def test_unrelated_falls_through():
    assert qc.system_handle("tell me a story") is None
