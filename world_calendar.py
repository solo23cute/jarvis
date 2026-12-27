"""Worldwide public-holiday lookup via Nager.Date Community API v4."""
import json, os, time, urllib.request, urllib.error
from pathlib import Path

BASE_URL = "https://nagerholidays.com/api/v4"
CACHE_PATH = Path(os.environ.get("JARVIS_HOLIDAY_CACHE", Path.home()/".jarvis"/"holiday_cache.json"))
CACHE_TTL = 86400

def _cache():
    try:
        value=json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        return value if isinstance(value,dict) else {}
    except (OSError,ValueError): return {}

def _get(path):
    cache=_cache(); item=cache.get(path); now=time.time()
    if item and now-item.get("saved",0)<CACHE_TTL: return item.get("data")
    req=urllib.request.Request(BASE_URL+path,headers={"User-Agent":"Jarvis-Assistant/1.0","Accept":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=12) as response: payload=json.loads(response.read().decode("utf-8"))
    except (OSError,ValueError,urllib.error.URLError) as exc:
        if item: return item.get("data")
        raise RuntimeError("Holiday lookup unavailable; check the connection and try again.") from exc
    cache[path]={"saved":now,"data":payload}
    try:
        CACHE_PATH.parent.mkdir(parents=True,exist_ok=True)
        tmp=CACHE_PATH.with_suffix(".tmp"); tmp.write_text(json.dumps(cache,ensure_ascii=False),encoding="utf-8"); tmp.replace(CACHE_PATH)
    except OSError: pass
    return payload

def available_countries():
    rows=_get("/AvailableCountries")
    return sorted([{"code":x.get("countryCode",""),"name":x.get("name","")} for x in rows],key=lambda x:x["name"].casefold())

def public_holidays(country_code,year):
    code=str(country_code or "").strip().upper(); year=int(year)
    if len(code)!=2 or not code.isalpha() or not 2000<=year<=2100: raise ValueError("Use a two-letter ISO country code and year 2000-2100.")
    rows=_get(f"/Holidays/{code}/{year}")
    return rows if isinstance(rows,list) else []

def worldwide_upcoming():
    rows=_get("/NextPublicHolidaysWorldwide")
    return rows if isinstance(rows,list) else []

def describe_holidays(rows,limit=20):
    lines=[]
    for row in list(rows or [])[:max(1,min(100,int(limit)))]:
        date=row.get("date","date unknown"); name=row.get("localName") or row.get("name") or "Unnamed holiday"
        country=row.get("countryCode") or "country unknown"; kinds=", ".join(row.get("types") or []) or "type unspecified"
        regions=row.get("subdivisionCodes") or row.get("counties") or []
        suffix=" ("+", ".join(regions)+")" if regions else ""
        lines.append(f"{date} — {name} [{country}{suffix}; {kinds}]")
    return "\n".join(lines) if lines else "No matching holidays were returned."
