"""Instant Jarvis commands, like other Jarvis projects have.

Original implementation. These answer right away without waiting for the
brain: time, date, joke, open a known app or site, weather, news, search,
reminders and memory (those last ones reuse assistant.py).
Returns a string reply, or None if the brain should handle it.
"""
import datetime
import random
import re
import webbrowser

JOKES = (
    "Why did the robot go on holiday? It needed to recharge its batteries.",
    "Why do computers never get hungry? They have plenty of bytes.",
    "What did the bear say to the computer? Nothing, it just gave it a big bear hug.",
    "Why did the phone go to school? To get a little smarter.",
    "What do you call a fish with no eyes? A fsh.",
    "Why did the cookie go to the doctor? It was feeling crumby.",
)

APPS = {  # known-safe Windows apps only, by spoken name
    "notepad": "notepad.exe", "calculator": "calc.exe", "paint": "mspaint.exe",
    "file explorer": "explorer.exe", "explorer": "explorer.exe",
    "settings": "ms-settings:", "camera": "microsoft.windows.camera:",
    "snipping tool": "snippingtool.exe", "task manager": "taskmgr.exe",
}
SITES = {
    "youtube": "https://www.youtube.com", "twitch": "https://www.twitch.tv",
    "google": "https://www.google.com", "github": "https://github.com",
    "gmail": "https://mail.google.com",
}


def _open(target):
    import os, subprocess, sys
    if target.startswith("http") or target.endswith(":"):
        webbrowser.open(target)
        return True
    if sys.platform.startswith("win"):
        os.startfile(target)  # noqa: S606 - fixed allowlist above
        return True
    subprocess.Popen([target])
    return True


def coding_handle(text):
    """Coding help, knowledge, email/calendar hooks. Raw text keeps code case."""
    raw = str(text or "").strip()
    low = raw.lower()
    try:
        import coding_help
    except Exception:
        return None
    for prefix, fn in (("explain this code:", coding_help.explain_code),
                       ("explain code:", coding_help.explain_code),
                       ("fix this code:", coding_help.fix_code),
                       ("fix code:", coding_help.fix_code),
                       ("check this code:", coding_help.fix_code)):
        if low.startswith(prefix):
            return fn(raw[len(prefix):].strip())
    m = re.match(r"(?:write|make|give me)(?: me)? (?:some )?code (?:for|to) (.+)$", low)
    if m:
        return coding_help.write_code(m.group(1))
    if low in ("what can you do", "what can you do?", "your capabilities", "help me code"):
        return coding_help.capabilities()
    if any(p in low for p in ("check my email", "check email", "any new email", "read my email")):
        return coding_help.check_email()
    if any(p in low for p in ("check my calendar", "my calendar", "what is on my calendar", "what's on my calendar")):
        return coding_help.check_calendar()
    m = re.match(r"(?:what is|what's|who is|tell me about|explain) (?:an? |the )?(.+?)\??$", low)
    if m and len(m.group(1).split()) <= 4:
        answer = coding_help.knowledge_answer(raw)
        if answer:
            return answer
    return None


def level_handle(text):
    """Special level designer commands."""
    low = str(text or "").strip().lower()
    try:
        import level_designer
    except Exception:
        return None
    m = re.match(r"level ideas(?: for (.+))?\??$", low)
    if m:
        return level_designer.level_ideas((m.group(1) or "Candy Rush").title())
    m = re.match(r"(?:design|make|create) (?:me )?(?:a |an )?(.+?) level(?: for (.+))?$", low)
    if m and "code" not in low:
        theme = m.group(1).strip()
        game = (m.group(2) or "Candy Rush").strip().title()
        difficulty = "hard" if "hard" in theme else "easy" if "easy" in theme else "normal"
        theme = theme.replace("hard ", "").replace("easy ", "").strip() or "candy"
        return level_designer.design_level_reply(game, theme, difficulty)
    if low.startswith("design a level") or low == "design level":
        return level_designer.design_level_reply()
    return None


def handle(text, opener=None):
    t = " " + re.sub(r"[^a-z0-9 ]", " ", str(text or "").lower()).strip() + " "
    t = re.sub(r"\s+", " ", t)
    opener = opener or _open
    level = level_handle(text)
    if level:
        return level
    coding = coding_handle(text)
    if coding:
        return coding
    drive = drive_handle(text, opener=opener)
    if drive:
        return drive
    if any(p in t for p in (" what time ", " tell me the time ", " current time ")):
        return "It is " + datetime.datetime.now().strftime("%I:%M %p").lstrip("0") + "."
    if any(p in t for p in (" what day ", " what date ", " todays date ", " today s date ")):
        return "Today is " + datetime.date.today().strftime("%A, %B %d, %Y") + "."
    if " joke " in t or t.strip() in ("joke", "tell me a joke"):
        return random.choice(JOKES)
    if " flip a coin " in t:
        return "Heads." if random.random() < 0.5 else "Tails."
    m = re.search(r"\broll (?:a )?(?:die|dice)\b", t)
    if m:
        return f"You rolled a {random.randint(1, 6)}."
    m = re.match(r"\s*open (.+?)\s*$", t)
    if m:
        name = m.group(1).strip()
        if name in APPS:
            opener(APPS[name]); return f"Opening {name}."
        if name in SITES:
            opener(SITES[name]); return f"Opening {name}."
        return None  # unknown: let the brain/desktop agent try
    try:
        import assistant
    except Exception:
        return None
    if " weather " in t or t.strip() == "weather":
        m = re.search(r"weather(?: in| for)? ([a-z ]+)$", t.strip())
        city = (m.group(1).strip() if m and m.group(1).strip() not in ("today", "please") else "")
        return assistant.weather(city)
    if " news " in t or t.strip() == "news":
        return assistant.news()
    m = re.match(r"\s*(?:search for|search|look up) (.+)$", t)
    if m:
        return assistant.web_search(m.group(1).strip())
    m = re.match(r"\s*remind me to (.+?) (in .+|tomorrow.*|today.*|on .+)$", t)
    if m:
        return assistant.add_reminder(m.group(1).strip(), m.group(2).strip())
    if " my reminders " in t or " list reminders " in t:
        return assistant.list_reminders()
    m = re.match(r"\s*remember (?:that )?(.+)$", t)
    if m:
        return assistant.remember(m.group(1).strip())
    m = re.match(r"\s*what do you remember(?: about (.+))?\s*$", t)
    if m:
        return assistant.recall((m.group(1) or "").strip())
    if " daily briefing " in t or " good morning " in t:
        return assistant.daily_briefing()
    return None


# --- cloud drive / files (SkyDrive-style: OneDrive was called SkyDrive) ---
CLOUD = {
    "onedrive": ("https://onedrive.live.com", ("OneDrive",)),
    "sky drive": ("https://onedrive.live.com", ("OneDrive",)),
    "skydrive": ("https://onedrive.live.com", ("OneDrive",)),
    "google drive": ("https://drive.google.com", ("Google Drive", "My Drive")),
    "dropbox": ("https://www.dropbox.com", ("Dropbox",)),
}
FOLDERS = ("Downloads", "Documents", "Desktop", "Pictures", "Music", "Videos")


def _home():
    from pathlib import Path
    return Path.home()


def _folder(name):
    for f in FOLDERS:
        if f.lower() == name.lower():
            p = _home() / f
            return p if p.exists() else None
    return None


def drive_handle(text, opener=None):
    """Files/cloud voice commands. Returns reply or None."""
    t = " " + re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", str(text or "").lower())).strip() + " "
    opener = opener or _open
    for name, (url, local_names) in CLOUD.items():
        if f" open {name} " in t or t.strip() == name:
            for ln in local_names:
                p = _home() / ln
                if p.exists():
                    opener(str(p)); return f"Opening your {name} folder on this computer."
            opener(url); return f"Opening {name} in your browser. Sign in there if it asks."
    m = re.match(r"\s*(?:open|show) (?:my )?(downloads|documents|desktop|pictures|music|videos)(?: folder)?\s*$", t)
    if m:
        p = _folder(m.group(1))
        if p:
            opener(str(p)); return f"Opening your {m.group(1)} folder."
        return f"I could not find your {m.group(1)} folder."
    m = re.match(r"\s*(?:list|show) (?:my )?(?:files in |recent files|files)\s*(downloads|documents|desktop|pictures)?\s*$", t)
    if m or " recent files " in t:
        folder = _folder(m.group(1)) if m and m.group(1) else (_folder("Downloads") or _home())
        try:
            items = sorted(folder.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)[:8]
        except Exception:
            items = []
        if not items:
            return f"No files found in {folder.name}."
        return f"Newest files in {folder.name}: " + ", ".join(p.name for p in items) + "."
    m = re.match(r"\s*(?:find|search for) (?:my )?file (.+)$", t)
    if m:
        needle = m.group(1).strip()
        hits = []
        for f in FOLDERS:
            p = _folder(f)
            if not p:
                continue
            for item in p.rglob("*"):
                if needle in item.name.lower():
                    hits.append(str(item))
                    if len(hits) >= 5:
                        break
            if len(hits) >= 5:
                break
        return ("Found: " + "; ".join(hits)) if hits else f"I could not find a file with '{needle}' in your folders."
    if " storage " in t or " disk space " in t or " how much space " in t:
        import shutil
        try:
            total, used, free = shutil.disk_usage(str(_home()))
            gb = 1024 ** 3
            return f"This computer has {free/gb:.0f} GB free out of {total/gb:.0f} GB."
        except Exception:
            return "I could not check the storage."
    return None
