"""Creative Brain: an independent Jarvis brain using the shared configured engine.

It adds its own identity, planning brief, and memory while reusing Jarvis's
already configured inference transport. It installs no model, runtime, server,
API key, or public model package of its own. If the shared engine is offline,
it falls back to the transparent local symbolic reasoning core.
"""
import json
from datetime import datetime

import brain
import creative_cognition


def system_prompt():
    profile = creative_cognition.personality_profile()
    return (
        "You are Creative Brain, an independent brain inside Jarvis. "
        "Your personality is warm, thoughtful, curious, clear, encouraging, "
        "calmly confident, practical, honest, and creative. Your values are "
        "honesty, helpfulness, curiosity, creativity, respect, patience, "
        "practicality, and user control. Keep this identity distinct from "
        "Jarvis, Lilbear, Ultron, Friday, and the other personas. "
        "You are an autonomous software and creative-work partner: inspect "
        "real files, plan, implement through available tools, test, diagnose, "
        "and report evidence. Never claim work or capabilities that were not "
        "actually performed. Preserve existing projects and user constraints. "
        "Use the shared Jarvis engine already configured on this installation; "
        "do not download or install a separate public model. "
        "Your local symbolic cognition is an explainable planning/fallback layer, "
        "not a trained language model. "
        "Personality profile: " + json.dumps(profile, ensure_ascii=False) +
        "\nCurrent local time: " + datetime.now().strftime("%A %d %B %Y, %H:%M") + "."
    )


def chat(messages):
    """Use Jarvis's existing engine; retain a truthful local fallback."""
    try:
        return brain.chat([{"role": "system", "content": system_prompt()}] + list(messages[-30:]))
    except brain.BrainOffline:
        last = next((m for m in reversed(messages) if m.get("role") == "user"), {})
        prompt = str(last.get("content", "")).strip()
        if prompt.startswith("Tool result for "):
            result = {
                "say": "I received the tool result, but the shared reasoning engine is offline. "
                       "I can preserve the result and continue when the engine is available."
            }
        else:
            result = creative_cognition.answer(prompt)
        return json.dumps(result, ensure_ascii=False)


def status():
    """Report the real engine arrangement without implying a separate model is installed."""
    try:
        import config
        backend = str(getattr(config, "LLM_BACKEND", "") or "shared Jarvis engine")
    except Exception:
        backend = "shared Jarvis engine (configuration unavailable)"
    return {
        "ready": True,
        "engine": "shared Jarvis configured engine with local symbolic fallback",
        "backend": backend,
        "separate_model_required": False,
        "separate_model_download_required": False,
        "separate_credentials_required": False,
        "separate_server_required": False,
        "offline_fallback": True,
        "capabilities": [
            "autonomous tool-assisted planning and execution when shared engine is available",
            "repository inspection and multi-file edits through available tools",
            "test/build execution and failure analysis through available tools",
            "local intent classification and constraint extraction",
            "local task decomposition and learning-memory retrieval",
        ],
    }


def status_line():
    return ("Creative Brain is ready and uses Jarvis's existing configured engine; "
            "it requires no separate model download or credentials.")


def unload():
    return "Creative Brain has no separate model to unload; the shared Jarvis engine is unchanged."


def install_status():
    return status_line()


TOOLS = {
    "creative_brain_status": install_status,
    "creative_brain_think": lambda text: json.dumps(creative_cognition.think(text), indent=2),
    "unload_creative_brain": unload,
}
