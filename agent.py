"""One conversation turn. Shared by the PC console (main.py) and the phone server (server.py)."""
from brain import PERSONA, BrainOffline, chat, parse_reply
from config import OLLAMA_MODEL
from tools import run_tool

MAX_STEPS = 5  # how many tool calls one request may chain together


def run_turn(user_text, history, emit):
    """Run one request.

    emit(kind, text) receives kind 'say' (Jarvis speaks) or 'tool' (the result of a tool).
    """
    history.append({"role": "user", "content": user_text})
    for _ in range(MAX_STEPS):
        try:
            raw = chat([{"role": "system", "content": PERSONA}] + history[-30:])
        except BrainOffline:
            emit("say", "My local brain is not running. Start Ollama, then pull a model with "
                 f"ollama pull {OLLAMA_MODEL}, and try again.")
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
