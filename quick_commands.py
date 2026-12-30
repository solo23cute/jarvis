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

APPS = {  # known-safe Windows apps only, by spoken name (Solo's Windows PC)
    "notepad": "notepad.exe", "calculator": "calc.exe", "paint": "mspaint.exe",
    "file explorer": "explorer.exe", "explorer": "explorer.exe", "files": "explorer.exe",
    "settings": "ms-settings:", "camera": "microsoft.windows.camera:",
    "snipping tool": "snippingtool.exe", "task manager": "taskmgr.exe",
    "edge": "msedge.exe", "microsoft edge": "msedge.exe",
    "chrome": "chrome.exe", "google chrome": "chrome.exe",
    "spotify": "spotify:", "discord": "discord:", "steam": "steam:",
    "whatsapp": "whatsapp:", "vs code": "code.exe", "vscode": "code.exe",
    "visual studio code": "code.exe", "word": "winword.exe", "excel": "excel.exe",
    "powerpoint": "powerpnt.exe", "outlook": "outlook.exe", "teams": "ms-teams:",
    "mail": "outlookmail:", "calendar": "outlookcal:", "photos": "ms-photos:",
    "store": "ms-windows-store:", "microsoft store": "ms-windows-store:",
    "control panel": "control.exe", "command prompt": "cmd.exe", "cmd": "cmd.exe",
    "powershell": "powershell.exe", "terminal": "wt.exe",
    "recycle bin": "shell:RecycleBinFolder", "media player": "wmplayer.exe",
    "clock": "ms-clock:",
}
SITES = {
    "youtube": "https://www.youtube.com", "twitch": "https://www.twitch.tv",
    "google": "https://www.google.com", "github": "https://github.com",
    "gmail": "https://mail.google.com", "netflix": "https://www.netflix.com",
    "amazon": "https://www.amazon.com", "wikipedia": "https://www.wikipedia.org",
    "maps": "https://maps.google.com", "google maps": "https://maps.google.com",
    "youtube music": "https://music.youtube.com", "spotify web": "https://open.spotify.com",
    "chatgpt": "https://chatgpt.com", "reddit": "https://www.reddit.com",
}


def _open(target):
    import os, subprocess, sys
    try:
        if target.startswith("http") or target.endswith(":") or target.startswith("shell:"):
            if sys.platform.startswith("win") and not target.startswith("http"):
                os.startfile(target)  # noqa: S606 - fixed allowlist protocol
            else:
                webbrowser.open(target)
            return True
        if sys.platform.startswith("win"):
            os.startfile(target)  # noqa: S606 - fixed allowlist above
            return True
        subprocess.Popen([target])
        return True
    except Exception:
        return False


def system_handle(text, opener=None, actions=None):
    """Instant PC control like other Jarvis builds: screenshot, volume,
    music/media keys, lock, brightness, specs, play/search on the web.
    `actions` lets tests inject fakes instead of touching the real PC."""
    from urllib.parse import quote_plus
    raw = str(text or "").strip()
    t = " " + re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", raw.lower())).strip() + " "
    opener = opener or _open

    def act(name, *args):
        if actions and name in actions:
            return actions[name](*args)
        import system_control
        return getattr(system_control, name)(*args)

    if any(p in t for p in (" take a screenshot ", " screenshot ", " capture my screen ",
                            " capture the screen ")):
        return act("take_screenshot")
    if " volume up " in t or " turn it up " in t or " louder " in t:
        return act("control_volume", "up")
    if " volume down " in t or " turn it down " in t or " quieter " in t:
        return act("control_volume", "down")
    if " unmute " in t or " mute " in t:
        return act("control_volume", "mute")
    if any(p in t for p in (" next song ", " next track ", " skip song ", " skip this song ")):
        return act("control_media", "next")
    if any(p in t for p in (" previous song ", " last song ", " previous track ")):
        return act("control_media", "previous")
    if any(p in t for p in (" pause music ", " pause the music ", " pause song ",
                            " resume music ", " play pause ")):
        return act("control_media", "play_pause")
    if any(p in t for p in (" stop music ", " stop the music ", " stop song ")):
        return act("control_media", "stop")
    m = re.match(r"\s*play (.+?) on (youtube|spotify)\s*$", t.strip())
    if m:
        song, where = m.group(1).strip(), m.group(2)
        url = ("https://www.youtube.com/results?search_query=" + quote_plus(song)
               if where == "youtube" else
               "https://open.spotify.com/search/" + quote_plus(song))
        return f"Playing {song} on {where}." if opener(url) else f"I could not open {where}."
    if t.strip() in ("play music", "play some music", "music"):
        return "Opening Spotify." if opener("spotify:") else "I could not open Spotify."
    m = re.match(r"\s*(?:search youtube for|youtube search) (.+)$", t.strip())
    if m:
        url = "https://www.youtube.com/results?search_query=" + quote_plus(m.group(1).strip())
        return "Searching YouTube." if opener(url) else "I could not open YouTube."
    m = re.match(r"\s*google (.+)$", t.strip())
    if m and m.group(1).strip() not in ("drive", "maps"):
        url = "https://www.google.com/search?q=" + quote_plus(m.group(1).strip())
        return "Searching Google." if opener(url) else "I could not open Google."
    if any(p in t for p in (" lock my computer ", " lock the computer ", " lock pc ",
                            " lock my pc ")):
        return act("lock_pc")
    m = re.search(r"brightness(?: to)? (\d{1,3})", t)
    if m:
        return act("set_brightness", int(m.group(1)))
    if " brightness up " in t:
        return act("set_brightness", 90)
    if " brightness down " in t:
        return act("set_brightness", 40)
    if any(p in t for p in (" system info ", " pc specs ", " computer specs ",
                            " my computer specs ", " battery ")):
        return act("system_info")
    return None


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
    # Designer upgrade: picture first, redo until approved (designer_upgrade.py).
    if low.rstrip("?.") in ("redo the picture", "redo picture", "another picture"):
        try:
            import designer_upgrade
            return designer_upgrade.picture_level_reply(redo=True)
        except Exception:
            return None
    m = re.match(r"(?:design|make|create) (?:me )?(?:a |an )?(?:picture|concept) level (?:of |about )?(.+?)(?: for (.+))?$", low)
    if m:
        try:
            import designer_upgrade
            return designer_upgrade.picture_level_reply(
                m.group(1).strip(), (m.group(2) or "Candy Rush").strip().title())
        except Exception:
            return None
    # PolyForge engine: picture -> build exactly what was described
    # (engine_pipeline.py, docs/POLYFORGE-ENGINE.md).
    if low.rstrip("?.") in ("engine status", "engine report", "last build report"):
        try:
            import engine_pipeline
            return engine_pipeline.status_reply()
        except Exception:
            return None
    m = re.match(r"(?:engine )?(?:picture|concept)(?: for)?[: ]+(.+)$", low)
    if m and ("engine" in low or low.startswith(("picture", "concept"))):
        try:
            import engine_pipeline
            return engine_pipeline.concept_reply(m.group(1).strip())
        except Exception:
            return None
    m = re.match(r"(?:build my game|engine build)[: ]+(.+)$", low)
    if m:
        try:
            import engine_pipeline
            return engine_pipeline.build_game_reply(m.group(1).strip())
        except Exception:
            return None
    # Idea to game: an original game drafted from an idea (idea_to_game.py).
    m = re.match(r"(?:make|create|build) (?:me )?(?:a )?game (?:from|like|based on) (.+)$", low)
    if m:
        try:
            import idea_to_game
            return idea_to_game.game_from_idea(m.group(1).strip())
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
    try:
        import personas
        persona = personas.handle_command(text)
    except Exception:
        persona = None
    if persona:
        return persona
    try:  # UI style phrases ("use crimson style", "follow my persona", ...)
        import ui_styles

        styled = ui_styles.handle_command(text)
        if styled:
            return styled
    except Exception:
        pass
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
            return f"Opening {name}." if opener(APPS[name]) else f"I could not find {name} on this computer."
        if name in SITES:
            return f"Opening {name}." if opener(SITES[name]) else f"I could not open {name}."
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
        try:
            import learning_memory
            return learning_memory.remember_spoken(m.group(1).strip())
        except Exception:
            return assistant.remember(m.group(1).strip())
    m = re.match(r"\s*what do you remember(?: about (.+))?\s*$", t)
    if m:
        try:
            import learning_memory
            return learning_memory.recall_spoken((m.group(1) or "").strip())
        except Exception:
            return assistant.recall((m.group(1) or "").strip())
    m = re.match(r"\s*forget (?:that )?(.+)$", t)
    if m:
        try:
            import learning_memory
            return learning_memory.forget_spoken(m.group(1).strip())
        except Exception:
            return assistant.forget(m.group(1).strip())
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
