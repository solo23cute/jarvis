"""Coding help and knowledge for Jarvis, like a pocket lilbear.

Instant, offline-first help that does not wait for the brain:
- explain_code: plain-words walkthrough of pasted code (Python via AST,
  other languages by structure).
- fix_code: syntax check with the exact line, plain fix advice, and safe
  automatic cleanups. It never runs the pasted code.
- write_code: starter code for common asks (function, web page, game loop,
  file reading, API call...). The brain writes bigger/custom code.
- knowledge_answer: offline answers for common coding/life questions,
  then Wikipedia/web through assistant.py when online.
- summarize_file / search_in_files: read and search the user's own files.
- check_email / check_calendar: read-only hooks that work only when the
  user sets them up (Gmail app password / calendar iCal link in the
  environment). Without setup they say exactly how to set it up.
- capabilities: honest list of what Jarvis can and cannot do.

Honest limits: Jarvis runs on this computer with a local brain. It does
not have lilbear's Muse account, memory, Gmail, or Google Calendar unless
the user connects them here with the hooks below. It drafts messages; it
does not send email on its own.
"""
import ast
import os
import re
from pathlib import Path

# ---------------------------------------------------------------- explain
def _explain_python(code):
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return (f"This Python has a syntax error on line {exc.lineno}: {exc.msg}. "
                "Fix that first, then I can explain the rest. Say 'fix this code' and paste it.")
    parts = [f"This is Python, {len(code.splitlines())} lines."]
    imports = [n.names[0].name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
    if imports:
        parts.append("It brings in: " + ", ".join(sorted(set(imports))) + ".")
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = ", ".join(a.arg for a in node.args.args) or "nothing"
            doc = ast.get_docstring(node)
            parts.append(f"Function {node.name} takes {args}." + (f" {doc}" if doc else ""))
        elif isinstance(node, ast.ClassDef):
            methods = [n.name for n in node.body if isinstance(n, ast.FunctionDef)]
            parts.append(f"Class {node.name}" + (f" with methods {', '.join(methods)}." if methods else "."))
    loops = sum(isinstance(n, (ast.For, ast.While)) for n in ast.walk(tree))
    ifs = sum(isinstance(n, ast.If) for n in ast.walk(tree))
    if loops:
        parts.append(f"It repeats work with {loops} loop{'s' if loops != 1 else ''}.")
    if ifs:
        parts.append(f"It makes {ifs} choice{'s' if ifs != 1 else ''} with if statements.")
    if any(isinstance(n, ast.Call) and getattr(n.func, "id", "") == "print" for n in ast.walk(tree)):
        parts.append("It prints results to the screen.")
    if any(isinstance(n, ast.Return) for n in ast.walk(tree)):
        parts.append("Functions hand answers back with return.")
    return " ".join(parts)


def explain_code(code, language=""):
    """Explain pasted code in plain words."""
    code = str(code or "").strip()
    if not code:
        return "Paste the code after 'explain this code:' and I will walk through it."
    lang = (language or "").lower()
    if lang in ("python", "py") or re.search(r"^\s*(def |import |from \w+ import|print\()", code, re.M):
        return _explain_python(code)
    lines = code.splitlines()
    parts = [f"This code is {len(lines)} lines."]
    funcs = re.findall(r"(?:function\s+(\w+)|const\s+(\w+)\s*=\s*(?:\(|function)|(\w+)\s*\([^)]*\)\s*\{)", code)
    names = sorted({next(g for g in f if g) for f in funcs})
    if names:
        parts.append("Functions I can see: " + ", ".join(names[:8]) + ".")
    if "<html" in code.lower() or "<div" in code.lower():
        parts.append("It looks like a web page (HTML).")
    if "canvas" in code.lower():
        parts.append("It draws on a canvas, like a game or animation.")
    if re.search(r"\b(for|while)\b", code):
        parts.append("It has loops that repeat work.")
    if re.search(r"\bif\b", code):
        parts.append("It makes choices with if statements.")
    parts.append("For a deeper walkthrough, ask the brain: 'explain this in detail' with the code.")
    return " ".join(parts)


# -------------------------------------------------------------------- fix
def fix_code(code, language=""):
    """Check pasted code, give plain fix advice and safe cleanups. Never runs it."""
    code = str(code or "")
    if not code.strip():
        return "Paste the code after 'fix this code:' and I will check it."
    cleaned = "\n".join(line.rstrip().expandtabs(4) for line in code.splitlines())
    notes = []
    if cleaned != code.rstrip("\n"):
        notes.append("I cleaned tabs and trailing spaces.")
    lang = (language or "").lower()
    if lang in ("python", "py") or re.search(r"^\s*(def |import |print\()", code, re.M):
        try:
            ast.parse(cleaned)
            notes.append("Python syntax check passed. If it still misbehaves, tell me the error message it prints.")
        except SyntaxError as exc:
            hint = ""
            line = cleaned.splitlines()[exc.lineno - 1] if exc.lineno and exc.lineno <= len(cleaned.splitlines()) else ""
            if re.match(r"\s*(if|for|while|def|class|elif|else|try|except)\b.*[^:]\s*$", line):
                hint = " That line probably needs a colon at the end."
            elif "indent" in (exc.msg or ""):
                hint = " Check the spaces at the start of that line; Python needs them to line up."
            elif "unterminated" in (exc.msg or "") or "EOL" in (exc.msg or ""):
                hint = " A quote mark is probably missing its partner."
            notes.append(f"Syntax error on line {exc.lineno}: {exc.msg}.{hint} Line: {line.strip()}")
    else:
        for open_c, close_c, name in (("(", ")", "round brackets"), ("{", "}", "curly braces"), ("[", "]", "square brackets")):
            if cleaned.count(open_c) != cleaned.count(close_c):
                notes.append(f"The {name} do not match: {cleaned.count(open_c)} opening, {cleaned.count(close_c)} closing.")
        if not notes:
            notes.append("Brackets balance. Tell me the error message and I will dig deeper.")
    return " ".join(notes)


# ------------------------------------------------------------------ write
_TEMPLATES = [
    (("web page", "website", "html"), "Here is a starter web page:\n<!doctype html>\n<html><head><meta charset='utf-8'><title>My Page</title></head>\n<body><h1>Hello!</h1><p>My page.</p>\n<button onclick=\"alert('Hi!')\">Tap me</button></body></html>"),
    (("game", "canvas"), "Here is a tiny game loop:\n<canvas id='c' width='480' height='320'></canvas>\n<script>\nconst x=document.getElementById('c').getContext('2d');let px=50;\nfunction loop(){x.fillStyle='#111';x.fillRect(0,0,480,320);x.fillStyle='lime';x.fillRect(px,140,30,30);px=(px+2)%480;requestAnimationFrame(loop)}\nloop();\n</script>"),
    (("read a file", "open a file", "read file"), "Reading a file in Python:\nwith open('notes.txt', encoding='utf-8') as f:\n    text = f.read()\nprint(text)"),
    (("api", "fetch", "web request"), "Calling a web API in Python:\nimport urllib.request, json\nwith urllib.request.urlopen('https://api.example.com/data') as r:\n    data = json.load(r)\nprint(data)"),
    (("function",), "A Python function:\ndef greet(name):\n    return f'Hello, {name}!'\n\nprint(greet('Solo'))"),
    (("loop", "count"), "Counting with a loop:\nfor number in range(1, 11):\n    print(number)"),
    (("javascript", "js"), "A JavaScript function:\nfunction greet(name) {\n  return `Hello, ${name}!`;\n}\nconsole.log(greet('Solo'));"),
]


def write_code(request):
    """Starter code for common asks; the brain handles bigger builds."""
    req = str(request or "").lower()
    for keys, snippet in _TEMPLATES:
        if any(k in req for k in keys):
            return snippet + "\nWant it bigger or different? Tell me what it should do and I will build it as a project."
    return ("Tell me a little more: what language (Python, JavaScript, HTML) and what should it do? "
            "Or say 'build me a project that...' and the brain will write the whole thing and test it.")


# -------------------------------------------------------------- knowledge
_KNOWLEDGE = {
    "variable": "A variable is a named box that holds a value, like score = 10. You can read it and change it later.",
    "function": "A function is a reusable recipe: give it inputs, it does work, and it can hand back an answer with return.",
    "loop": "A loop repeats steps: a for loop runs a set number of times, a while loop runs until a condition stops being true.",
    "api": "An API is how programs talk to each other: your code sends a request, the other service sends data back, usually as JSON.",
    "git": "Git saves snapshots (commits) of your project so you can undo mistakes. GitHub stores those snapshots online.",
    "python": "Python is a friendly programming language, great for scripts, games, automation and AI. Jarvis itself is written in Python.",
    "html": "HTML builds web pages: tags like <h1> for headings and <p> for paragraphs. CSS makes it pretty, JavaScript makes it move.",
    "javascript": "JavaScript runs in web browsers and makes pages interactive; games, buttons and animations use it.",
    "bug": "A bug is a mistake in code. Read the error message, find the line it names, check that line first.",
    "twitch": "Twitch is a live-streaming site. Streamers go live, viewers chat, and clips and VODs save the best moments.",
}


def knowledge_answer(question):
    """Answer a knowledge question offline first, then Wikipedia/web."""
    q = str(question or "").lower()
    for topic, answer in _KNOWLEDGE.items():
        if re.search(rf"\b{re.escape(topic)}\b", q):
            return answer
    try:
        import assistant
        topic = re.sub(r"^(what is|what's|who is|tell me about|explain)\s+(an?\s+|the\s+)?", "", q).strip(" ?")
        if topic:
            result = assistant.wikipedia(topic)
            if result and "could not" not in result.lower():
                return result
            return assistant.web_search(topic)
    except Exception:
        pass
    return None  # let the brain try


# ------------------------------------------------------------------ files
def summarize_file(path):
    """Summarize one of the user's files (text/code) in plain words."""
    p = Path(str(path or "")).expanduser()
    if not p.is_file():
        return f"I could not find the file {p}."
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        return f"I could not read {p.name}: {exc}"
    lines = text.splitlines()
    head = " ".join(lines[:3])[:200]
    extra = ""
    if p.suffix == ".py":
        extra = " " + _explain_python(text)
    return f"{p.name}: {len(lines)} lines, {len(text)} characters. It starts: {head}{extra}"


def search_in_files(word, folder=""):
    """Search the user's Documents/Desktop/Downloads (or a folder) for a word."""
    word = str(word or "").strip().lower()
    if not word:
        return "Tell me the word to search for."
    roots = [Path(folder).expanduser()] if folder else [Path.home() / d for d in ("Documents", "Desktop", "Downloads")]
    hits = []
    for root in roots:
        if not root.exists():
            continue
        for item in root.rglob("*"):
            if item.is_file() and item.suffix.lower() in (".txt", ".md", ".py", ".js", ".html", ".json", ".csv"):
                try:
                    if word in item.read_text(encoding="utf-8", errors="ignore").lower():
                        hits.append(str(item))
                except Exception:
                    pass
            if len(hits) >= 8:
                break
    return ("Found it in: " + "; ".join(hits)) if hits else f"No file mentioning '{word}' in your folders."


# ------------------------------------------------------- email / calendar
def check_email(limit=5):
    """Read-only Gmail check. Needs JARVIS_GMAIL_USER + JARVIS_GMAIL_APP_PASSWORD."""
    user = os.environ.get("JARVIS_GMAIL_USER", "").strip()
    password = os.environ.get("JARVIS_GMAIL_APP_PASSWORD", "").strip()
    if not user or not password:
        return ("Email is not connected to Jarvis yet. To connect it, set JARVIS_GMAIL_USER to your Gmail "
                "address and JARVIS_GMAIL_APP_PASSWORD to a Google app password (Google Account > Security > "
                "App passwords). Then ask me to check email. I only read; I never send on my own.")
    try:
        import email as email_lib
        import imaplib
        box = imaplib.IMAP4_SSL("imap.gmail.com")
        box.login(user, password)
        box.select("INBOX", readonly=True)
        _, data = box.search(None, "UNSEEN")
        ids = data[0].split()[-int(limit):]
        subjects = []
        for mid in reversed(ids):
            _, msg_data = box.fetch(mid, "(BODY.PEEK[HEADER.FIELDS (SUBJECT FROM)])")
            msg = email_lib.message_from_bytes(msg_data[0][1])
            subjects.append(f"{msg.get('From', '?')}: {msg.get('Subject', '(no subject)')}")
        box.logout()
        if not subjects:
            return "No unread email."
        return f"{len(subjects)} unread: " + " | ".join(subjects)
    except Exception as exc:
        return f"I could not check email: {exc}"


def check_calendar(days=7):
    """Read-only calendar check from a secret iCal link (JARVIS_ICAL_URL)."""
    url = os.environ.get("JARVIS_ICAL_URL", "").strip()
    if not url:
        try:
            import assistant
            return assistant.agenda(days) + (" (That is Jarvis's own calendar. To see Google Calendar here, "
                    "set JARVIS_ICAL_URL to your calendar's secret iCal address from Google Calendar settings.)")
        except Exception:
            return ("Calendar is not connected yet. Set JARVIS_ICAL_URL to your Google Calendar secret iCal "
                    "address (Google Calendar > Settings > your calendar > Secret address in iCal format).")
    try:
        import datetime
        import urllib.request
        text = urllib.request.urlopen(url, timeout=15).read().decode("utf-8", "replace")
        events = []
        for block in text.split("BEGIN:VEVENT")[1:]:
            summary = re.search(r"^SUMMARY:(.+)$", block, re.M)
            start = re.search(r"^DTSTART[^:]*:(\d{8}(?:T\d{6})?)", block, re.M)
            if summary and start:
                raw = start.group(1)
                fmt = "%Y%m%dT%H%M%S" if "T" in raw else "%Y%m%d"
                when = datetime.datetime.strptime(raw, fmt)
                if datetime.datetime.now() - datetime.timedelta(hours=1) <= when <= datetime.datetime.now() + datetime.timedelta(days=int(days)):
                    events.append((when, summary.group(1).strip()))
        events.sort()
        if not events:
            return f"Nothing on your calendar in the next {days} days."
        return "Coming up: " + "; ".join(f"{w.strftime('%a %b %d %I:%M %p')} {s}" for w, s in events[:10])
    except Exception as exc:
        return f"I could not check the calendar: {exc}"


def capabilities():
    """Honest list of what Jarvis can do, and its limits."""
    return ("I can: help write, explain and fix code and build whole projects and games; answer questions "
            "from my knowledge, Wikipedia and web search; remember facts, reminders, lists and my own calendar; "
            "read and search your files and cloud folders; open apps and sites; check weather and news; "
            "work on your GitHub projects; and control this PC and your phone through the Jarvis app. "
            "With setup I can also read your Gmail (JARVIS_GMAIL_USER + app password) and Google Calendar "
            "(JARVIS_ICAL_URL). Honest limits: I run on this computer with a local brain, so I am not as "
            "smart as lilbear and I do not have her Muse account, memory, email or calendar unless you "
            "connect them here. I draft messages for you to send; I do not send email on my own.")


TOOLS = {
    "explain_code": explain_code,
    "fix_code": fix_code,
    "write_code": write_code,
    "knowledge_answer": knowledge_answer,
    "summarize_file": summarize_file,
    "search_in_files": search_in_files,
    "check_email": check_email,
    "check_calendar": check_calendar,
    "capabilities": capabilities,
}
