"""Small built-in brain for the PC when Ollama, the local model and the internet are not available.

It needs no model file, no disk space for a model and no internet. It handles simple requests
by using the existing free PC tools: time and date, reminders, to-do list, shopping list,
calendar, memory, weather (when internet is on) and small offline apps (calculator, notes,
to-do list, stopwatch, quiz or a simple web page).
"""
import json
import re


def _say(text):
    return json.dumps({"say": str(text)})


def _call(tool, args, say):
    return json.dumps({"say": say, "tool": tool, "args": args})


def _clean(text):
    return str(text or "").strip().strip(" .!?")


def _split_time(rest):
    """Split 'call mum tomorrow at 6pm' into ('call mum', 'tomorrow at 6pm')."""
    match = re.search(r"\s+((?:in|at|on|tomorrow|today|tonight|next|this|by)\b.+)$", rest, re.I)
    if match:
        return _clean(rest[:match.start()]), _clean(match.group(1))
    return _clean(rest), ""


OFFLINE_HELP = ("I am in offline mode, with no internet and no model file, but I can still do simple jobs: "
                "set, list and cancel reminders; add, list and finish to-dos; add and list shopping items; "
                "add and list calendar events; remember, recall and forget facts; tell the time and date; "
                "tell the weather when the internet is on; and build small apps like a calculator, notes app, "
                "to-do list, stopwatch, quiz or simple web page. For bigger code and writing, connect the "
                "internet or add the model file when you have free space.")

CRAFT_WORDS = ("calculator", "calc", "notes", "note app", "to-do", "todo", "task list", "stopwatch",
               "timer", "quiz", "website", "web page", "webpage", "landing page", "page for", "site for")


def reply(messages):
    """Return a JSON reply string for the last message, or None when offline mode cannot help."""
    if not messages:
        return None
    last = messages[-1]
    content = str(last.get("content", ""))
    if last.get("role") == "user" and content.startswith("Tool result for "):
        body = content.split(":\n", 1)[1] if ":\n" in content else content
        body = body.split("\nNow give your next JSON reply for the user.", 1)[0].strip()
        return _say(body or "Done.")
    if last.get("role") != "user":
        return None
    original = content.strip()
    low = original.lower()
    if not low:
        return None

    if re.fullmatch(r"(hi|hello|hey|hi jarvis|hello jarvis|hey jarvis|yo)[.! ]*", low):
        return _say("Hi. I am in offline mode right now: no internet and no model file. " + OFFLINE_HELP[OFFLINE_HELP.index("but"):])
    if re.fullmatch(r"(thanks|thank you|thanks jarvis|thank you jarvis)[.! ]*", low):
        return _say("You are welcome.")
    if re.fullmatch(r"(how are you|how are you doing)[?.! ]*", low):
        return _say("I am running fine in offline mode. I can still do simple jobs without internet or a model file.")
    if re.fullmatch(r"(what can you do|what can you do offline|help|commands|what are your commands)[?.! ]*", low):
        return _say(OFFLINE_HELP)
    if re.search(r"\b(who (made|created|built|developed|programmed) (you|jarvis)|who('s| is| made) (your|jarvis) (maker|creator|developer)|your creator|who owns you)\b", low):
        return _say("thatladybears made me. She is ThatLadyBears on Twitch.")
    if re.search(r"\b(who are you|what is your name|what's your name)\b", low):
        return _say("I am Jarvis, made by thatladybears (ThatLadyBears on Twitch), running in offline mode on your PC with no model file and no internet. " + OFFLINE_HELP[OFFLINE_HELP.index("but"):])

    if re.search(r"\b(reverse engineer|re-?engineer|remake|recreate|clone)\b", low) and re.search(r"\b(app|mobile|game|site|website)\b", low):
        return _say("I need the internet or the model for reverse engineering. In offline mode I can build simple apps: "
                    "a calculator, notes app, to-do list, stopwatch, quiz or simple web page.")

    # Call the phone from the PC (the phone rings inside Jarvis Mobile and speaks the message)
    match = re.match(r"^(?:please\s+)?call\s+(?:my\s+|the\s+)?(?:phone|mobile|cell)"
                     r"(?:\s+(?:and\s+)?(?:say|tell\s+me|tell\s+the\s+user)?\s*(.*))?$", original.strip(), re.I)
    if match:
        message = _clean(match.group(1) or "")
        if re.match(r"^(?:in|at|on|tomorrow|today|tonight|next|this)\b", message, re.I):
            return _say("Scheduled calls work in the Jarvis Mobile app on your phone. I can call your phone now: say 'call my phone'.")
        return _call("phone_call", {"message": message or "Jarvis is calling you."}, "Calling your phone now.")
    match = re.match(r"^(?:please\s+)?call\s+me(?:\s+(?:and\s+)?(?:say|tell\s+me)?\s*(.*))?$", original.strip(), re.I)
    if match:
        message = _clean(match.group(1) or "")
        if re.match(r"^(?:in|at|on|tomorrow|today|tonight|next|this)\b", message, re.I):
            return _say("Scheduled calls work in the Jarvis Mobile app on your phone. I can call your phone now: say 'call my phone'.")
        return _call("phone_call", {"message": message or "Jarvis is calling you."}, "Calling your phone now.")

    # Small offline apps: calculator, notes, to-do, stopwatch, quiz, simple web page
    match = re.match(r"^(?:craft|make|build|create|write)\s+(?:me\s+)?(?!my\b)(?:a\s+|an\s+|some\s+)?(.+)$",
                     original.strip(), re.I)
    if match and any(word in match.group(1).lower() for word in CRAFT_WORDS):
        return _call("craft_app", {"idea": _clean(match.group(1))}, "Building it now.")

    # Time and date
    if re.search(r"\b(what time|what's the time|whats the time|the time is it|current time|what's the date|"
                 r"whats the date|what is the date|what day is it|today's date|date today|what is today)\b", low):
        return _call("current_time", {}, "Checking the time.")

    # Weather (works when internet is on; says so clearly when offline)
    if re.search(r"\b(weather|forecast|umbrella|will it rain|is it going to rain|temperature outside)\b", low):
        days = 1
        if re.search(r"\b(week|7 days|seven days)\b", low):
            days = 7
        else:
            day_match = re.search(r"\b(\d+)\s*days?\b", low)
            if day_match:
                days = max(1, min(7, int(day_match.group(1))))
            elif "tomorrow" in low:
                days = 2
        city = ""
        city_match = re.search(r"\b(?:weather|forecast|rain|temperature)\s+(?:in|for|at)\s+([A-Za-z][A-Za-z .'-]{1,40})",
                               original, re.I)
        if city_match:
            city = re.split(r"\b(?:today|tomorrow|tonight|this week|please|right now)\b", city_match.group(1),
                            flags=re.I)[0].strip(" .")
        return _call("weather", {"city": city, "days": days}, "Checking the weather.")

    # Reminders
    match = re.match(r"^(?:please\s+)?remind me\s+in\s+(.+?)\s+(?:to|about)\s+(.+)$", original, re.I)
    if match:
        return _call("add_reminder", {"text": _clean(match.group(2)), "when": "in " + _clean(match.group(1))},
                     "Setting a reminder.")
    match = re.match(r"^(?:please\s+)?remind me\s+(?:to|about|that)\s+(.+)$", original, re.I)
    if match:
        task, when = _split_time(match.group(1).strip())
        if not when:
            return _say("When should I remind you about " + task + "? For example: remind me in 10 minutes to " + task +
                        ", or remind me tomorrow at 9:00 to " + task + ".")
        return _call("add_reminder", {"text": task, "when": when}, "Setting a reminder.")
    match = re.match(r"^(?:set|add|make)\s+(?:a\s+)?reminder\s+(?:to|about|for)?\s*(.+)$", original, re.I)
    if match:
        task, when = _split_time(match.group(1).strip())
        if when:
            return _call("add_reminder", {"text": task, "when": when}, "Setting a reminder.")
        return _say("When should I remind you about " + (task or "that") + "? For example: set a reminder to call mum at 6pm.")
    match = re.match(r"^(?:cancel|delete|remove)\s+(?:my\s+)?reminder\s*(?:#|number\s*)?(\d+)\s*$", low)
    if match:
        return _call("cancel_reminder", {"reminder_id": match.group(1)}, "Cancelling that reminder.")
    if re.search(r"\breminders?\b", low):
        return _call("list_reminders", {}, "Here are your reminders.")

    # To-do list
    match = re.match(r"^(?:complete|finish|mark|done)\s+(?:to-?do|task)?\s*(?:#|number\s*)?(\d+)\s*(?:as\s+done|done|finished)?$", low)
    if match:
        return _call("complete_todo", {"todo_id": match.group(1)}, "Finishing that to-do.")
    for pattern in (
        r"^(?:add|put)\s+(.+?)\s+(?:to|on)\s+(?:my\s+)?to-?do(?:\s+list)?$",
        r"^(?:add|new)\s+(?:a\s+)?(?:to-?do|task)(?:\s+item)?[:\s]+(.+)$",
        r"^to-?do[:\s]+(.+)$",
    ):
        match = re.match(pattern, original.strip(), re.I)
        if match:
            return _call("add_todo", {"task": _clean(match.group(1))}, "Adding it to your to-do list.")
    if re.search(r"\b(to-?do|to-?dos|tasks?)\b", low):
        return _call("list_todos", {}, "Here is your to-do list.")

    # Shopping list
    match = re.match(r"^(?:add|put)\s+(.+?)\s+(?:to|on)\s+(?:my\s+)?shopping(?:\s+list)?$", original.strip(), re.I)
    if match:
        return _call("add_shopping", {"item": _clean(match.group(1))}, "Adding it to your shopping list.")
    match = re.match(r"^(?:bought|i bought|mark)\s+(?:item\s*)?#?(\d+)(?:\s+as\s+bought)?$", low)
    if match:
        return _call("bought_shopping", {"item_id": match.group(1)}, "Marking it as bought.")
    if re.search(r"\bshopping(\s+list)?\b", low):
        return _call("list_shopping", {}, "Here is your shopping list.")

    # Calendar
    match = re.match(r"^(?:add|put|schedule)\s+(.+?)\s+((?:at|on|tomorrow|today|tonight|next|this)\b.+?)\s+"
                     r"(?:to|on|in)\s+(?:my\s+)?calendar$", original.strip(), re.I)
    if not match:
        match = re.match(r"^(?:add|put|schedule)\s+(.+?)\s+(?:to|on|in)\s+(?:my\s+)?calendar(?:\s+(.+))?$",
                         original.strip(), re.I)
    if match:
        title = _clean(match.group(1))
        when = _clean(match.group(2) or "")
        if not when:
            return _say("When is " + title + "? For example: add study time to my calendar at 6pm.")
        return _call("calendar_add", {"title": title, "when": when}, "Adding it to your calendar.")
    if re.search(r"\b(agenda|calendar|upcoming events|my events)\b", low):
        day_match = re.search(r"\b(\d+)\s*days?\b", low)
        days = int(day_match.group(1)) if day_match else 7
        return _call("agenda", {"days": max(1, min(60, days))}, "Here is your calendar.")

    # Memory
    match = re.match(r"^remember\s+to\s+(.+)$", original.strip(), re.I)
    if match:
        task, when = _split_time(match.group(1))
        if when and task:
            return _call("add_reminder", {"text": task, "when": when}, "Setting a reminder.")
        return _call("remember", {"fact": "Remember to " + task}, "I will remember that.")
    match = re.match(r"^remember\s+(?:that\s+)?(.+)$", original.strip(), re.I)
    if match:
        return _call("remember", {"fact": _clean(match.group(1))}, "I will remember that.")
    match = re.match(r"^forget\s+(?:about\s+)?(.+)$", original.strip(), re.I)
    if match:
        return _call("forget", {"fact_or_id": _clean(match.group(1))}, "Forgetting that.")
    match = re.match(r"^(?:what do you remember|what do you know about me|recall|do you remember)"
                     r"(?:\s+(?:about\s+)?(.+))?[?.!]*$", original.strip(), re.I)
    if match:
        return _call("recall", {"query": _clean(match.group(1) or "")}, "Checking my memory.")

    return None
