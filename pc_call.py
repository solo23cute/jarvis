"""Two-way calls between Jarvis on the PC and Jarvis on the phone.

The phone calls the PC with POST /api/pc/call. The PC window answers, speaks the reply and
calls the phone back with phone_call(). If no window is open (console or browser-only mode),
a background helper answers, speaks the reply and calls the phone back.
"""
import threading


_lock = threading.Lock()
_listeners = []


def subscribe(fn):
    """Register a callback for incoming calls (the PC window does this)."""
    with _lock:
        if fn not in _listeners:
            _listeners.append(fn)


def unsubscribe(fn):
    with _lock:
        if fn in _listeners:
            _listeners.remove(fn)


def receive(call):
    """Deliver a call to the registered window listeners. Returns True when a listener took it."""
    with _lock:
        targets = list(_listeners)
    for fn in targets:
        try:
            fn(call)
        except Exception:
            pass
    return bool(targets)


def answer_in_background(text, call_back=True):
    """Answer a call when no Jarvis window is open: run the request, speak it, call the phone back."""
    def work():
        message = str(text or "").strip() or "Hi, this is Jarvis on your PC. Tell me what to do."
        reply = ""
        try:
            from agent import run_turn
            events = []
            run_turn(message, [], lambda kind, value: events.append((kind, value)))
            said = [str(value) for kind, value in events if kind == "say"]
            reply = " ".join(said).strip() or (str(events[-1][1]) if events else "")
        except Exception as exc:
            reply = "I could not do that right now: " + str(exc)
        if not reply:
            reply = "Done."
        try:
            import call_on_finish
            call_on_finish._record("in", text, reply, "answered (no window open)")
        except Exception:
            pass
        try:
            from voice import speak
            speak(reply)
        except Exception:
            pass
        if call_back:
            try:
                import phone
                phone.phone_call(reply[:1500])
            except Exception:
                pass
    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    return thread
