"""Phone-to-PC link for Jarvis: automatic discovery + one-tap pairing.

How Solo connects (no codes, no typing an IP):

1. DISCOVERY — Jarvis on the PC answers UDP probes and broadcasts an
   announcement on the home WiFi (see server.start_discovery). Jarvis
   Mobile on the PHONE listens for that announcement / sends a probe and
   finds the PC by itself. Zero typing.
2. ONE TAP ON THE PHONE — the phone sends a connect request naming itself
   (a phone, never a tablet).
3. ONE TAP ON THE PC — the PC shows "Allow Solo's phone to connect?" and
   Solo taps Allow once. Only then is a remembered session issued (the
   session store lives in tablet_link, shared with the buried fallback).
4. After that the pair remembers each other: the phone reconnects by
   itself on the same WiFi, even after either side restarts.

The old 6-digit code / manual-IP flow in tablet_link still exists as a
buried fallback for when discovery is blocked (guest WiFi, VPN, …).

Local network only: only private / loopback / link-local addresses can
request, be approved, or poll. Pending requests expire after 2 minutes
and a session token is handed to the phone exactly once.
"""
import json
import secrets
import threading
import time

import tablet_link

DISCOVERY_MAGIC = b"JARVIS_DISCOVER"
DISCOVERY_PORT = 8766    # phone -> PC probes (PC answers)
ANNOUNCE_PORT = 8767     # PC -> phone announcements (PC broadcasts)
REQUEST_TTL_SECONDS = 120
MAX_PENDING_PER_IP = 3

_lock = threading.Lock()
_pending = {}   # request_id -> {"device","ip","created","expires","state","session"}

DEFAULT_DEVICE_NAME = "Solo's phone"


def discovery_payload(pc_name, port):
    """What the PC broadcasts / answers with so a phone can find it.

    Never contains any token or code: finding the PC is not connecting
    to it — connecting still needs Solo's Allow tap on the PC.
    """
    return {"app": "jarvis", "device": "pc", "name": str(pc_name or "PC"),
            "port": int(port), "phoneLink": True, "pairing": "allow"}


def parse_discovery(data):
    """Parse one discovery datagram (probe reply or announcement).

    Returns the payload dict for a real Jarvis PC, else None. Accepts the
    JSON announcement form; the bare magic word is a probe, not a reply,
    so it returns None here.
    """
    try:
        if isinstance(data, (bytes, bytearray)):
            data = data.decode("utf-8")
        payload = json.loads(str(data or ""))
    except Exception:
        return None
    if not isinstance(payload, dict) or payload.get("app") != "jarvis":
        return None
    if not payload.get("phoneLink"):
        return None
    try:
        port = int(payload.get("port") or 0)
    except (TypeError, ValueError):
        return None
    if not (0 < port < 65536):
        return None
    return {"app": "jarvis", "device": "pc",
            "name": str(payload.get("name") or "PC")[:60], "port": port,
            "phoneLink": True, "pairing": "allow"}


def _prune_locked(now):
    dead = [rid for rid, req in _pending.items() if req["expires"] <= now]
    for rid in dead:
        del _pending[rid]


def request_pair(ip, device=DEFAULT_DEVICE_NAME):
    """Phone tapped Connect: register a pending request for the PC's
    Allow prompt. No code, no token yet."""
    if not tablet_link.is_local_address(ip):
        return {"ok": False, "error": "Phone link is local WiFi only."}
    now = time.time()
    name = str(device or DEFAULT_DEVICE_NAME)[:60]
    if "tablet" in name.lower():  # Solo's device is a phone — say phone.
        name = DEFAULT_DEVICE_NAME
    with _lock:
        _prune_locked(now)
        mine = [r for r in _pending.values()
                if r["ip"] == str(ip) and r["state"] == "pending"]
        if len(mine) >= MAX_PENDING_PER_IP:
            return {"ok": False,
                    "error": "Already waiting — tap Allow on your computer."}
        request_id = secrets.token_urlsafe(18)
        _pending[request_id] = {
            "device": name, "ip": str(ip), "created": now,
            "expires": now + REQUEST_TTL_SECONDS,
            "state": "pending", "session": None,
        }
    return {"ok": True, "requestId": request_id, "status": "pending",
            "device": name,
            "message": "Waiting for Solo to tap Allow on the computer…"}


def pending_requests():
    """Unanswered connect requests, oldest first — the PC's Allow list."""
    now = time.time()
    with _lock:
        _prune_locked(now)
        return [{"requestId": rid, "device": req["device"], "ip": req["ip"],
                 "created": req["created"]}
                for rid, req in sorted(_pending.items(),
                                        key=lambda kv: kv[1]["created"])
                if req["state"] == "pending"]


def approve(request_id):
    """PC side: Solo tapped Allow. Issue the remembered session."""
    now = time.time()
    with _lock:
        _prune_locked(now)
        req = _pending.get(str(request_id or ""))
        if not req or req["state"] != "pending":
            return {"ok": False, "error": "That connect request is gone. "
                                          "Tap Connect on your phone again."}
        ip, device = req["ip"], req["device"]
    token = tablet_link.issue_session(ip, device)
    if token is None:
        return {"ok": False, "error": "Phone link is local WiFi only."}
    with _lock:
        req = _pending.get(str(request_id or ""))
        if req is not None:
            req["state"] = "approved"
            req["session"] = token
            req["expires"] = time.time() + REQUEST_TTL_SECONDS
    return {"ok": True, "approved": True, "device": device,
            "message": device + " is connected. Jarvis will remember it — "
                                "it reconnects by itself on this WiFi."}


def deny(request_id):
    """PC side: Solo tapped Don't allow. No session is issued."""
    with _lock:
        req = _pending.get(str(request_id or ""))
        if not req:
            return {"ok": False, "error": "That connect request is gone."}
        req["state"] = "denied"
        req["session"] = None
        req["expires"] = time.time() + REQUEST_TTL_SECONDS
    return {"ok": True, "denied": True}


def request_status(ip, request_id):
    """Phone polls this after tapping Connect. The session token is
    handed over exactly once, only to the same local IP that asked."""
    now = time.time()
    with _lock:
        _prune_locked(now)
        req = _pending.get(str(request_id or ""))
        if not req:
            return {"ok": False, "status": "expired",
                    "error": "That request timed out. Tap Connect again."}
        if req["ip"] != str(ip):
            return {"ok": False, "status": "pending",
                    "error": "Waiting for Solo to tap Allow on the computer…"}
        state = req["state"]
        if state == "approved":
            token, device = req["session"], req["device"]
            del _pending[str(request_id)]  # hand the token over once only
            return {"ok": True, "status": "approved", "session": token,
                    "remembered": True, "device": device,
                    "message": "Connected! Jarvis remembers this phone — "
                               "it reconnects by itself on this WiFi."}
        if state == "denied":
            del _pending[str(request_id)]
            return {"ok": False, "status": "denied",
                    "error": "Solo tapped Don't allow on the computer."}
    return {"ok": True, "status": "pending",
            "message": "Waiting for Solo to tap Allow on the computer…"}


def link_status(ip, token):
    """Truthful HUD status for the PC: is a phone connected right now?"""
    devices = tablet_link.connected_devices()
    remembered = tablet_link.remembered_devices()
    pending = pending_requests()
    if devices:
        text = "Phone connected: " + ", ".join(devices)
    elif pending:
        text = "A phone is asking to connect — tap Allow to let it in."
    elif remembered:
        text = ("Phone not found right now. Jarvis remembers "
                + ", ".join(remembered) + " — it reconnects by itself "
                "when the phone is on this WiFi with Jarvis Mobile open.")
    else:
        text = ("Phone not found. Open Jarvis Mobile on your phone on "
                "this WiFi — it finds this computer by itself, then tap "
                "Connect on the phone and Allow here. No codes.")
    return {"connected": bool(devices), "devices": devices,
            "remembered": remembered, "pending": pending, "text": text}


def reset_for_tests():
    """Test helper: drop all pending requests (sessions live in
    tablet_link and are reset there)."""
    with _lock:
        _pending.clear()
