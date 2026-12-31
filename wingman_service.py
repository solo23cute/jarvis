"""Approval-gated bridge from a paired Jarvis phone to the desktop Wingman agent."""
import threading
import time
import desktop_agent

_lock = threading.RLock()
_thread = None
_state = {"status": "idle", "task": "", "last_message": "", "updated_at": 0}


def _say(message):
    with _lock:
        _state["last_message"] = str(message)[:500]
        _state["updated_at"] = time.time()
    try:
        import voice
        voice.speak(str(message)[:500])
    except Exception:
        pass


def status():
    with _lock:
        result = dict(_state)
        result["running"] = bool(_thread and _thread.is_alive())
        return result


def start(task, confirmed=False):
    global _thread
    task = str(task or "").strip()
    if confirmed is not True:
        return {"ok": False, "needsConfirmation": True,
                "error": "Approve this exact Wingman task on the paired phone first."}
    if not task or len(task) > 1000:
        return {"ok": False, "error": "Provide a task between 1 and 1000 characters."}
    with _lock:
        if (_thread and _thread.is_alive()) or desktop_agent.is_running():
            return {"ok": False, "busy": True,
                    "error": "The desktop agent is already working. Stop it before starting Wingman."}
        desktop_agent.stop_event.clear()
        _state.update(status="starting", task=task, last_message="Starting Wingman…",
                      updated_at=time.time())

        def work():
            try:
                with _lock:
                    _state.update(status="running", updated_at=time.time())
                desktop_agent.run_task(task, _say, mode="wingman")
                with _lock:
                    _state.update(status="completed", last_message="Wingman task finished.",
                                  updated_at=time.time())
            except desktop_agent.StopRequested:
                with _lock:
                    _state.update(status="stopped", last_message="Wingman stopped.",
                                  updated_at=time.time())
            except Exception as exc:
                with _lock:
                    _state.update(status="error", last_message="Wingman could not finish: " + str(exc)[:300],
                                  updated_at=time.time())

        _thread = threading.Thread(target=work, name="JarvisWingman", daemon=True)
        _thread.start()
        return {"ok": True, "status": "starting", "task": task}


def stop():
    with _lock:
        if _thread and _thread.is_alive():
            desktop_agent.stop_event.set()
            _state.update(status="stopping", last_message="Stop requested.", updated_at=time.time())
            return {"ok": True, "status": "stopping"}
        return {"ok": True, "status": _state["status"]}
