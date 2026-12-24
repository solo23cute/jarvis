"""Tablet-to-computer link for Jarvis: same-WiFi only, pairing code required.

Desktop Jarvis shows a 6-digit pairing code. Jarvis Mobile (tablet/phone)
enters the computer's local IP address and that code once; the desktop then
issues a short-lived session token. Commands from the tablet run only the
existing, allowlisted desktop quick/system commands (open known apps/sites,
volume, media, screenshot, speak, status). Risky commands (lock, shutdown,
delete, buy/pay, login, type/click control, shell) need an explicit
confirmation from the tablet first, and the most dangerous ones are refused.

No cloud, no account: everything stays on the local network. Only private
(RFC1918 / loopback / link-local) client addresses are accepted.
"""
import hmac
import ipaddress
import re
import secrets
import threading
import time

SESSION_TTL_SECONDS = 12 * 3600
MAX_PAIR_ATTEMPTS = 5
PAIR_LOCKOUT_SECONDS = 300

_lock = threading.Lock()
_pairing_code = ""
_sessions = {}          # token -> {"device": str, "ip": str, "expires": float, "last_seen": float}
_attempts = {}          # ip -> [timestamps of failed pair attempts]
_last_command = ""


def pairing_code():
    """The 6-digit code shown on the desktop. New code every Jarvis start."""
    global _pairing_code
    with _lock:
        if not _pairing_code:
            _pairing_code = "%06d" % secrets.randbelow(1000000)
        return _pairing_code


def reset_pairing_code():
    global _pairing_code
    with _lock:
        _pairing_code = "%06d" % secrets.randbelow(1000000)
        _sessions.clear()
        return _pairing_code


def is_local_address(ip):
    """True only for private / loopback / link-local addresses (same WiFi)."""
    try:
        addr = ipaddress.ip_address(str(ip or "").strip())
    except ValueError:
        return False
    return bool(addr.is_private or addr.is_loopback or addr.is_link_local)


def _prune(now):
    for token in [t for t, s in _sessions.items() if s["expires"] <= now]:
        del _sessions[token]


def pair(ip, code, device="Tablet"):
    """Exchange the desktop pairing code for a session token."""
    if not is_local_address(ip):
        return {"ok": False, "error": "Tablet link is local WiFi only."}
    now = time.time()
    with _lock:
        fails = [t for t in _attempts.get(ip, []) if now - t < PAIR_LOCKOUT_SECONDS]
        _attempts[ip] = fails
        if len(fails) >= MAX_PAIR_ATTEMPTS:
            return {"ok": False, "error": "Too many wrong codes. Wait 5 minutes, then try again."}
        expected = _pairing_code or pairing_code()
        supplied = re.sub(r"\D", "", str(code or ""))
        if not supplied or not hmac.compare_digest(supplied, expected):
            fails.append(now)
            return {"ok": False, "error": "Wrong pairing code. Check the code on your computer."}
        _attempts.pop(ip, None)
        _prune(now)
        token = secrets.token_urlsafe(32)
        _sessions[token] = {
            "device": str(device or "Tablet")[:60],
            "ip": str(ip),
            "expires": now + SESSION_TTL_SECONDS,
            "last_seen": now,
        }
        return {"ok": True, "session": token, "device": _sessions[token]["device"],
                "message": "Connected to Jarvis on your computer."}


def _session(ip, token):
    if not is_local_address(ip) or not token:
        return None
    now = time.time()
    with _lock:
        _prune(now)
        sess = _sessions.get(str(token))
        if not sess:
            return None
        sess["last_seen"] = now
        return dict(sess)


def status(ip, token):
    sess = _session(ip, token)
    if not sess:
        return {"ok": False, "connected": False,
                "error": "Not connected. Enter the computer IP and pairing code."}
    with _lock:
        devices = sorted({s["device"] for s in _sessions.values()})
        last = _last_command
    return {"ok": True, "connected": True, "device": sess["device"],
            "devices": devices, "lastCommand": last,
            "message": "Connected to Jarvis on your computer (same WiFi, no cloud)."}


def disconnect(ip, token):
    if not is_local_address(ip):
        return {"ok": False, "error": "Tablet link is local WiFi only."}
    with _lock:
        existed = _sessions.pop(str(token or ""), None) is not None
    return {"ok": True, "connected": False,
            "message": "Disconnected from your computer." if existed else "Already disconnected."}


# Commands that must never run from the tablet, even with confirmation.
_REFUSED = ("shutdown", "shut down", "restart", "reboot", "delete", "format",
            "buy", "pay", "purchase", "login", "log in", "password",
            "run command", "powershell", "command prompt", "terminal",
            "type ", "click", "install", "uninstall")
# Commands that need the tablet user to confirm first.
_RISKY = ("lock", "screenshot", "capture my screen", "capture the screen",
          "brightness", "open settings", "open task manager", "open control panel")


def classify(text):
    """Return 'refused', 'risky' or 'safe' for a tablet command."""
    t = " " + re.sub(r"\s+", " ", str(text or "").lower()).strip() + " "
    if any(w in t for w in _REFUSED):
        return "refused"
    if any(w in t for w in _RISKY):
        return "risky"
    return "safe"


def execute(ip, token, text, confirmed=False, handler=None, speaker=None):
    """Run one tablet command on this computer. `handler`/`speaker` are
    injectable for tests; by default the existing desktop quick commands run."""
    global _last_command
    sess = _session(ip, token)
    if not sess:
        return {"ok": False, "connected": False,
                "error": "Not connected. Pair with the code on your computer first."}
    command = str(text or "").strip()[:500]
    if not command:
        return {"ok": False, "error": "Type a command first, like: open youtube"}
    kind = classify(command)
    if kind == "refused":
        return {"ok": False, "refused": True,
                "error": "Jarvis will not do that from the tablet. Do it on the computer yourself."}
    if kind == "risky" and not confirmed:
        return {"ok": False, "needsConfirmation": True,
                "error": "Ask first: tap Confirm on the tablet to run '" + command + "' on your computer."}
    reply = None
    m = re.match(r"(?:say|speak)\s+(.+)$", command, re.I)
    if m:
        spoken = m.group(1).strip()[:500]
        if speaker is not None:
            speaker(spoken)
        else:
            def _speak():
                try:
                    import voice
                    voice.speak(spoken)
                except Exception:
                    pass
            threading.Thread(target=_speak, daemon=True).start()
        reply = "Speaking on your computer: " + spoken
    elif handler is not None:
        reply = handler(command)
    else:
        import quick_commands
        reply = quick_commands.system_handle(command)
        if not reply:
            reply = quick_commands.handle(command)
    if not reply:
        reply = ("I could not do that on the computer. Try: open youtube, open notepad, "
                 "volume up, volume down, mute, next song, pause music, screenshot, "
                 "system info, or say hello.")
    with _lock:
        _last_command = command
    return {"ok": True, "connected": True, "reply": str(reply)[:2000]}


def connected_devices():
    now = time.time()
    with _lock:
        _prune(now)
        return sorted({s["device"] for s in _sessions.values()})


def reset_for_tests():
    global _pairing_code, _last_command
    with _lock:
        _pairing_code = ""
        _sessions.clear()
        _attempts.clear()
        _last_command = ""
