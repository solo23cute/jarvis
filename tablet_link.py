"""Tablet-to-computer link for Jarvis: same-WiFi only, pairing code required.

Desktop Jarvis shows a 6-digit pairing code. Jarvis Mobile (tablet/phone)
enters the computer's local IP address and that code ONCE; the desktop then
remembers that tablet (only a hash of its token is saved on the computer),
so it auto-reconnects on the same WiFi with no code again — even after
Jarvis or the computer restarts. Disconnect is temporary; Forget (on the
tablet or the desktop "Forget tablets" button) revokes the remembered pairing. Commands from the tablet run only the
existing, allowlisted desktop quick/system commands (open known apps/sites,
volume, media, screenshot, speak, status). Risky commands (lock, shutdown,
delete, buy/pay, login, type/click control, shell) need an explicit
confirmation from the tablet first, and the most dangerous ones are refused.

No cloud, no account: everything stays on the local network. Only private
(RFC1918 / loopback / link-local) client addresses are accepted.
"""
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import threading
import time

SESSION_TTL_SECONDS = 365 * 24 * 3600  # remembered pairing, sliding
MAX_PAIR_ATTEMPTS = 5
PAIR_LOCKOUT_SECONDS = 300

_lock = threading.Lock()
_pairing_code = ""
_sessions = {}          # sha256(token) -> {"device","ip","expires","last_seen","created"}
_attempts = {}          # ip -> [timestamps of failed pair attempts]
_last_command = ""
_loaded = False
_store_path_override = None


def _store_path():
    if _store_path_override:
        return _store_path_override
    return os.environ.get("JARVIS_TABLET_DEVICES_FILE") or os.path.join(
        os.path.expanduser("~"), ".jarvis_tablet_devices.json")


def _hash(token):
    return hashlib.sha256(str(token or "").encode("utf-8")).hexdigest()


def _load_locked():
    global _loaded
    if _loaded:
        return
    _loaded = True
    try:
        with open(_store_path(), encoding="utf-8") as fh:
            data = json.load(fh)
        now = time.time()
        for key, sess in (data.get("devices") or {}).items():
            if isinstance(sess, dict) and float(sess.get("expires", 0)) > now:
                _sessions[str(key)] = {
                    "device": str(sess.get("device") or "Tablet")[:60],
                    "ip": str(sess.get("ip") or ""),
                    "expires": float(sess["expires"]),
                    "last_seen": float(sess.get("last_seen") or now),
                    "created": float(sess.get("created") or now),
                }
    except Exception:
        pass  # no remembered tablets yet / unreadable file: pair with code


def _save_locked():
    path = _store_path()
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"devices": _sessions}, fh)
        try:
            os.chmod(tmp, 0o600)
        except Exception:
            pass
        os.replace(tmp, path)
    except Exception:
        pass


def pairing_code():
    """The 6-digit code shown on the desktop. New code every Jarvis start."""
    global _pairing_code
    with _lock:
        if not _pairing_code:
            _pairing_code = "%06d" % secrets.randbelow(1000000)
        return _pairing_code


def reset_pairing_code():
    """New code for pairing NEW tablets. Remembered tablets stay connected;
    use forget_all() to revoke remembered pairings."""
    global _pairing_code
    with _lock:
        _pairing_code = "%06d" % secrets.randbelow(1000000)
        return _pairing_code


def is_local_address(ip):
    """True only for private / loopback / link-local addresses (same WiFi)."""
    try:
        addr = ipaddress.ip_address(str(ip or "").strip())
    except ValueError:
        return False
    return bool(addr.is_private or addr.is_loopback or addr.is_link_local)


def _prune(now):
    dead = [t for t, s in _sessions.items() if s["expires"] <= now]
    for token in dead:
        del _sessions[token]
    if dead:
        _save_locked()


def pair(ip, code, device="Tablet"):
    """Exchange the desktop pairing code for a session token."""
    if not is_local_address(ip):
        return {"ok": False, "error": "Tablet link is local WiFi only."}
    now = time.time()
    with _lock:
        _load_locked()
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
        _sessions[_hash(token)] = {
            "device": str(device or "Tablet")[:60],
            "ip": str(ip),
            "expires": now + SESSION_TTL_SECONDS,
            "last_seen": now,
            "created": now,
        }
        _save_locked()
        return {"ok": True, "session": token, "remembered": True,
                "device": _sessions[_hash(token)]["device"],
                "message": "Connected! Jarvis will remember this tablet — "
                           "no pairing code needed again on this WiFi."}


def _session(ip, token):
    if not is_local_address(ip) or not token:
        return None
    now = time.time()
    with _lock:
        _load_locked()
        _prune(now)
        sess = _sessions.get(_hash(token))
        if not sess:
            return None
        sess["last_seen"] = now
        sess["ip"] = str(ip)
        if sess["expires"] - now < SESSION_TTL_SECONDS / 2:
            sess["expires"] = now + SESSION_TTL_SECONDS  # sliding renewal
        _save_locked()
        return dict(sess)


def status(ip, token):
    sess = _session(ip, token)
    if not sess:
        return {"ok": False, "connected": False,
                "error": "Not connected. Pair once with the code on your computer; after that Jarvis remembers you."}
    with _lock:
        devices = sorted({s["device"] for s in _sessions.values()})
        last = _last_command
    return {"ok": True, "connected": True, "remembered": True, "device": sess["device"],
            "devices": devices, "lastCommand": last,
            "message": "Connected to Jarvis on your computer (same WiFi, no cloud)."}


def disconnect(ip, token):
    """Temporary disconnect. The pairing is remembered, so the tablet
    reconnects later with no code. Use forget() to unpair for good."""
    if not is_local_address(ip):
        return {"ok": False, "error": "Tablet link is local WiFi only."}
    known = _session(ip, token) is not None
    return {"ok": True, "connected": False, "remembered": known,
            "message": "Disconnected for now. Jarvis remembers this tablet, "
                       "so reconnecting needs no pairing code."}


def forget(ip, token):
    """Unpair this tablet for good: revoke its remembered token."""
    if not is_local_address(ip):
        return {"ok": False, "error": "Tablet link is local WiFi only."}
    with _lock:
        _load_locked()
        existed = _sessions.pop(_hash(token), None) is not None
        if existed:
            _save_locked()
    return {"ok": True, "connected": False, "remembered": False,
            "message": "Forgotten. Pair with the code again to reconnect."
                       if existed else "Already forgotten."}


def forget_all():
    """Desktop 'Forget tablets': revoke every remembered pairing."""
    with _lock:
        _load_locked()
        count = len(_sessions)
        _sessions.clear()
        _save_locked()
    return count


def remembered_devices():
    with _lock:
        _load_locked()
        _prune(time.time())
        return sorted({s["device"] for s in _sessions.values()})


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
                "error": "Not connected. Pair once with the code on your computer; after that Jarvis remembers you."}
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
    """Remembered tablets seen recently (last 10 minutes)."""
    now = time.time()
    with _lock:
        _load_locked()
        _prune(now)
        return sorted({s["device"] for s in _sessions.values()
                       if now - s["last_seen"] < 600})


def reset_for_tests(store_path=None):
    """Test helper: point the remembered-devices file at a temp path and
    clear in-memory state (simulates a Jarvis restart when called again
    with the same path: the next call reloads remembered pairings)."""
    global _pairing_code, _last_command, _loaded, _store_path_override
    with _lock:
        if store_path is not None:
            _store_path_override = store_path
        _pairing_code = ""
        _sessions.clear()
        _attempts.clear()
        _last_command = ""
        _loaded = False
