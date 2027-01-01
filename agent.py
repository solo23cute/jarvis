"""One conversation turn. Shared by the PC console (main.py) and the phone server (server.py).

Two brains: turns go to Jarvis's own brain (brain.py) by default, or to the
Lilbear second brain (lilbear_brain.py) when Solo has switched to her with
the switch_brain tool. Both brains speak the same JSON reply protocol, so
nothing downstream changes.
"""
import brain
import lilbear_brain
import creative_brain
import personas
import tools as tool_registry
from brain import BrainOffline, parse_reply
from tools import run_tool

# Register the new capabilities in the same live registry used by both PC and
# phone conversations. Keep the existing UI, voice and brain profiles intact.
import creative_commands
tool_registry.TOOLS.update(creative_commands.TOOLS)

MAX_STEPS = 5  # how many tool calls one request may chain together


def run_turn(user_text, history, emit):
    """Run one request.

    emit(kind, text) receives kind 'say' (Jarvis speaks) or 'tool' (the result of a tool).
    """
    history.append({"role": "user", "content": user_text})
    # Learning memory: a clear spoken correction ("don't call it that,
    # call it this") is saved as a lesson at once, and the brain is told
    # in this very turn's system prompt so it applies immediately.
    lesson_note = ""
    try:
        import learning_memory
        lesson = learning_memory.note_user_message(user_text)
        if lesson:
            lesson_note = ("\nSolo just corrected you, and the correction was saved to your "
                           "learning memory: " + lesson + "\nApply it in this reply and "
                           "from now on, and acknowledge the correction briefly.")
    except Exception:
        lesson_note = ""
    # Memory engine: pull the durable facts out of what Solo just said
    # (per-persona scopes, under the learning memory — its lessons from
    # corrections still win). Guarded: a memory problem never breaks a turn.
    try:
        import memory_engine
        memory_engine.note_conversation(user_text)
    except Exception:
        pass
    # Learning loop: record this request in the local usage traces the
    # loop mines for suggested lessons (learning_loop.py). Her words
    # only, local only, and suggestions are never applied silently.
    try:
        import learning_loop
        learning_loop.record_turn(user_text)
    except Exception:
        pass
    for _ in range(MAX_STEPS):
        try:
            active_brain = lilbear_brain.active_brain()
            if active_brain == lilbear_brain.BRAIN_CREATIVE:
                raw = creative_brain.chat([{"role": "system", "content": creative_brain.system_prompt() + lesson_note}] + history[-30:])
            elif active_brain == lilbear_brain.BRAIN_LILBEAR:
                # Lilbear's chat never raises BrainOffline: she answers with
                # her offline fallback words instead.
                raw = lilbear_brain.chat([{"role": "system", "content": lilbear_brain.system_prompt() + lesson_note}] + history[-30:])
            elif personas.active_persona_id() != personas.DEFAULT_PERSONA:
                # A persona is active: same Jarvis engine and transport,
                # carrying the persona's own prompt (personas.py).
                raw = brain.chat([{"role": "system", "content": personas.system_prompt()}] + history[-30:])
            else:
                raw = brain.chat([{"role": "system", "content": brain.system_prompt() + lesson_note}] + history[-30:])
        except BrainOffline:
            emit("say", "I cannot reach my brain for that request right now. I tried Ollama, the local model, "
                 "the free online brain and the small offline brain. In offline mode I can still set reminders, "
                 "keep to-do and shopping lists, add calendar events, remember facts, tell the time and date, "
                 "tell the weather when internet is on, and build simple apps like a calculator or notes app. "
                 "For bigger jobs, check the internet connection, or run python get_model.py when you have free space.")
            return
        history.append({"role": "assistant", "content": raw})
        reply = parse_reply(raw)
        if reply.get("say"):
            emit("say", reply["say"])
        tool = reply.get("tool")
        if not tool:
            return
        result = run_tool(tool, reply["args"])
        emit("tool", result)
        history.append({"role": "user", "content":
                        f"Tool result for {tool}:\n{result}\nNow give your next JSON reply for the user."})
