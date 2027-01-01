"""Creative Brain: Jarvis's original model-free cognitive system.

No model weights, model downloads, API keys, paid inference, Ollama, or
external inference server. The brain is an original symbolic reasoning core
integrated into Jarvis. It is intentionally honest about its limitations.
"""
import json
from datetime import datetime

import creative_cognition

def system_prompt():
    return (
        "You are Creative Brain, an original local cognitive system inside Jarvis. "
        "You use deterministic intent classification, constraint extraction, task "
        "decomposition, and Jarvis's local memory. You do not have a neural language "
        "model. Never claim to have general language-model abilities, browse the web, "
        "run code, or complete actions unless an available Jarvis tool actually did so. "
        "Preserve existing projects and features. Consequential actions require approval. "
        "Current local time: " + datetime.now().strftime("%A %d %B %Y, %H:%M") + "."
    )

def chat(messages):
    """Return the common Jarvis JSON reply protocol using original local reasoning."""
    last = next((m for m in reversed(messages) if m.get("role") == "user"), {})
    prompt = str(last.get("content", "")).strip()
    if not prompt:
        result = {"say": "I'm Creative Brain. Give me a goal and I'll break it into steps."}
    elif prompt.startswith("Tool result for "):
        result = {"say": "I received the tool result. I can help interpret it, but this model-free core cannot independently generate open-ended analysis beyond its local reasoning rules."}
    else:
        result = creative_cognition.answer(prompt)
    return json.dumps(result, ensure_ascii=False)

def status():
    return {
        "ready": True,
        "engine": "original model-free symbolic cognition",
        "model_required": False,
        "model_download_required": False,
        "credentials_required": False,
        "external_server_required": False,
        "offline": True,
        "capabilities": ["intent classification", "constraint extraction",
                         "task decomposition", "local lesson retrieval"],
    }

def status_line():
    return "Creative Brain is ready: original local reasoning core; no model download or network required."

def unload():
    return "Creative Brain has no model to unload; its local reasoning core remains available."

def install_status():
    return status_line()

TOOLS = {"creative_brain_status": install_status, "creative_brain_think": lambda text: json.dumps(creative_cognition.think(text), indent=2), "unload_creative_brain": unload}
