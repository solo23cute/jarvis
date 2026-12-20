"""PC control tools: open websites and apps, screenshots, volume, media keys and system information.

Works on Windows, macOS and Linux with free packages (pyautogui, Pillow) that ship with Jarvis.
"""
import os
import platform
import shutil
import subprocess
import time
import webbrowser
from pathlib import Path

from config import DATA_ROOT, SCREENSHOT_DIR

# Friendly names for common Windows programs.
WINDOWS_APPS = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "paint": "mspaint.exe",
    "file explorer": "explorer.exe",
    "explorer": "explorer.exe",
    "files": "explorer.exe",
    "command prompt": "cmd.exe",
    "cmd": "cmd.exe",
    "terminal": "wt.exe",
    "powershell": "powershell.exe",
    "task manager": "taskmgr.exe",
    "settings": "ms-settings:",
    "clock": "ms-clock:",
    "camera": "microsoft.windows.camera:",
    "photos": "ms-photos:",
    "store": "ms-windows-store:",
}


def open_website(url):
    """Open a website in the default browser. Example: open_website('youtube.com')."""
    url = str(url).strip()
    if not url:
        return "Give me a website address."
    if not url.lower().startswith(("http://", "https://")):
        url = "https://" + url
    try:
        ok = webbrowser.open(url)
    except Exception as exc:
        return f"Could not open the website: {exc}"
    return f"Opened {url} in your browser." if ok else f"Tried to open {url}, but no browser was found."


def open_app(name):
    """Open a program on this PC by name, for example 'notepad', 'calculator', 'paint' or a full program path. Example: open_app('notepad')."""
    name = str(name).strip()
    if not name:
        return "Which program should I open?"
    system = platform.system()
    try:
        if system == "Windows":
            key = name.lower()
            target = WINDOWS_APPS.get(key)
            if target and target.startswith("ms-"):
                os.startfile(target)  # noqa: S606 - opens a Windows settings page
            else:
                exe = target or name
                if not target and not (Path(name).exists() or shutil.which(name)):
                    return (f"I could not find '{name}' as a known program or on PATH. "
                            f"Known names: {', '.join(sorted(WINDOWS_APPS))}.")
                subprocess.Popen(["cmd", "/c", "start", "", exe], shell=False)
            return f"Opened {name}."
        if system == "Darwin":
            subprocess.Popen(["open", "-a", name])
            return f"Opened {name}."
        exe = shutil.which(name) or (name if Path(name).exists() else None)
        if not exe:
            return f"I could not find '{name}' on this computer."
        subprocess.Popen([exe])
        return f"Opened {name}."
    except Exception as exc:
        return f"Could not open '{name}': {exc}"


def _press(*keys):
    import pyautogui
    pyautogui.press(list(keys), interval=0.05)


def control_volume(action="up", steps=3):
    """Control the computer volume. action: up, down or mute. steps: how many presses (default 3)."""
    action = str(action).lower().strip()
    try:
        steps = min(20, max(1, int(steps)))
    except (TypeError, ValueError):
        steps = 3
    keys = {"up": "volumeup", "down": "volumedown", "mute": "volumemute"}.get(action)
    if not keys:
        return "action must be up, down or mute."
    try:
        if action == "mute":
            _press("volumemute")
        else:
            _press(*([keys] * steps))
    except Exception as exc:
        return f"Volume control is not available on this system: {exc}"
    return f"Volume {action}" + (f" ({steps} steps)." if action != "mute" else ".")


def control_media(action="play_pause"):
    """Control music or video playback. action: play_pause, next, previous or stop."""
    action = str(action).lower().strip()
    key = {"play_pause": "playpause", "play": "playpause", "pause": "playpause", "next": "nexttrack",
           "previous": "prevtrack", "prev": "prevtrack", "stop": "stop"}.get(action)
    if not key:
        return "action must be play_pause, next, previous or stop."
    try:
        _press(key)
    except Exception as exc:
        return f"Media control is not available on this system: {exc}"
    return f"Media: {action}."


def take_screenshot():
    """Take a screenshot of your screen and save it as a PNG file. Returns the file path."""
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    path = SCREENSHOT_DIR / f"screenshot-{time.strftime('%Y%m%d-%H%M%S')}.png"
    try:
        try:
            from PIL import ImageGrab
            image = ImageGrab.grab()
        except Exception:
            import pyautogui
            image = pyautogui.screenshot()
        image.save(path)
        return f"Saved screenshot: {path} ({image.width}x{image.height})."
    except Exception as exc:
        return f"Could not take a screenshot on this system: {exc}"


def system_info():
    """Show basic information about this computer: operating system, CPU cores, memory, disk space and battery (if known)."""
    lines = [f"OS: {platform.system()} {platform.release()} ({platform.version()})",
             f"Machine: {platform.machine()}, Python {platform.python_version()}",
             f"CPU cores: {os.cpu_count()}"]
    try:
        usage = shutil.disk_usage(str(DATA_ROOT))
        lines.append(f"Jarvis data disk ({DATA_ROOT}): {usage.free / 1e9:.1f} GB free of {usage.total / 1e9:.1f} GB")
    except OSError:
        pass
    try:
        import psutil  # optional
        mem = psutil.virtual_memory()
        lines.append(f"Memory: {mem.available / 1e9:.1f} GB free of {mem.total / 1e9:.1f} GB")
        battery = psutil.sensors_battery()
        if battery:
            lines.append(f"Battery: {battery.percent:.0f}%" + (" (charging)" if battery.power_plugged else ""))
    except Exception:
        pass
    try:
        lines.append(f"Uptime check: now is {time.strftime('%H:%M:%S')}")
    except Exception:
        pass
    return "\n".join(lines)


TOOLS = {
    "open_website": open_website,
    "open_app": open_app,
    "control_volume": control_volume,
    "control_media": control_media,
    "take_screenshot": take_screenshot,
    "system_info": system_info,
}
