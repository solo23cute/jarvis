"""The full Jarvis app must open in the Jarvis window, not the web browser."""
import inspect

import app_window


def test_gui_open_app_does_not_use_webbrowser():
    import gui

    source = inspect.getsource(gui.JarvisWindow.open_app)
    assert "webbrowser" not in source
    assert "spawn_full_app" in source
    assert "in the Jarvis window" in source


def test_launcher_full_app_window_dispatch():
    source = inspect.getsource(__import__("launcher").run)
    assert "--full-app-window" in source
    assert "app_window" in source


def test_launcher_fallback_does_not_open_browser():
    source = inspect.getsource(__import__("launcher").run)
    assert "webbrowser" not in source


def test_hologram_uses_app_window_not_browser():
    import hologram

    source = inspect.getsource(hologram.main)
    assert "webbrowser" not in source
    assert "show_url" in source


def test_local_uri_check():
    assert app_window._is_local_uri("http://127.0.0.1:8765/?token=x")
    assert app_window._is_local_uri("http://localhost:8765/")
    assert app_window._is_local_uri("file:///C:/jarvis/web/hologram.html")
    assert not app_window._is_local_uri("https://github.com/login/device")
    assert not app_window._is_local_uri("http://192.168.1.20:8765/")
    assert not app_window._is_local_uri("")


def test_spawn_full_app_command_shape(monkeypatch=None):
    calls = []

    class FakePopen:
        def __init__(self, cmd):
            calls.append(cmd)

    original = app_window.subprocess.Popen
    app_window.subprocess.Popen = FakePopen
    try:
        app_window.spawn_full_app("http://127.0.0.1:8765/")
    finally:
        app_window.subprocess.Popen = original
    assert len(calls) == 1
    cmd = calls[0]
    assert cmd[0] == app_window.sys.executable
    assert cmd[1].endswith("app_window.py")
    assert cmd[2] == "http://127.0.0.1:8765/"
