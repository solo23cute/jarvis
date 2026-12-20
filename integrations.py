"""Integrations: smart-home control through Home Assistant, and a simple plugin system for extra tools.

Home Assistant (optional): set JARVIS_HA_URL and JARVIS_HA_TOKEN (a long-lived access token from your
Home Assistant profile page). Nothing is sent anywhere unless both are set.

Plugins (optional): put .py files in ~/jarvis_plugins (or JARVIS_PLUGINS). Each file defines
TOOLS = {"tool_name": function}. Jarvis adds them to its tool list on start.
"""
import importlib.util
import json
import urllib.error
import urllib.parse
import urllib.request

from config import HA_TOKEN, HA_URL, PLUGIN_DIR

PLUGIN_ERRORS = []
_plugins_loaded = False


# ---------------------------------------------------------------- Home Assistant
def _ha_ready():
    if not HA_URL or not HA_TOKEN:
        return False, ("Home Assistant is not set up. Set JARVIS_HA_URL (for example http://homeassistant.local:8123) "
                       "and JARVIS_HA_TOKEN, then restart Jarvis.")
    return True, ""


def _ha(method, path, payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(HA_URL + path, data=data, method=method, headers={
        "Authorization": f"Bearer {HA_TOKEN}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        body = resp.read().decode("utf-8")
        return json.loads(body) if body else {}


def home_status(entity_id=""):
    """Check smart-home devices through Home Assistant. Leave entity_id empty to list all devices, or give one like 'light.kitchen'."""
    ok, message = _ha_ready()
    if not ok:
        return message
    try:
        if entity_id:
            state = _ha("GET", "/api/states/" + urllib.parse.quote(str(entity_id)))
            return f"{state.get('attributes', {}).get('friendly_name', entity_id)}: {state.get('state')}"
        states = _ha("GET", "/api/states")
        rows = []
        for s in states:
            domain = s["entity_id"].split(".")[0]
            if domain in ("light", "switch", "fan", "cover", "lock", "climate", "sensor", "binary_sensor", "media_player", "scene", "script"):
                name = s.get("attributes", {}).get("friendly_name", s["entity_id"])
                rows.append(f"- {name} ({s['entity_id']}): {s.get('state')}")
        return "Home Assistant devices:\n" + ("\n".join(rows[:60]) if rows else "No devices found.")
    except urllib.error.HTTPError as exc:
        return f"Home Assistant refused the request (HTTP {exc.code}). Check the URL and token."
    except Exception as exc:
        return f"Could not reach Home Assistant at {HA_URL}: {exc}"


def home_control(entity_id, action="turn_on", brightness_pct=None):
    """Control a Home Assistant device. entity_id like 'light.kitchen'; action: turn_on, turn_off or toggle. Optional brightness_pct 0-100 for lights."""
    ok, message = _ha_ready()
    if not ok:
        return message
    entity_id = str(entity_id).strip()
    action = str(action).lower().strip()
    if "." not in entity_id:
        return "Give a full entity_id like 'light.kitchen' or 'switch.coffee_maker'."
    domain = entity_id.split(".")[0]
    if action not in ("turn_on", "turn_off", "toggle"):
        return "action must be turn_on, turn_off or toggle."
    payload = {"entity_id": entity_id}
    if brightness_pct is not None and action == "turn_on":
        try:
            payload["brightness_pct"] = min(100, max(0, int(brightness_pct)))
        except (TypeError, ValueError):
            pass
    try:
        _ha("POST", f"/api/services/{domain}/{action}", payload)
    except urllib.error.HTTPError as exc:
        return f"Home Assistant refused the request (HTTP {exc.code}). Check the entity_id and token."
    except Exception as exc:
        return f"Could not reach Home Assistant at {HA_URL}: {exc}"
    return f"Home Assistant: {action} sent to {entity_id}" + (
        f" at {payload['brightness_pct']}% brightness." if "brightness_pct" in payload else ".")


# ---------------------------------------------------------------- plugins
def load_plugins():
    """Load extra tools from .py files in config.PLUGIN_DIR. Returns {name: function}. Bad plugins are skipped."""
    global _plugins_loaded
    found = {}
    if _plugins_loaded:
        return found
    _plugins_loaded = True
    if not PLUGIN_DIR.exists():
        return found
    for path in sorted(PLUGIN_DIR.glob("*.py")):
        if path.name.startswith("_"):
            continue
        try:
            spec = importlib.util.spec_from_file_location(f"jarvis_plugin_{path.stem}", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            tools = getattr(module, "TOOLS", {})
            if not isinstance(tools, dict):
                raise TypeError("TOOLS must be a dict of name -> function")
            for name, fn in tools.items():
                if callable(fn) and str(name).isidentifier():
                    found[str(name)] = fn
        except Exception as exc:
            PLUGIN_ERRORS.append(f"{path.name}: {exc}")
    return found


def plugin_help():
    """Tell the user which plugins loaded and which failed."""
    if not PLUGIN_DIR.exists():
        return f"No plugin folder yet. Put .py files in {PLUGIN_DIR}."
    plugins = [p.stem for p in sorted(PLUGIN_DIR.glob("*.py")) if not p.name.startswith("_")]
    if not plugins:
        return f"No plugins in {PLUGIN_DIR}."
    text = f"Plugins in {PLUGIN_DIR}: " + ", ".join(plugins) + "."
    if PLUGIN_ERRORS:
        text += " Errors: " + "; ".join(PLUGIN_ERRORS)
    return text


TOOLS = {
    "home_status": home_status,
    "home_control": home_control,
    "list_plugins": plugin_help,
}
