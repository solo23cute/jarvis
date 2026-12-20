"""Phone bridge: lets Jarvis talk, listen, notify, install game APKs and drive your phone.

The Jarvis phone app polls the PC web server for commands (about once a second),
runs them with its Android bridge, and posts the result back. The tools here queue a
command and wait a few seconds for the phone's answer.
"""
import base64
import os
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

from config import SCREENSHOT_DIR, TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER, PHONE_NUMBER

_lock = threading.Lock()
_cond = threading.Condition(_lock)
_commands = []        # commands waiting for the phone: [{"id": n, "kind": ..., ...}]
_results = {}         # command id -> result dict
_next_id = 1
_last_poll = 0.0      # last time the phone asked for work
_state = {}           # what the phone last told us (accessibility, can install, screen size...)
_speech = {}          # command id -> text heard on the phone


def poll(info=""):
    """Called by the phone app: hand out the next command and remember phone state."""
    global _last_poll, _next_id
    with _lock:
        _last_poll = time.time()
        if info:
            try:
                import json
                data = json.loads(info)
                if isinstance(data, dict):
                    _state.update(data)
            except ValueError:
                pass
        command = _commands.pop(0) if _commands else None
    return {"command": command, "online": True}


def post_result(command_id, result):
    """Called by the phone app when a command is finished."""
    with _cond:
        _results[command_id] = result if isinstance(result, dict) else {"ok": bool(result)}
        text = _results[command_id].get("text")
        if text is not None:
            _speech[command_id] = text
        _cond.notify_all()


def online():
    return (time.time() - _last_poll) < 15


def status_dict():
    with _lock:
        return {"online": online(), "state": dict(_state)}


def send(kind, wait=8.0, **params):
    """Queue a command for the phone and wait up to `wait` seconds for its result."""
    global _next_id
    with _cond:
        if not online():
            return {"error": "No phone connected. Open the Jarvis app on your phone and keep it on the same Wi-Fi as this PC."}
        command_id = _next_id
        _next_id += 1
        _results.pop(command_id, None)
        _commands.append({"id": command_id, "kind": kind, **params})
        deadline = time.time() + wait
        while command_id not in _results and time.time() < deadline:
            _cond.wait(timeout=0.2)
        result = _results.pop(command_id, None)
    if result is None:
        return {"error": "The phone did not answer in time. Keep the Jarvis app open on your phone and try again."}
    return result


# ------------------------------------------------------------ tools Jarvis can call

def phone_status():
    """Check the phone connection and what the Jarvis app is allowed to do."""
    with _lock:
        state = dict(_state)
    if not online():
        return "No phone connected. Open the Jarvis app on your phone. Both devices must be on the same Wi-Fi."
    parts = ["Phone connected."]
    parts.append("Phone control (Accessibility): " + ("on." if state.get("accessibility") else "off. Tap 'Enable phone control' in the Jarvis app on your phone."))
    parts.append("Install apps: " + ("allowed." if state.get("canInstall") else "not allowed yet. Tap 'Allow installs' in the Jarvis app."))
    if state.get("screen"):
        parts.append("Screen size: " + str(state["screen"]) + " pixels.")
    return " ".join(parts)


def phone_tap(x, y):
    """Tap a point on the phone screen. x and y are pixels from the top-left corner."""
    result = send("tap", x=int(x), y=int(y))
    if result.get("error"):
        return result["error"]
    return "Tapped." if result.get("ok", True) else "The tap did not work. Is phone control turned on in the Jarvis app?"


def phone_swipe(x1, y1, x2, y2, ms=300):
    """Swipe on the phone screen from (x1, y1) to (x2, y2), in pixels. ms is the duration."""
    result = send("swipe", x1=int(x1), y1=int(y1), x2=int(x2), y2=int(y2), ms=int(ms))
    if result.get("error"):
        return result["error"]
    return "Swiped." if result.get("ok", True) else "The swipe did not work. Is phone control turned on?"


def phone_key(key="back"):
    """Press a phone key: back, home, recents, notifications or quick_settings."""
    result = send("key", key=str(key))
    if result.get("error"):
        return result["error"]
    return f"Pressed {key}." if result.get("ok", True) else "The key press did not work. Is phone control turned on?"


def phone_type(text):
    """Type text into the selected box on the phone screen."""
    result = send("type", text=str(text))
    if result.get("error"):
        return result["error"]
    return "Typed." if result.get("ok", True) else "Could not find a text box to type into."


def phone_open_app(app):
    """Open an app on the phone by its name or package name (for example 'YouTube')."""
    result = send("open_app", app=str(app))
    if result.get("error"):
        return result["error"]
    return f"Opened {app}." if result.get("ok", True) else f"I could not find an app called '{app}' on your phone."


def phone_say(text):
    """Speak text out loud on the phone."""
    result = send("say", text=str(text))
    if result.get("error"):
        return result["error"]
    return "Jarvis is speaking on the phone."


def phone_listen():
    """Hear what the user says next on the phone, then return the words."""
    result = send("listen", wait=15.0)
    if result.get("error"):
        return result["error"]
    text = result.get("text", "")
    return f"You said: {text}" if text else "I did not hear anything. Try again."


def phone_notify(title, text=""):
    """Show a notification on the phone."""
    result = send("notify", title=str(title), text=str(text))
    if result.get("error"):
        return result["error"]
    return "Notification sent to the phone."


def phone_info():
    """Tell the phone model, Android version, battery level, screen size and what the Jarvis app is allowed to do. Uses the phone's last check-in (offline if the phone has not opened the app recently)."""
    state = status_dict()["state"]
    if not state:
        return "No phone details yet. Open the Jarvis app on your phone so it can check in."
    parts = []
    maker = str(state.get("maker", "")).strip()
    model = str(state.get("model", "")).strip()
    if model:
        parts.append("Phone: " + (maker + " " + model).strip() + ".")
    if state.get("android"):
        parts.append(f"Android {state.get('android')} (API {state.get('sdk', '?')}).")
    if state.get("battery") is not None:
        parts.append(f"Battery: {state.get('battery')}%" + (" and charging" if state.get("charging") else "") + ".")
    if state.get("screen"):
        parts.append(f"Screen: {state.get('screen')} pixels.")
    parts.append("Phone control: " + ("on." if state.get("accessibility") else "off."))
    parts.append("Install apps: " + ("allowed." if state.get("canInstall") else "not allowed yet."))
    return " ".join(parts)


def phone_open_settings(setting="settings"):
    """Open a settings page on the phone. setting: bluetooth, wifi, sound, display, battery, location, data, apps, storage, airplane, accessibility or settings."""
    result = send("open_settings", setting=str(setting))
    if result.get("error"):
        return result["error"]
    return f"Opened {setting} settings on your phone." if result.get("ok", True) else f"I could not open {setting} settings on your phone."


def phone_call(message):
    """Call the user inside the Jarvis app on the phone: the phone rings, shows a call screen and Jarvis speaks the message. Free."""
    result = send("call", text=str(message))
    if result.get("error"):
        return result["error"]
    return "Calling your phone now. Jarvis is speaking the message in the Jarvis app."


def call_phone(message, to=""):
    """Call a real phone number from Jarvis's own number and speak a message. Needs Twilio keys in the environment (TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER) and JARVIS_PHONE_NUMBER (or the to argument)."""
    number = (to or PHONE_NUMBER or "").strip()
    missing = [name for name, value in (("TWILIO_ACCOUNT_SID", TWILIO_ACCOUNT_SID), ("TWILIO_AUTH_TOKEN", TWILIO_AUTH_TOKEN),
                                        ("TWILIO_FROM_NUMBER", TWILIO_FROM_NUMBER)) if not value]
    if missing:
        return ("I do not have a real phone number yet. To call a real phone, make a Twilio account, buy or use its "
                "trial number, and set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER and JARVIS_PHONE_NUMBER. "
                "For free right now, ask me to 'call me on my phone': I ring inside the Jarvis app and speak to you there.")
    if not number:
        return "Tell me the phone number to call, or set JARVIS_PHONE_NUMBER."
    twiml = ('<Response><Say voice="alice">' +
             str(message).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") + '</Say></Response>')
    data = urllib.parse.urlencode({"To": number, "From": TWILIO_FROM_NUMBER, "Twiml": twiml}).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.twilio.com/2010-04-01/Accounts/{TWILIO_ACCOUNT_SID}/Calls.json", data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"})
    auth = base64.b64encode(f"{TWILIO_ACCOUNT_SID}:{TWILIO_AUTH_TOKEN}".encode()).decode()
    req.add_header("Authorization", "Basic " + auth)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            reply = resp.read().decode("utf-8")
        import json as _json
        info = _json.loads(reply)
        return f"Calling {number} from {TWILIO_FROM_NUMBER}. Call status: {info.get('status', 'started')}."
    except Exception as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8")[:200]
        except Exception:
            detail = str(exc)
        return f"The call failed: {detail}"


def phone_screenshot():
    """Take a screenshot of the phone screen and save it on the PC (needs Android 11+ and phone control on)."""
    result = send("screenshot", wait=10.0)
    if result.get("error"):
        return result["error"]
    image = result.get("image")
    if not image:
        return "The phone did not send a screenshot. Phone control must be on, and Android 11 or newer is needed."
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    path = SCREENSHOT_DIR / "phone_screenshot.jpg"
    path.write_bytes(base64.b64decode(image))
    return f"Saved the phone screenshot to {path}"


def make_game_apk(project):
    """Build an installable Android APK for a project's phone game (needs play/index.html)."""
    import apk_builder
    import tools
    if not apk_builder.available():
        return "The game shell template is missing. Rebuild Jarvis with build_windows.bat or android/build_apk.sh."
    base = tools._project_dir(project)
    apk = apk_builder.game_info(base)
    if apk is None:
        return f"No phone game yet in '{base.name}'. Build one first with make_web_game."
    return f"Built {apk.name} ({apk.stat().st_size} bytes). Tap 'Install APK' in My games on the phone, or ask me to install it on your phone."


def install_game_on_phone(project):
    """Build a project's phone game and install it as an APK on the phone."""
    import apk_builder
    import tools
    if not apk_builder.available():
        return "The game shell template is missing. Rebuild Jarvis with build_windows.bat or android/build_apk.sh."
    base = tools._project_dir(project)
    apk = apk_builder.game_info(base)
    if apk is None:
        return f"No phone game yet in '{base.name}'. Build one first with make_web_game."
    if not online():
        return "No phone connected. Open the Jarvis app on your phone first."
    if not _state.get("canInstall"):
        return "The Jarvis app is not allowed to install apps yet. Tap 'Allow installs' in the Jarvis app on your phone, then ask me again."
    result = send("install_apk", wait=25.0, url=f"/apk/{base.name}.apk", name=f"{base.name}.apk")
    if result.get("error"):
        return result["error"]
    if result.get("ok"):
        return "The Android installer is open on your phone. Tap Install to finish. Each new game replaces the old Jarvis Game app."
    return "The install did not start. Check that 'Allow installs' is on in the Jarvis app."


def reset():
    """Forget the phone connection (used by tests)."""
    global _last_poll
    with _lock:
        _last_poll = 0.0
        _commands.clear()
        _results.clear()
        _state.clear()


TOOLS = {
    "phone_status": phone_status,
    "phone_tap": phone_tap,
    "phone_swipe": phone_swipe,
    "phone_key": phone_key,
    "phone_type": phone_type,
    "phone_open_app": phone_open_app,
    "phone_say": phone_say,
    "phone_listen": phone_listen,
    "phone_notify": phone_notify,
    "phone_info": phone_info,
    "phone_open_settings": phone_open_settings,
    "phone_call": phone_call,
    "call_phone": call_phone,
    "phone_screenshot": phone_screenshot,
    "make_game_apk": make_game_apk,
    "install_game_on_phone": install_game_on_phone,
}
