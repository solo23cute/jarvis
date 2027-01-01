"""One conversation turn shared by the Jarvis PC and phone applications.

All personas use one common, Jules-style inspect/plan/implement/test/review
workflow while retaining their own identity and configured brain.
"""
import brain
import lilbear_brain
import creative_brain
import personas
import tools as tool_registry
from brain import BrainOffline, parse_reply
from tools import run_tool
from agent_workflow import AGENT_WORKFLOW_PROMPT

# Register capabilities in the same live registry used by PC and phone.
import creative_commands
tool_registry.TOOLS.update(creative_commands.TOOLS)

MAX_STEPS = 8  # allow a useful multi-tool implementation/test/review cycle


def _system_message(prompt):
    """Apply the same engineering workflow without replacing a persona's identity."""
    return {"role": "system", "content": prompt + "\n\n" + AGENT_WORKFLOW_PROMPT}


def run_turn(user_text, history, emit):
    """Run one request; emit('say', ...) and emit('tool', ...) as work proceeds."""
    history.append({"role": "user", "content": user_text})

    lesson_note = ""
    try:
        import learning_memory
        lesson = learning_memory.note_user_message(user_text)
        if lesson:
            lesson_note = (
                "\nThe user just corrected you; apply this correction now and in future turns: "
                + lesson
            )
    except Exception:
        lesson_note = ""

    try:
        import memory_engine
        memory_engine.note_conversation(user_text)
    except Exception:
        pass
    try:
        import learning_loop
        learning_loop.record_turn(user_text)
    except Exception:
        pass

    for _ in range(MAX_STEPS):
        try:
            active_brain = lilbear_brain.active_brain()
            if active_brain == lilbear_brain.BRAIN_CREATIVE:
                # Creative Brain adds its own identity and uses Jarvis's existing engine.
                raw = creative_brain.chat(history[-30:])
            elif active_brain == lilbear_brain.BRAIN_LILBEAR:
                raw = lilbear_brain.chat([
                    _system_message(lilbear_brain.system_prompt() + lesson_note)
                ] + history[-30:])
            elif personas.active_persona_id() != personas.DEFAULT_PERSONA:
                raw = brain.chat([
                    _system_message(personas.system_prompt() + lesson_note)
                ] + history[-30:])
            else:
                raw = brain.chat([
                    _system_message(brain.system_prompt() + lesson_note)
                ] + history[-30:])
        except BrainOffline:
            emit(
                "say",
                "I cannot reach the configured reasoning engine right now. "
                "I can still handle the supported offline commands, but repository "
                "analysis, complex coding, and autonomous tool work need the shared "
                "engine to be available. I will not pretend those tasks were completed."
            )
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
        history.append({
            "role": "user",
            "content": f"Tool result for {tool}:\n{result}\n"
                       "Continue the plan, inspect the result, and run the next "
                       "necessary verification step. Return the final summary when done."
        })
