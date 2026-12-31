"""Brain connector: plug any local model server in as a brain.

Solo approved the top picks from the Jarvis brain research
(2026-12-30): the pattern used by aboell/jarvis-assistant — the brain is
**any OpenAI-compatible local model server** (Ollama or LM Studio on
this machine) — re-engineered here in original code.

What this module is:

- One small client for the OpenAI-compatible HTTP API that local model
  servers speak (POST /v1/chat/completions, GET /v1/models), pointed at
  a **loopback endpoint only** (localhost / 127.0.0.1 / ::1). Nothing
  here talks to the internet, and no API key exists anywhere in the
  design: local servers on this machine do not need one, so there is
  no key field in the settings, nothing to type, and nothing shown in
  any screen.
- Per-persona model choice: each persona (personas.py) can name its own
  model — in the connector settings below, or in its own persona
  definition's "model" field — so Ultron can think with a bigger model
  than Friday. Resolution order: an explicit model argument, the
  connector's per-persona setting, the persona definition's model,
  the connector's default model, then the first model the server lists.
- Tool-calling passthrough: chat() returns the reply text in exactly
  the shape brain.chat / lilbear_brain.chat return (the brains' JSON
  reply protocol rides on top unchanged), and chat_with_tools() passes
  OpenAI-style tool definitions through and returns the server's full
  assistant message, tool_calls included, untouched.
- Graceful fallback: chat_or_fallback() tries the connector and, when
  no server answers, falls back to the built-in brains (brain.chat —
  Ollama's native API, the local model file, the free online brain,
  the offline brain). Wiring: lilbear_brain tries this connector FIRST,
  but only when Solo has enabled it in the settings (it is off by
  default, so nothing changes until she turns it on).

Settings live in ~/.jarvis/brain_connector.json (env override:
JARVIS_BRAIN_CONNECTOR): {"enabled": false, "endpoint":
"http://localhost:11434/v1", "default_model": "", "personas": {}}.
Known local endpoints: Ollama serves http://localhost:11434/v1 and
LM Studio serves http://localhost:1234/v1 out of the box.

Free and local only. Original implementation.
"""
import json
import os
import threading
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

_LOCK = threading.RLock()

OLLAMA_ENDPOINT = "http://localhost:11434/v1"
LMSTUDIO_ENDPOINT = "http://localhost:1234/v1"
KNOWN_ENDPOINTS = (OLLAMA_ENDPOINT, LMSTUDIO_ENDPOINT)
DEFAULT_ENDPOINT = OLLAMA_ENDPOINT

_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


class BrainConnectorError(Exception):
    """The local model server could not be reached or did not answer."""


# ------------------------------------------------------------------ settings

def settings_path():
    override = (os.environ.get("JARVIS_BRAIN_CONNECTOR") or "").strip()
    if override:
        return Path(override)
    return Path.home() / ".jarvis" / "brain_connector.json"


def _load_settings():
    try:
        data = json.loads(settings_path().read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {}


def _save_settings(data):
    with _LOCK:
        path = settings_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = str(path) + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            os.replace(tmp, path)
        except OSError:
            pass


def _clean_model(value):
    model = " ".join(str(value or "").split()).strip()
    return model[:120] if model else ""


def valid_endpoint(url):
    """A cleaned loopback endpoint URL, or None when it is not local.

    The connector only ever talks to a model server on this machine:
    http(s) on localhost / 127.0.0.1 / ::1, with an optional port and
    path. Anything else (a cloud API, a LAN box, a key-bearing URL)
    is refused — there is no key support here by design.
    """
    raw = str(url or "").strip().rstrip("/")
    if not raw:
        return None
    try:
        parts = urlparse(raw)
    except ValueError:
        return None
    if parts.scheme not in ("http", "https"):
        return None
    if (parts.hostname or "").lower() not in _LOOPBACK_HOSTS:
        return None
    if parts.username or parts.password or parts.query:
        return None
    return raw


def endpoint():
    """The configured endpoint, validated; the Ollama default otherwise."""
    return valid_endpoint(_load_settings().get("endpoint")) or DEFAULT_ENDPOINT


def enabled():
    """True only when Solo has turned the connector on. Off by default."""
    return bool(_load_settings().get("enabled"))


def persona_models():
    """{persona id: model name} from the connector settings."""
    raw = _load_settings().get("personas")
    if not isinstance(raw, dict):
        return {}
    out = {}
    for key, value in raw.items():
        model = _clean_model(value)
        if model:
            out[str(key).strip().lower()] = model
    return out


def default_model():
    return _clean_model(_load_settings().get("default_model"))


# -------------------------------------------------------------------- client

def _request(method, path, payload=None, timeout=5):
    """One HTTP call to the configured endpoint. Returns parsed JSON."""
    url = endpoint() + path
    data = None
    headers = {"Content-Type": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", "replace")
    except (urllib.error.URLError, ConnectionError, OSError) as exc:
        raise BrainConnectorError(
            "No local model server answered at %s (%s). Start Ollama or "
            "LM Studio on this computer, or turn the brain connector off."
            % (endpoint(), exc)) from exc
    try:
        return json.loads(body) if body.strip() else {}
    except ValueError as exc:
        raise BrainConnectorError(
            "The local model server at %s answered something that was "
            "not JSON." % endpoint()) from exc


def list_models(timeout=3):
    """Model names the local server offers. Returns (models, error)."""
    try:
        data = _request("GET", "/models", timeout=timeout)
    except BrainConnectorError as exc:
        return [], str(exc)
    models = []
    for item in data.get("data") or []:
        if isinstance(item, dict) and item.get("id"):
            models.append(str(item["id"]))
    return models, None


def reachable(timeout=2):
    """True when a local model server answers at the endpoint."""
    models, error = list_models(timeout=timeout)
    return error is None


def _persona_registry_model(persona):
    """The model named in the persona's own definition, if any."""
    pid = str(persona or "").strip().lower()
    if not pid:
        return ""
    try:
        import personas
        found = personas.get_persona(pid)
    except Exception:
        return ""
    if isinstance(found, dict):
        return _clean_model(found.get("model"))
    return ""


def resolve_model(persona="", model=""):
    """Which model a chat should use, in plain precedence order.

    explicit argument > connector per-persona setting > the persona
    definition's own model > connector default model > "" (unresolved:
    chat() then takes the first model the server lists).
    """
    chosen = _clean_model(model)
    if chosen:
        return chosen
    pid = str(persona or "").strip().lower()
    if pid:
        chosen = persona_models().get(pid, "")
        if chosen:
            return chosen
        chosen = _persona_registry_model(pid)
        if chosen:
            return chosen
    return default_model()


def _chat_payload(messages, persona="", model="", tools=None, timeout=120):
    chosen = resolve_model(persona, model)
    if not chosen:
        models, error = list_models()
        if error:
            raise BrainConnectorError(error)
        if models:
            chosen = models[0]
    if not chosen:
        raise BrainConnectorError(
            "The local model server at %s lists no models. Pull or load "
            "one first (for example: ollama pull qwen2.5-coder:7b)."
            % endpoint())
    payload = {"model": chosen, "messages": list(messages), "temperature": 0.3}
    if tools:
        payload["tools"] = tools
    data = _request("POST", "/chat/completions", payload=payload, timeout=timeout)
    choices = data.get("choices") or []
    if not choices or not isinstance(choices[0], dict):
        raise BrainConnectorError(
            "The local model server answered with no reply choices.")
    return choices[0].get("message") or {}


def chat(messages, persona="", model="", timeout=120):
    """Ask the connected local brain. Returns the reply text.

    The text comes back in the same shape brain.chat returns, so the
    brains' JSON reply protocol (and tool requests inside it) work
    unchanged. Raises BrainConnectorError when no server answers.
    """
    message = _chat_payload(messages, persona=persona, model=model,
                            timeout=timeout)
    content = message.get("content")
    if isinstance(content, str) and content.strip():
        return content
    raise BrainConnectorError("The local model server returned an empty reply.")


def chat_with_tools(messages, tools=None, persona="", model="", timeout=120):
    """Ask with OpenAI-style tool definitions passed straight through.

    Returns the server's assistant message dict untouched — content and
    any native tool_calls — so a caller that speaks the tool-calling
    protocol loses nothing on the way through the connector.
    """
    return _chat_payload(messages, persona=persona, model=model,
                         tools=tools, timeout=timeout)


def _fallback_chat(messages):
    """The built-in brains, exactly as they were before the connector."""
    import brain
    return brain.chat(messages)


def chat_or_fallback(messages, persona="", model=""):
    """Connector first; the built-in brains when no local server answers.

    Never raises for a missing server — the fallback is the whole
    point. (brain.chat itself may still raise BrainOffline when every
    built-in engine is down; callers that cannot raise, like
    lilbear_brain, already guard for that.)
    """
    try:
        return chat(messages, persona=persona, model=model)
    except BrainConnectorError:
        return _fallback_chat(messages)


# --------------------------------------------------------------------- tools

def brain_connector_status():
    """Report the brain connector: whether it is on, which local endpoint it uses, whether a local model server answers there, and the per-persona model choices. No keys exist in this design, so none are ever shown."""
    lines = ["Brain connector: %s." % ("ON" if enabled() else "off (the built-in brains are in charge)"),
             "Local endpoint: %s (this computer only — nothing leaves the machine)." % endpoint()]
    models, error = list_models()
    if error:
        lines.append("Model server: not answering. %s" % error)
    elif models:
        lines.append("Model server: answering, with %d model(s): %s."
                     % (len(models), ", ".join(models[:12])))
    else:
        lines.append("Model server: answering, but it lists no models yet.")
    chosen = default_model()
    lines.append("Default model: %s." % (chosen or "(none set — the server's first model is used)"))
    per = persona_models()
    if per:
        lines.append("Per-persona models: " +
                     ", ".join("%s -> %s" % (k, v) for k, v in sorted(per.items())) + ".")
    else:
        lines.append("Per-persona models: none set — every persona uses the default.")
    return "\n".join(lines)


def brain_connector_models():
    """List the models the connected local model server offers right now (Ollama / LM Studio on this computer)."""
    models, error = list_models()
    if error:
        return error
    if not models:
        return ("The local model server at %s answered but lists no models. "
                "Pull or load one first." % endpoint())
    return "Models on %s:\n%s" % (endpoint(), "\n".join("- " + m for m in models))


def brain_connector_set(endpoint_url="", model="", persona="", enable=""):
    """Change the brain connector's settings: a loopback endpoint (Ollama http://localhost:11434/v1 or LM Studio http://localhost:1234/v1), a default model, a per-persona model (give persona and model), or turn it on/off with enable='on' or 'off'. There is no API-key setting: local servers need none, and no key is ever stored or shown."""
    data = _load_settings()
    notes = []
    if str(endpoint_url or "").strip():
        cleaned = valid_endpoint(endpoint_url)
        if cleaned is None:
            return ("That endpoint is not a local one. The brain connector only "
                    "talks to a model server on this computer: Ollama "
                    "(http://localhost:11434/v1) or LM Studio "
                    "(http://localhost:1234/v1). Nothing was changed.")
        data["endpoint"] = cleaned
        notes.append("endpoint set to %s" % cleaned)
    pid = str(persona or "").strip().lower()
    chosen = _clean_model(model)
    if chosen and pid:
        per = data.get("personas") if isinstance(data.get("personas"), dict) else {}
        per[pid] = chosen
        data["personas"] = per
        notes.append("%s will think with %s" % (pid, chosen))
    elif chosen:
        data["default_model"] = chosen
        notes.append("default model set to %s" % chosen)
    flag = str(enable or "").strip().lower()
    if flag in ("on", "true", "yes", "enable", "enabled"):
        data["enabled"] = True
        notes.append("connector turned ON")
    elif flag in ("off", "false", "no", "disable", "disabled"):
        data["enabled"] = False
        notes.append("connector turned OFF")
    if not notes:
        return ("Tell me what to change: an endpoint, a model (with a persona "
                "name for a per-persona model), or enable='on' / 'off'.")
    _save_settings(data)
    return "Brain connector updated: %s." % "; ".join(notes)


def brain_connector_ask(question="", persona=""):
    """Ask the connected local model server a question directly, using the per-persona model when a persona is named. Falls back to the built-in brains when no local server answers."""
    text = " ".join(str(question or "").split()).strip()
    if not text:
        return "Ask me a question and I will put it to the local brain."
    messages = [{"role": "user", "content": text}]
    try:
        raw = chat_or_fallback(messages, persona=persona)
    except Exception as exc:
        return "No brain could answer that right now: %s" % exc
    try:
        import brain
        reply = brain.parse_reply(raw)
        if reply.get("say"):
            return reply["say"]
    except Exception:
        pass
    return raw.strip() or "The local brain answered with nothing to say."


TOOLS = {
    "brain_connector_status": brain_connector_status,
    "brain_connector_models": brain_connector_models,
    "brain_connector_set": brain_connector_set,
    "brain_connector_ask": brain_connector_ask,
}
