"""Jarvis in-app numbers: one for Jarvis on the PC and one for Jarvis on the phone.

These are call addresses inside Jarvis (shown to you automatically). They use the
555-01xx range reserved for fiction, so they are not real phone lines. Real phone
numbers and cellular calls need a paid phone service and an account.
"""
import hashlib
import socket


def _four(seed):
    n = int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8], 16) % 10000
    return f"{n:04d}"


def pc_number():
    """A stable in-app number for Jarvis on this PC (same number every time)."""
    try:
        host = socket.gethostname()
    except Exception:
        host = "jarvis-pc"
    mac = ""
    try:
        import uuid
        mac = str(uuid.getnode())
    except Exception:
        pass
    return "+1 (555) 011-" + _four("pc:" + host + ":" + mac)


def mobile_number(seed):
    """A stable in-app number for Jarvis on a phone, from any saved seed."""
    return "+1 (555) 010-" + _four("mobile:" + str(seed))
