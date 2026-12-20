"""One conversation turn. Shared by the PC console (main.py) and the phone server (server.py)."""
from brain import BrainOffline, chat, parse_reply, system_prompt
from tools import run_tool

MAX_STEPS = 5  # how many tool calls one request may chain together


def run_turn(user_text, history, emit):
    """Run one request.

    emit(kind, text) receives kind 'say' (Jarvis speaks) or 'tool' (the result of a tool).
    """
    history.append({"role": "user", "content": user_text})
    for _ in range(MAX_STEPS):
        try:
            raw = chat([{"role": "system", "content": system_prompt()}] + history[-30:])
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
