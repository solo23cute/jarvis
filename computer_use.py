"""Unified Jarvis adapters for screen understanding, computer use and dictation.

The heavy lifting reuses Jarvis's own desktop_agent.py, jarvis_vision.py and
dictation.py. This module supplies one safe, voice-callable entry point.
"""
import threading
import time

import desktop_agent
import dictation
import jarvis_vision
import voice

_task_lock = threading.Lock()
_task_state = {"running": False, "task": "", "mode": "", "updates": [], "error": ""}
_dictation_lock = threading.Lock()
_dictation_state = {"running": False, "inserted": 0, "error": ""}
_dictation_stop = threading.Event()


def inspect_screen(question):
    """Inspect the current desktop with Jarvis's local vision model and point to a relevant control."""
    prompt = str(question or "").strip()
    if not prompt:
        return "Tell me what you want me to look for on the screen."
    image, scale = jarvis_vision.capture_screen()
    reply = jarvis_vision.ask_screen(prompt, image)
    spoken, point = jarvis_vision.parse_point(reply)
    if point:
        jarvis_vision.show_pointer(round(point["x"] / scale), round(point["y"] / scale), point.get("label", ""))
    return spoken + (f"\nPointed to: {point.get('label') or 'screen location'}." if point else "")


def start_desktop_task(task, mode="guide"):
    """Start a screen-aware desktop task. mode: guide, dry_run or drive."""
    text = str(task or "").strip()
    chosen = str(mode or "guide").strip().lower().replace("-", "_")
    if not text:
        return "Tell me what you want done on the desktop."
    if chosen not in {"guide", "dry_run", "drive"}:
        return "Choose guide, dry_run or drive."
    if not _task_lock.acquire(blocking=False):
        return "Jarvis is already working on a desktop task. Ask for desktop task status or stop it."
    desktop_agent.stop_event.clear()
    _task_state.update({"running": True, "task": text, "mode": chosen, "updates": [], "error": ""})

    def emit(message):
        _task_state["updates"].append(str(message))
        del _task_state["updates"][:-40]

    def worker():
        try:
            desktop_agent.run_task(text, emit, text_mode=False, mode=chosen)
        except desktop_agent.StopRequested:
            emit("Task stopped.")
        except Exception as exc:
            _task_state["error"] = str(exc)
            emit("Task error: " + str(exc))
        finally:
            _task_state["running"] = False
            _task_lock.release()

    threading.Thread(target=worker, name="JarvisDesktopTask", daemon=True).start()
    return f"Started desktop task in {chosen} mode. Ask for desktop task status to follow progress. Press Esc or ask me to stop to interrupt."


def desktop_task_status():
    """Return current desktop task status and recent actions."""
    state = dict(_task_state)
    return (
        f"Running: {state['running']}\nTask: {state['task']}\nMode: {state['mode']}\n"
        + ("Error: " + state["error"] + "\n" if state["error"] else "")
        + "\n".join(state["updates"][-12:])
    )


def stop_desktop_task():
    """Stop the active desktop task immediately."""
    if not _task_state["running"]:
        return "No desktop task is running."
    desktop_agent.stop_event.set()
    return "Stop requested. Jarvis will stop at the next safe action boundary."


def start_dictation(focus_delay=3):
    """Start system-wide dictation in the background. Say 'stop dictation' to finish."""
    if not _dictation_lock.acquire(blocking=False):
        return "Dictation is already running. Say 'stop dictation' or ask me to stop dictation."
    _dictation_stop.clear()
    _dictation_state.update({"running": True, "inserted": 0, "error": ""})

    def say(message):
        _dictation_state["last_message"] = str(message)
        voice.speak(message)

    def worker():
        try:
            _dictation_state["inserted"] = dictation.run_session(
                say=say, focus_delay=max(0, min(10, int(focus_delay))), stop_event=_dictation_stop
            )
        except Exception as exc:
            _dictation_state["error"] = str(exc)
            voice.speak("Dictation stopped because of an error: " + str(exc))
        finally:
            _dictation_state["running"] = False
            _dictation_lock.release()

    threading.Thread(target=worker, name="JarvisDictation", daemon=True).start()
    return "Dictation is starting. Click the destination text field during the focus delay. It uses offline speech recognition by default."


def stop_dictation():
    """Stop a running dictation session."""
    if not _dictation_state["running"]:
        return "Dictation is not running."
    _dictation_stop.set()
    return "Stop requested. Dictation will finish the current listening cycle."


def dictation_status():
    """Show dictation status and inserted phrase count."""
    state = dict(_dictation_state)
    return f"Running: {state['running']}\nInserted phrases: {state['inserted']}\n" + (
        "Error: " + state["error"] if state["error"] else state.get("last_message", "")
    )


def desktop_agent_ecosystem():
    """Summarize researched open-source screen agents and dictation projects and their integration status."""
    return (
        "HeyClicky/Clicky (MIT): screen-aware voice buddy, screenshot context and cursor pointing; Jarvis already has local vision, pointers and guided walkthroughs. "
        "ClickyX (MIT): cross-platform overlay, local computer-use runtime and skill system; architecture reference. "
        "OpenWhispr (MIT): local Whisper/Parakeet, dictation, translation, meetings, diarization and notes; Jarvis currently integrates local-first dictation, not its entire meeting suite. "
        "OpenWhisper (MIT): Whisper.cpp plus local LLM cleanup and cursor paste; Jarvis now uses configured Vosk/faster-whisper/Windows Speech and optional local Ollama cleanup. "
        "Open Skydive by Anil-matcha (MIT): visual computer-use agent, step checks, dry-run and MCP; Jarvis reuses its own desktop agent and safety gates. "
        "openSkydive by ThinkFlowLab (Apache-2.0): cross-platform desktop agent and MCP; architecture reference for future native accessibility adapters. "
        "Opensky (MIT): voice/text desktop control and multilingual workflows; reference. "
        "The early openskydive/skydive and clicky-win repositories have no detected license, so Jarvis does not copy their code. See docs/OPEN-SOURCE-DESKTOP-AGENTS.md for the full curated register and limitations."
    )


def computer_use_capabilities():
    """Explain the computer-use and dictation features available in this Jarvis build."""
    return (
        "Screen understanding: inspect the current screen with Jarvis's local vision model and point to controls. "
        "Desktop operation: plan-only, guide-only or drive mode; click, type, key presses and scrolling; stop with Esc. "
        "Risky actions require separate approval. Dictation: background push-to-talk style session, spoken punctuation, "
        "new lines, undo/delete phrase and clipboard insertion. Offline recognition is preferred; cloud fallback is opt-in. "
        "The current screen helper captures the primary display; multi-monitor and native accessibility-tree support are not yet integrated."
    )


TOOLS = {
    "inspect_screen": inspect_screen,
    "start_desktop_task": start_desktop_task,
    "desktop_task_status": desktop_task_status,
    "stop_desktop_task": stop_desktop_task,
    "start_dictation": start_dictation,
    "stop_dictation": stop_dictation,
    "dictation_status": dictation_status,
    "computer_use_capabilities": computer_use_capabilities,\n    "desktop_agent_ecosystem": desktop_agent_ecosystem,
}
