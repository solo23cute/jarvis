"""Personal assistant features: memory, reminders, to-do and shopping lists, calendar, weather,
web search, Wikipedia, news, daily briefing, meal log, message drafts and file search.

All data is saved as simple JSON files in config.ASSISTANT_DIR (default ~/jarvis_assistant).
Weather, search and Wikipedia use free public services with no account or API key.
"""
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, time, timedelta
from pathlib import Path

from config import ASSISTANT_DIR, LOCATION, WORKSPACE

USER_AGENT = "Mozilla/5.0 (JarvisAssistant; personal use)"
_weekdays = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6}
_weather_codes = {
    0: "clear sky", 1: "mostly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "freezing fog",
    51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 56: "freezing drizzle", 57: "freezing drizzle",
    61: "light rain", 63: "rain", 65: "heavy rain", 66: "freezing rain", 67: "freezing rain",
    71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains", 80: "light showers", 81: "showers",
    82: "heavy showers", 85: "snow showers", 86: "heavy snow showers", 95: "thunderstorm",
    96: "thunderstorm with hail", 99: "thunderstorm with heavy hail",
}


# ---------------------------------------------------------------- storage
def _path(name):
    ASSISTANT_DIR.mkdir(parents=True, exist_ok=True)
    return ASSISTANT_DIR / f"{name}.json"


def _load(name):
    path = _path(name)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []


def _save(name, data):
    _path(name).write_text(json.dumps(data, indent=2), encoding="utf-8")


def _next_id(items):
    return max((int(i.get("id", 0)) for i in items), default=0) + 1


def _now():
    return datetime.now().replace(microsecond=0)


def _parse_when(when):
    """Turn 'in 10 minutes', 'tomorrow 9:00', 'friday 17:30' or '2026-12-24 18:00' into a datetime."""
    text = str(when).strip().lower()
    now = _now()
    # Relative: in 10 minutes / in 2 hours / in 1 day 2 hours
    rel = re.fullmatch(r"in\s+(.+)", text)
    if rel:
        parts = re.findall(r"(\d+(?:\.\d+)?)\s*(seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h|days?|d|weeks?|w)\b", rel.group(1))
        if parts:
            delta = timedelta()
            for value, unit in parts:
                value = float(value)
                if unit.startswith("s"):
                    delta += timedelta(seconds=value)
                elif unit.startswith("m"):
                    delta += timedelta(minutes=value)
                elif unit.startswith("h"):
                    delta += timedelta(hours=value)
                elif unit.startswith("d"):
                    delta += timedelta(days=value)
                else:
                    delta += timedelta(weeks=value)
            if delta.total_seconds() > 0:
                return (now + delta).replace(microsecond=0)
    # ISO or common date formats
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            parsed = datetime.strptime(text, fmt)
            if fmt in ("%Y-%m-%d", "%d/%m/%Y"):  # date only: default 09:00, or next year if past
                parsed = parsed.replace(hour=9, minute=0)
                if parsed < now:
                    parsed = parsed.replace(year=parsed.year + 1)
            return parsed
        except ValueError:
            continue
    # Words: today, tomorrow, tonight, weekday names, with an optional time
    day = None
    rest = text
    for word, offset in (("today", 0), ("tonight", 0), ("tomorrow", 1), ("day after tomorrow", 2)):
        if text.startswith(word):
            day = now.date() + timedelta(days=offset)
            rest = text[len(word):].strip(" ,")
            break
    if day is None:
        for word, index in _weekdays.items():
            if text.startswith(word):
                days_ahead = (index - now.weekday()) % 7 or 7
                day = now.date() + timedelta(days=days_ahead)
                rest = text[len(word):].strip(" ,")
                break
    hour = minute = None
    tm = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", rest) if rest else None
    if tm:
        hour, minute = int(tm.group(1)), int(tm.group(2) or 0)
        if tm.group(3) == "pm" and hour < 12:
            hour += 12
        if tm.group(3) == "am" and hour == 12:
            hour = 0
    if day is not None:
        if hour is None:
            hour = 20 if text.startswith("tonight") else 9
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError(f"I could not read the time in '{when}'.")
        result = datetime.combine(day, time(hour, minute))
        if result <= now and text.startswith("today"):
            result += timedelta(days=1)
        return result
    if hour is not None and 0 <= hour <= 23 and 0 <= minute <= 59:
        result = datetime.combine(now.date(), time(hour, minute))
        if result <= now:
            result += timedelta(days=1)
        return result
    raise ValueError(f"I could not read the time '{when}'. Try 'in 10 minutes', 'tomorrow 9:00' or '2026-12-24 18:00'.")


def _fmt(dt_text):
    """Show an ISO time in a friendly form, for example 'Sun 20 Dec, 09:00'."""
    try:
        dt = datetime.fromisoformat(dt_text)
    except (TypeError, ValueError):
        return str(dt_text)
    return dt.strftime("%a %d %b %Y, %H:%M")


def _http(url, data=None, headers=None, timeout=12):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


# ---------------------------------------------------------------- memory
def remember(fact):
    """Save a fact or preference about you in long-term memory, so Jarvis remembers it in future chats. Example: remember('my favourite editor is VS Code')."""
    fact = str(fact).strip()
    if not fact:
        return "Nothing to remember."
    facts = _load("memory")
    if any(f["text"].lower() == fact.lower() for f in facts):
        return f"I already remember: {fact}"
    facts.append({"id": _next_id(facts), "text": fact, "saved": _now().isoformat(timespec="seconds")})
    _save("memory", facts)
    return f"Remembered: {fact}"


def recall(query=""):
    """Search long-term memory. Empty query lists everything Jarvis remembers."""
    facts = _load("memory")
    q = str(query).strip().lower()
    if q:
        words = q.split()
        hits = [f for f in facts if any(w in f["text"].lower() for w in words)]
    else:
        hits = facts
    if not hits:
        return "I do not remember anything about that yet. Tell me with remember(...)."
    return "I remember:\n" + "\n".join(f"- [{f['id']}] {f['text']}" for f in hits)


def forget(fact_or_id):
    """Forget a saved memory. Give the fact text or its number from recall()."""
    facts = _load("memory")
    key = str(fact_or_id).strip().lower()
    keep = [f for f in facts if str(f["id"]) != key and key not in f["text"].lower()]
    removed = len(facts) - len(keep)
    if not removed:
        return "Nothing matched, so I forgot nothing."
    _save("memory", keep)
    return f"Forgot {removed} memory item(s)."


def memory_summary():
    """Short memory text for the brain prompt, so Jarvis knows the user without calling a tool."""
    facts = _load("memory")
    if not facts:
        return ""
    return "\n".join(f"- {f['text']}" for f in facts[-30:])


# ---------------------------------------------------------------- reminders
def add_reminder(text, when):
    """Set a reminder. 'when' can be 'in 10 minutes', 'tomorrow 9:00', 'friday 17:30' or '2026-12-24 18:00'. Example: add_reminder('call mum', 'tomorrow 18:00')."""
    try:
        due = _parse_when(when)
    except ValueError as exc:
        return str(exc)
    if due <= _now():
        return f"{_fmt(due.isoformat())} is in the past. Give a future time, for example 'in 10 minutes' or 'tomorrow 9:00'."
    reminders = _load("reminders")
    item = {"id": _next_id(reminders), "text": str(text).strip(), "due": due.isoformat(timespec="seconds"),
            "created": _now().isoformat(timespec="seconds"), "notified": False, "pc_spoken": False}
    reminders.append(item)
    _save("reminders", reminders)
    left = due - _now()
    mins = int(left.total_seconds() // 60)
    return f"Reminder #{item['id']} set for {_fmt(item['due'])} (in {mins} minutes): {item['text']}"


def list_reminders():
    """List your upcoming reminders."""
    reminders = sorted(_load("reminders"), key=lambda r: r["due"])
    now = _now().isoformat(timespec="seconds")
    upcoming = [r for r in reminders if r["due"] >= now]
    if not upcoming:
        return "No upcoming reminders."
    return "Upcoming reminders:\n" + "\n".join(f"- [{r['id']}] {_fmt(r['due'])}: {r['text']}" for r in upcoming)


def cancel_reminder(reminder_id):
    """Cancel a reminder by its number from list_reminders()."""
    reminders = _load("reminders")
    keep = [r for r in reminders if str(r["id"]) != str(reminder_id).strip()]
    if len(keep) == len(reminders):
        return f"No reminder #{reminder_id}."
    _save("reminders", keep)
    return f"Cancelled reminder #{reminder_id}."


def _finish_reminder(reminders, item, now_iso, keep_for=timedelta(days=1)):
    """Drop reminders that are done and old, so the list stays small."""
    return [r for r in reminders
            if r["due"] >= now_iso or r is item or (r.get("notified") and r.get("pc_spoken"))]


def take_due_reminders(client="web"):
    """Return reminders that are due and not yet announced to 'web' (phone/browser) or 'pc' (console/voice)."""
    reminders = _load("reminders")
    now = _now()
    now_iso = now.isoformat(timespec="seconds")
    due = [r for r in reminders if r["due"] <= now_iso]
    out = []
    changed = False
    for r in due:
        late = now - datetime.fromisoformat(r["due"])
        if client == "web":
            if not r.get("notified"):
                if late <= timedelta(minutes=10):  # skip stale reminders from hours ago
                    out.append(r)
                r["notified"] = True
                changed = True
        else:
            if not r.get("pc_spoken"):
                if late <= timedelta(minutes=10):
                    out.append(r)
                r["pc_spoken"] = True
                changed = True
    keep = [r for r in reminders if r["due"] > now_iso or not (r.get("notified") and r.get("pc_spoken"))
            or r["due"] >= (now - timedelta(days=1)).isoformat(timespec="seconds")]
    if changed or len(keep) != len(reminders):
        _save("reminders", keep)
    return out


# ---------------------------------------------------------------- to-do and shopping lists
def add_todo(task):
    """Add a task to your to-do list."""
    todos = _load("todos")
    item = {"id": _next_id(todos), "text": str(task).strip(), "done": False, "created": _now().isoformat(timespec="seconds")}
    todos.append(item)
    _save("todos", todos)
    return f"Added to-do #{item['id']}: {item['text']}"


def list_todos(include_done=False):
    """List your to-do items. Set include_done=True to also show finished ones."""
    todos = _load("todos")
    shown = todos if include_done else [t for t in todos if not t["done"]]
    if not shown:
        return "Your to-do list is empty." if not todos else "All to-dos are done."
    return "To-do list:\n" + "\n".join(
        f"- [{t['id']}] {'x' if t['done'] else ' '} {t['text']}" for t in shown)


def complete_todo(todo_id):
    """Mark a to-do item as done by its number."""
    todos = _load("todos")
    for t in todos:
        if str(t["id"]) == str(todo_id).strip():
            t["done"] = True
            _save("todos", todos)
            return f"Done: {t['text']}"
    return f"No to-do #{todo_id}."


def remove_todo(todo_id):
    """Delete a to-do item by its number."""
    todos = _load("todos")
    keep = [t for t in todos if str(t["id"]) != str(todo_id).strip()]
    if len(keep) == len(todos):
        return f"No to-do #{todo_id}."
    _save("todos", keep)
    return f"Deleted to-do #{todo_id}."


def add_shopping(item):
    """Add an item to your shopping list."""
    items = _load("shopping")
    entry = {"id": _next_id(items), "text": str(item).strip(), "bought": False}
    items.append(entry)
    _save("shopping", items)
    return f"Added to shopping list #{entry['id']}: {entry['text']}"


def list_shopping(include_bought=False):
    """Show your shopping list."""
    items = _load("shopping")
    shown = items if include_bought else [i for i in items if not i["bought"]]
    if not shown:
        return "Your shopping list is full or empty."
    return "Shopping list:\n" + "\n".join(
        f"- [{i['id']}] {i['text']}{' (bought)' if i['bought'] else ''}" for i in shown)


def bought_shopping(item_id):
    """Mark a shopping list item as bought by its number."""
    items = _load("shopping")
    for i in items:
        if str(i["id"]) == str(item_id).strip():
            i["bought"] = True
            _save("shopping", items)
            return f"Marked as bought: {i['text']}"
    return f"No shopping item #{item_id}."


def clear_shopping():
    """Remove all bought items from the shopping list."""
    items = _load("shopping")
    keep = [i for i in items if not i["bought"]]
    removed = len(items) - len(keep)
    _save("shopping", keep)
    return f"Removed {removed} bought item(s)."


# ---------------------------------------------------------------- calendar
def calendar_add(title, when, duration_minutes=60, notes=""):
    """Add a calendar event. 'when' can be 'tomorrow 14:00', 'friday 09:30' or '2026-12-24 18:00'. Warns about clashes with other events."""
    try:
        start = _parse_when(when)
    except ValueError as exc:
        return str(exc)
    try:
        duration = max(5, int(duration_minutes))
    except (TypeError, ValueError):
        duration = 60
    end = start + timedelta(minutes=duration)
    events = _load("calendar")
    clashes = [e for e in events
               if datetime.fromisoformat(e["start"]) < end and start < datetime.fromisoformat(e["end"])]
    item = {"id": _next_id(events), "title": str(title).strip(), "start": start.isoformat(timespec="seconds"),
            "end": end.isoformat(timespec="seconds"), "notes": str(notes or "").strip()}
    events.append(item)
    _save("calendar", sorted(events, key=lambda e: e["start"]))
    message = f"Event #{item['id']}: '{item['title']}' on {_fmt(item['start'])} to {end.strftime('%H:%M')}."
    if clashes:
        message += " Warning, it overlaps with: " + "; ".join(f"'{c['title']}' at {_fmt(c['start'])}" for c in clashes)
    return message


def agenda(days=7):
    """Show upcoming calendar events for the next number of days (default 7)."""
    events = _load("calendar")
    now = _now()
    try:
        days = max(1, int(days))
    except (TypeError, ValueError):
        days = 7
    limit = now + timedelta(days=days)
    upcoming = [e for e in events if now - timedelta(minutes=1) <= datetime.fromisoformat(e["start"]) <= limit]
    if not upcoming:
        return f"No events in the next {days} day(s)."
    return f"Agenda for the next {days} day(s):\n" + "\n".join(
        f"- [{e['id']}] {_fmt(e['start'])} to {datetime.fromisoformat(e['end']).strftime('%H:%M')}: {e['title']}"
        + (f" ({e['notes']})" if e.get("notes") else "") for e in sorted(upcoming, key=lambda e: e["start"]))


def calendar_delete(event_id):
    """Delete a calendar event by its number from agenda()."""
    events = _load("calendar")
    keep = [e for e in events if str(e["id"]) != str(event_id).strip()]
    if len(keep) == len(events):
        return f"No event #{event_id}."
    _save("calendar", keep)
    return f"Deleted event #{event_id}."


# ---------------------------------------------------------------- location, weather, time
_location_cache = None


def my_location():
    """Find your city, region, country, timezone and coordinates. Uses JARVIS_LOCATION if set, otherwise detects from the internet connection."""
    global _location_cache
    if _location_cache:
        return _location_cache
    if LOCATION:
        geo = _geocode(LOCATION)
        if geo:
            _location_cache = geo
            return geo
    data = json.loads(_http("http://ip-api.com/json/?fields=status,city,regionName,country,lat,lon,timezone"))
    if data.get("status") != "success":
        raise RuntimeError("Could not detect your location. Set JARVIS_LOCATION, for example 'London, UK'.")
    _location_cache = {"name": data["city"], "region": data.get("regionName", ""), "country": data.get("country", ""),
                       "lat": data["lat"], "lon": data["lon"], "timezone": data.get("timezone", "")}
    return _location_cache


def _geocode(place):
    place = str(place).strip()
    # Try the full text first, then just the city part of 'London, UK' or 'Paris France'.
    candidates = [place] + [part.strip() for part in re.split(r"[,/]", place) if part.strip()]
    for name in candidates:
        try:
            query = urllib.parse.urlencode({"name": name, "count": 1, "language": "en", "format": "json"})
            data = json.loads(_http("https://geocoding-api.open-meteo.com/v1/search?" + query))
        except Exception:
            return None
        results = data.get("results") or []
        if results:
            r = results[0]
            return {"name": r["name"], "region": r.get("admin1", ""), "country": r.get("country", ""),
                    "lat": r["latitude"], "lon": r["longitude"], "timezone": r.get("timezone", "")}
    return None


def current_time():
    """Tell the current date, time and timezone of your location."""
    now = _now()
    try:
        loc = my_location()
        tz = loc.get("timezone") or ""
        name = f"{loc['name']}, {loc['country']}"
    except Exception:
        tz, name = "local time", "your computer"
    return f"{now.strftime('%A %d %B %Y, %H:%M')} ({tz}) at {name}."


def weather(city="", days=1):
    """Get the current weather and forecast. Leave city empty for your location (JARVIS_LOCATION). days is 1 to 7."""
    try:
        days = min(7, max(1, int(days)))
    except (TypeError, ValueError):
        days = 1
    try:
        loc = _geocode(city) if city else my_location()
    except Exception as exc:
        return f"Weather lookup failed: {exc}"
    if not loc:
        return f"I could not find a place called '{city}'."
    params = urllib.parse.urlencode({
        "latitude": loc["lat"], "longitude": loc["lon"],
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "forecast_days": days, "timezone": "auto",
    })
    try:
        data = json.loads(_http("https://api.open-meteo.com/v1/forecast?" + params))
    except Exception as exc:
        return f"Weather service is not reachable: {exc}"
    cur = data.get("current", {})
    place = f"{loc['name']}, {loc['country']}"
    lines = [f"Weather for {place}: {_weather_codes.get(cur.get('weather_code'), 'unknown')}, "
             f"{cur.get('temperature_2m')} C (feels like {cur.get('apparent_temperature')} C), "
             f"humidity {cur.get('relative_humidity_2m')}%, wind {cur.get('wind_speed_10m')} km/h."]
    daily = data.get("daily", {})
    for i, day in enumerate(daily.get("time", [])[:days]):
        lines.append(f"{day}: {_weather_codes.get(daily['weather_code'][i], 'unknown')}, "
                     f"{daily['temperature_2m_min'][i]} to {daily['temperature_2m_max'][i]} C, "
                     f"rain chance {daily['precipitation_probability_max'][i]}%")
    lines.append(_what_to_wear(cur, daily))
    return "\n".join(lines)


def _what_to_wear(current, daily):
    """One plain line of advice: jacket, umbrella, or neither."""
    tips = []
    try:
        feels = float(current.get("apparent_temperature"))
    except (TypeError, ValueError):
        feels = None
    temps = []
    for key in ("temperature_2m_min", "temperature_2m_max"):
        values = daily.get(key) or []
        if values and values[0] is not None:
            try:
                temps.append(float(values[0]))
            except (TypeError, ValueError):
                pass
    low = min(temps) if temps else feels
    if feels is not None:
        if feels <= 0:
            tips.append("It is freezing. Wear a heavy coat, gloves and a hat.")
        elif feels < 10:
            tips.append("It is cold. You need a warm jacket.")
        elif feels < 18:
            tips.append("It is cool. Take a light jacket or hoodie.")
        elif feels >= 30:
            tips.append("It is hot. Wear light clothes and drink water.")
    if low is not None and low < 10 and not any("cold" in tip or "freezing" in tip for tip in tips):
        tips.append("It gets cold later. Take a jacket.")
    rain = 0
    probs = daily.get("precipitation_probability_max") or []
    if probs and probs[0] is not None:
        try:
            rain = int(probs[0])
        except (TypeError, ValueError):
            rain = 0
    code = current.get("weather_code")
    if rain >= 40 or (isinstance(code, int) and 50 <= code < 70):
        tips.append("Take an umbrella. Rain is likely.")
    elif rain >= 20:
        tips.append("There is a small chance of rain. A light umbrella or hood is handy.")
    return "Advice: " + (" ".join(tips) if tips else "No jacket or umbrella needed. Enjoy your day.")


# ---------------------------------------------------------------- web search, Wikipedia, news
def _clean(text):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", str(text or ""))).strip()


def _bing_rss(query, limit):
    url = "https://www.bing.com/search?" + urllib.parse.urlencode({"format": "rss", "q": query, "count": limit * 2})
    root = ET.fromstring(_http(url))
    results = []
    for item in root.iter("item"):
        results.append((_clean(item.findtext("title")), (item.findtext("link") or "").strip(), _clean(item.findtext("description"))))
        if len(results) >= limit:
            break
    return results


def _ddg_lite(query, limit):
    url = "https://lite.duckduckgo.com/lite/?" + urllib.parse.urlencode({"q": query})
    html = _http(url).decode("utf-8", "replace")
    links = re.findall(r'<a[^>]*class="result-link"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html, re.S)
    snippets = re.findall(r'class="result-snippet"[^>]*>(.*?)</td>', html, re.S)
    return [(_clean(title), urllib.parse.unquote(url), _clean(snippets[i]) if i < len(snippets) else "")
            for i, (url, title) in enumerate(links[:limit])]


def web_search(query, max_results=5):
    """Search the web for a query and return the top results (title, link, summary). Uses free Bing RSS, with DuckDuckGo as backup."""
    query = str(query).strip()
    if not query:
        return "Give me something to search for."
    try:
        limit = min(10, max(1, int(max_results)))
    except (TypeError, ValueError):
        limit = 5
    errors = []
    for name, fn in (("Bing", _bing_rss), ("DuckDuckGo", _ddg_lite)):
        try:
            results = fn(query, limit)
            if results:
                return f"Web results for '{query}':\n" + "\n".join(
                    f"{i}. {title}\n   {url}\n   {snippet[:220]}" for i, (title, url, snippet) in enumerate(results, 1))
        except Exception as exc:
            errors.append(f"{name}: {exc}")
    return "Web search did not return results (" + "; ".join(errors) + ")."


def wikipedia(topic):
    """Look up a topic on Wikipedia and return a short summary."""
    topic = str(topic).strip()
    if not topic:
        return "Which topic should I look up?"
    headers = {"User-Agent": "JarvisAssistant/1.0 (personal assistant)"}
    title = topic.replace(" ", "_")
    try:
        data = json.loads(_http("https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(title), headers=headers))
        if data.get("extract"):
            return f"{data['title']}: {data['extract']}\n{data.get('content_urls', {}).get('desktop', {}).get('page', '')}"
    except Exception:
        pass
    try:  # search for the closest article title
        query = urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": topic, "format": "json", "srlimit": 1})
        hits = json.loads(_http("https://en.wikipedia.org/w/api.php?" + query, headers=headers))
        found = hits.get("query", {}).get("search", [])
        if not found:
            return f"No Wikipedia article found for '{topic}'."
        page = found[0]["title"].replace(" ", "_")
        data = json.loads(_http("https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(page), headers=headers))
        return f"{data['title']}: {data.get('extract', '')}\n{data.get('content_urls', {}).get('desktop', {}).get('page', '')}"
    except Exception as exc:
        return f"Wikipedia lookup failed: {exc}"


def news(topic="", max_results=5):
    """Get the latest news headlines, or news about a topic. Uses Google News RSS (free, no key)."""
    try:
        limit = min(10, max(1, int(max_results)))
    except (TypeError, ValueError):
        limit = 5
    query = urllib.parse.urlencode({"q": topic or "top stories", "hl": "en-US", "gl": "US", "ceid": "US:en"})
    try:
        root = ET.fromstring(_http("https://news.google.com/rss/search?" + query))
    except Exception as exc:
        return f"News is not reachable right now: {exc}"
    items = root.findall(".//item")[:limit]
    if not items:
        return "No news found for that topic."
    lines = [f"News{' about ' + topic if topic else ''}:"]
    for it in items:
        source = it.findtext("source") or ""
        lines.append(f"- {_clean(it.findtext('title'))}" + (f" ({source})" if source else "") + f"\n  {(it.findtext('link') or '').strip()}")
    return "\n".join(lines)


# ---------------------------------------------------------------- briefing, meals, drafts, notes
def daily_briefing():
    """Give a daily briefing: date and time, weather, calendar events, reminders, to-do and shopping lists."""
    parts = [current_time()]
    try:
        parts.append(weather())
    except Exception as exc:
        parts.append(f"Weather unavailable: {exc}")
    parts.append(agenda(3))
    parts.append(list_reminders())
    parts.append(list_todos())
    parts.append(list_shopping())
    today = _now().date().isoformat()
    meals = [m for m in _load("meals") if m.get("date") == today]
    if meals:
        parts.append(f"Meals today: {len(meals)} logged, {sum(m.get('calories', 0) for m in meals)} calories.")
    return "\n\n".join(parts)


def log_meal(description, calories=0):
    """Log a meal for today's nutrition tracking, for example log_meal('chicken salad', 450)."""
    try:
        calories = int(calories or 0)
    except (TypeError, ValueError):
        calories = 0
    meals = _load("meals")
    meals.append({"id": _next_id(meals), "text": str(description).strip(), "calories": max(0, calories),
                  "date": _now().date().isoformat(), "time": _now().strftime("%H:%M")})
    _save("meals", meals)
    today = _now().date().isoformat()
    total = sum(m["calories"] for m in meals if m["date"] == today)
    return f"Logged: {description} ({calories} calories). Today's total: {total} calories."


def nutrition_today():
    """Show the meals logged today and the total calories."""
    today = _now().date().isoformat()
    meals = [m for m in _load("meals") if m.get("date") == today]
    if not meals:
        return "No meals logged today."
    return "Meals today:\n" + "\n".join(f"- {m['time']} {m['text']} ({m['calories']} calories)" for m in meals) + \
        f"\nTotal: {sum(m['calories'] for m in meals)} calories."


def draft_message(recipient, subject, body, channel="email"):
    """Write a draft email or message and save it in the drafts folder. It is NOT sent; you review and send it yourself. channel: email or message."""
    folder = ASSISTANT_DIR / "drafts"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = _now().strftime("%Y%m%d-%H%M%S")
    slug = re.sub(r"[^a-z0-9]+", "-", str(subject or "draft").lower()).strip("-")[:40] or "draft"
    if str(channel).lower() == "email":
        path = folder / f"{stamp}-{slug}.eml"
        text = (f"To: {recipient}\r\nSubject: {subject}\r\n\r\n{body}\r\n")
    else:
        path = folder / f"{stamp}-{slug}.txt"
        text = f"To: {recipient}\n\n{body}\n"
    path.write_text(text, encoding="utf-8")
    return f"Saved draft ({channel}) for {recipient}: {path}. Nothing was sent; open it to review and send."


def search_notes(query, folder=""):
    """Search your text and Markdown notes for a word or phrase. Empty folder searches your Jarvis projects folder."""
    query = str(query).strip().lower()
    if not query:
        return "What should I search for?"
    base = Path(folder).expanduser() if folder else WORKSPACE
    if not base.exists():
        return f"Folder not found: {base}"
    hits = []
    for path in base.rglob("*"):
        if path.is_file() and path.suffix.lower() in (".md", ".txt", ".py", ".json", ".html", ".css", ".js") \
                and ".git" not in path.parts and path.stat().st_size < 2_000_000:
            try:
                for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    if query in line.lower():
                        hits.append(f"{path}:{number}: {line.strip()[:160]}")
                        if len(hits) >= 30:
                            return "Search hits:\n" + "\n".join(hits)
            except OSError:
                continue
    return "Search hits:\n" + "\n".join(hits) if hits else f"No matches for '{query}' in {base}."


def overview():
    """Everything Jarvis remembers and tracks, for the Memory panel in the web app."""
    now = _now().isoformat(timespec="seconds")
    return {
        "facts": [f["text"] for f in _load("memory")],
        "reminders": [{"id": r["id"], "text": r["text"], "due": _fmt(r["due"])}
                      for r in sorted(_load("reminders"), key=lambda r: r["due"]) if r["due"] >= now],
        "todos": [{"id": t["id"], "text": t["text"], "done": t["done"]} for t in _load("todos") if not t["done"]],
        "shopping": [i["text"] for i in _load("shopping") if not i.get("bought")],
        "location": LOCATION or "auto-detected",
    }


TOOLS = {
    "remember": remember,
    "recall": recall,
    "forget": forget,
    "add_reminder": add_reminder,
    "list_reminders": list_reminders,
    "cancel_reminder": cancel_reminder,
    "add_todo": add_todo,
    "list_todos": list_todos,
    "complete_todo": complete_todo,
    "remove_todo": remove_todo,
    "add_shopping": add_shopping,
    "list_shopping": list_shopping,
    "bought_shopping": bought_shopping,
    "clear_shopping": clear_shopping,
    "calendar_add": calendar_add,
    "agenda": agenda,
    "calendar_delete": calendar_delete,
    "my_location": my_location,
    "current_time": current_time,
    "weather": weather,
    "web_search": web_search,
    "wikipedia": wikipedia,
    "news": news,
    "daily_briefing": daily_briefing,
    "log_meal": log_meal,
    "nutrition_today": nutrition_today,
    "draft_message": draft_message,
    "search_notes": search_notes,
}
