"""Free online brain for the PC: no key, no account, and no disk space needed.

Jarvis asks free keyless AI services when Ollama is not running and the local chat model
is missing (for example on a PC with little free storage). The provider order and the
plain-language error messages were merged in from Clicker — AI Buddy (Pollinations
first, then OVHcloud, then Kilo, then the free-ai group). Answers and rate limits stay
in memory, so Jarvis writes nothing to the disk.
"""
import json
import time
import urllib.error
import urllib.request

USER_AGENT = "Mozilla/5.0 (JarvisFreeBrain; personal use)"

# Free, keyless, OpenAI-compatible text services, tried in order.
# Pollinations is primary (merged from Clicker, whose default free provider it was,
# with its one anonymous model "openai-fast"), then OVHcloud AI Endpoints (also from
# Clicker), then Kilo's free gateway, then the "free-ai" group. No key or account for any.
PROVIDERS = [
    {"id": "pollinations", "url": "https://text.pollinations.ai/openai", "model": "openai-fast", "timeout": 45},
    {"id": "ovh-1", "url": "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1/chat/completions", "model": "gpt-oss-20b", "timeout": 45},
    {"id": "ovh-2", "url": "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1/chat/completions", "model": "Qwen3.5-9B", "timeout": 45},
    {"id": "kilo", "url": "https://ai-gateway.kilo.ai/api/v1/chat/completions", "model": "kilo-auto/free", "timeout": 45},
    {"id": "kilo-solar", "url": "https://ai-gateway.kilo.ai/api/v1/chat/completions", "model": "upstage/solar-mini-4-5-free", "timeout": 45},
    {"id": "freeai-1", "url": "https://api.apiaifree.com/v1/chat/completions", "model": "free-ai", "timeout": 20},
    {"id": "freeai-2", "url": "https://api.freeapikeyllm.com/v1/chat/completions", "model": "free-ai", "timeout": 20},
    {"id": "freeai-3", "url": "https://api.apillmfree.com/v1/chat/completions", "model": "free-ai", "timeout": 20},
    {"id": "freeai-4", "url": "https://api.keyapiaifree.com/v1/chat/completions", "model": "free-ai", "timeout": 20},
    {"id": "freeai-5", "url": "https://api.freeapillm.com/v1/chat/completions", "model": "free-ai", "timeout": 20},
]

# Plain-language errors (merged from Clicker): say what happened and what to do,
# never a raw status code or service jargon.
BUSY_MESSAGE = "The free chat services are busy right now. Give it a minute and try again."
OFFLINE_MESSAGE = "I can't reach the internet right now. Check the connection and try again."
TROUBLE_MESSAGE = "The free chat services are having trouble right now. Try again in a little while."

CACHE_TTL = 10 * 60          # seconds an answer stays in memory
CACHE_MAX = 24
_cache = {}                  # key -> (text, saved_at)
_cooldown = {}               # provider id -> time when it can be used again


def _reply_text(status, body, provider):
    if not (200 <= status < 300) or not body:
        return ""
    try:
        data = json.loads(body)
        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") if isinstance(choice, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if content is None and isinstance(choice, dict):
            content = choice.get("text")
        if isinstance(content, str) and content.strip():
            return content.strip()
        return ""
    except (ValueError, AttributeError, TypeError):
        # Pollinations can answer with plain text.
        if provider["id"] == "pollinations" and not body.lstrip().lower().startswith(("<!doctype", "<html")):
            return body.strip()
        return ""


def _post(provider, messages):
    payload = {"messages": messages, "temperature": 0.4}
    if provider["model"]:
        payload["model"] = provider["model"]
    request = urllib.request.Request(
        provider["url"], data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=provider["timeout"]) as response:
            return response.status, response.read().decode("utf-8", "replace"), response.headers.get("Retry-After", "")
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read().decode("utf-8", "replace")
        except Exception:
            body = ""
        retry_after = exc.headers.get("Retry-After", "") if exc.headers else ""
        return exc.code, body, retry_after
    except Exception:
        return 0, "", ""


def _cooldown_seconds(body, retry_after):
    text = str(retry_after or "").strip()
    if text.isdigit():
        return max(1, int(text))
    low = str(body or "").lower()
    if "per day" in low or "daily" in low or "resets" in low:
        return 3600
    return 30


def ask(messages):
    """Ask the free online brain. Returns the reply text, or raises RuntimeError."""
    key = ""
    for message in reversed(messages):
        if message.get("role") == "user":
            key = str(message.get("content", ""))[:4000]
            break
    if not key:
        key = json.dumps(messages)[:4000]
    hit = _cache.get(key)
    if hit and time.time() - hit[1] < CACHE_TTL:
        return hit[0]
    now = time.time()
    usable = [p for p in PROVIDERS if _cooldown.get(p["id"], 0) <= now]
    last_error = BUSY_MESSAGE
    for provider in usable:
        status, body, retry_after = _post(provider, messages)
        # Pollinations sometimes renames its one free model (merged from Clicker):
        # if it complains about the model name, flip openai <-> openai-fast and try once more.
        if (provider["id"] == "pollinations" and status in (400, 404)
                and "model" in str(body or "").lower()):
            flipped = dict(provider)
            flipped["model"] = "openai" if provider["model"] != "openai" else "openai-fast"
            status, body, retry_after = _post(flipped, messages)
        text = _reply_text(status, body, provider)
        if text:
            _cache[key] = (text, time.time())
            while len(_cache) > CACHE_MAX:
                _cache.pop(next(iter(_cache)))
            return text
        if status == 0:
            last_error = OFFLINE_MESSAGE
            continue
        if status in (402, 429, 503):
            _cooldown[provider["id"]] = time.time() + _cooldown_seconds(body, retry_after)
            last_error = BUSY_MESSAGE
        else:
            last_error = TROUBLE_MESSAGE
    raise RuntimeError(last_error)
