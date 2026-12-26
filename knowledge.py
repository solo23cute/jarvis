"""Knowledge pack: holidays, world events, teach-me lessons and game-master guides.

What Jarvis knows here, with no paid service and no internet needed:

  - Holidays and calendar events, COMPUTED from calendar rules for any year
    (fixed dates, "third Monday" rules, and the Easter computus) -- never a
    hardcoded list for one year.
  - Teach-me lessons Jarvis walks Solo through out loud, one step at a time:
    starter Spanish, French and Japanese, how technology works in plain
    words, and game-design / level-design teaching from around the world.
  - Game-master how-to-play guides, per genre and for the games Solo plays
    (Fortnite, Fall Guys, LEGO games, Injustice 2, and Solo's own games),
    written as steps the walkthrough/screen-buddy flow can show one by one.
  - Play-for-you wiring: the guides feed the existing mobile accessibility
    autoplay (JarvisAutoplayService in the Jarvis Mobile app) and the PC
    desktop agent, under Solo's standing safety rules -- permission first,
    single-player only, sessions of 1 minute to 2 hours, a STOP control the
    whole time, and never any buy / pay / delete / login taps.

Honest limits (also in docs/KNOWLEDGE-PACK.md):
  - Lunar-calendar holidays (Ramadan/Eid, Diwali, Chinese New Year, Hanukkah,
    Passover) follow moon/Hebrew calendars and are NOT rule-computed here;
    Jarvis says so and uses the news/web tools for their exact dates.
  - "What is going on in the world" beyond the calendar comes from the
    existing news tool (Google News RSS, needs internet). Nothing here
    pretends to know news that has not happened yet.
  - On mobile, an autoplay session is started inside the Jarvis app (the
    Android accessibility service only starts after Solo turns it on and
    confirms in the app). This module prepares and safety-checks the session
    plan; it does not reach into the phone and start it remotely.
"""
import math
from datetime import date, timedelta

# Set by tools.py so play-for-you tools can ask Solo yes/no (voice or keyboard),
# the same pattern app_builder uses. None = nobody to ask = never start.
confirm_callback = None


def _ask(question):
    if confirm_callback is None:
        return False
    return bool(confirm_callback(question))


# ================================================================ holidays
# Every date below is computed from a rule, for whatever year is asked about.

MON, TUE, WED, THU, FRI, SAT, SUN = range(7)  # date.weekday(): Monday is 0


def _nth_weekday(year, month, weekday, n):
    """The n-th (1-based) weekday of a month, e.g. 3rd Monday of January."""
    first = date(year, month, 1)
    shift = (weekday - first.weekday()) % 7
    return first + timedelta(days=shift + 7 * (n - 1))


def _last_weekday(year, month, weekday):
    """The last weekday of a month, e.g. last Monday of May."""
    if month == 12:
        last = date(year, 12, 31)
    else:
        last = date(year, month + 1, 1) - timedelta(days=1)
    shift = (last.weekday() - weekday) % 7
    return last - timedelta(days=shift)


def _easter(year):
    """Easter Sunday by the Anonymous Gregorian computus (valid any year)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def _season_event(year, kind):
    """Solstice/equinox date (UTC) via the Meeus polynomial approximation.

    Accurate to about a day for years anywhere near now; the doc says these
    are approximate. kind: march_equinox, june_solstice, september_equinox,
    december_solstice.
    """
    coeffs = {
        "march_equinox": (2451623.80984, 365242.37404, 0.05169, -0.00411, -0.00057),
        "june_solstice": (2451716.56767, 365241.62603, 0.00325, 0.00888, -0.00030),
        "september_equinox": (2451810.21715, 365242.01767, -0.11575, 0.00337, 0.00078),
        "december_solstice": (2451900.05952, 365242.74049, -0.06223, -0.00823, 0.00032),
    }
    c0, c1, c2, c3, c4 = coeffs[kind]
    y = (year - 2000) / 1000.0
    jd = c0 + y * (c1 + y * (c2 + y * (c3 + y * c4)))
    # Julian day -> Gregorian date (Fliegel-Van Flandern, integer part = noon UTC).
    l = int(jd + 0.5) + 68569
    n = (4 * l) // 146097
    l = l - (146097 * n + 3) // 4
    i = (4000 * (l + 1)) // 1461001
    l = l - (1461 * i) // 4 + 31
    j = (80 * l) // 2447
    day = l - (2447 * j) // 80
    l = j // 11
    month = j + 2 - 12 * l
    year_out = 100 * (n - 49) + i + l
    return date(year_out, month, day)


def holidays_for_year(year):
    """All computed holidays/events for a year: sorted [(date, name, region)]."""
    year = int(year)
    easter = _easter(year)
    fixed = [
        (date(year, 1, 1), "New Year's Day", "US + world"),
        (date(year, 2, 2), "Groundhog Day", "US"),
        (date(year, 2, 14), "Valentine's Day", "US + world"),
        (date(year, 3, 17), "St. Patrick's Day", "Ireland + US"),
        (date(year, 4, 1), "April Fools' Day", "US + world"),
        (date(year, 4, 22), "Earth Day", "world"),
        (date(year, 6, 19), "Juneteenth", "US"),
        (date(year, 7, 1), "Canada Day", "Canada"),
        (date(year, 7, 4), "Independence Day", "US"),
        (date(year, 7, 14), "Bastille Day", "France"),
        (date(year, 9, 16), "Mexican Independence Day", "Mexico"),
        (date(year, 10, 31), "Halloween", "US + world"),
        (date(year, 11, 5), "Guy Fawkes Night", "UK"),
        (date(year, 11, 11), "Veterans Day", "US"),
        (date(year, 11, 30), "St. Andrew's Day", "Scotland"),
        (date(year, 12, 24), "Christmas Eve", "US + world"),
        (date(year, 12, 25), "Christmas Day", "US + world"),
        (date(year, 12, 26), "Boxing Day", "UK + Canada + Australia"),
        (date(year, 12, 31), "New Year's Eve", "US + world"),
    ]
    ruled = [
        (_nth_weekday(year, 1, MON, 3), "Martin Luther King Jr. Day", "US"),
        (_nth_weekday(year, 2, MON, 3), "Presidents' Day", "US"),
        (_nth_weekday(year, 5, SUN, 2), "Mother's Day", "US"),
        (_last_weekday(year, 5, MON), "Memorial Day", "US"),
        (_nth_weekday(year, 6, SUN, 3), "Father's Day", "US"),
        (_nth_weekday(year, 9, MON, 1), "Labor Day", "US"),
        (_nth_weekday(year, 9, SAT, 3), "Oktoberfest begins", "Germany"),
        (_nth_weekday(year, 11, THU, 4), "Thanksgiving", "US"),
        (easter - timedelta(days=47), "Mardi Gras", "US + world"),
        (easter - timedelta(days=46), "Ash Wednesday", "Christian calendar"),
        (easter - timedelta(days=2), "Good Friday", "Christian calendar"),
        (easter, "Easter Sunday", "Christian calendar"),
        (easter + timedelta(days=1), "Easter Monday", "Christian calendar"),
    ]
    return sorted(fixed + ruled)


def calendar_events_for_year(year):
    """Rule-based world/calendar events: seasons, clock changes, meteor showers."""
    year = int(year)
    events = [
        (_season_event(year, "march_equinox"), "Spring equinox (first day of spring, approx.)"),
        (_season_event(year, "june_solstice"), "Summer solstice (longest day, approx.)"),
        (_season_event(year, "september_equinox"), "Autumn equinox (first day of fall, approx.)"),
        (_season_event(year, "december_solstice"), "Winter solstice (shortest day, approx.)"),
        (_nth_weekday(year, 3, SUN, 2), "Daylight saving time begins (US, clocks forward)"),
        (_nth_weekday(year, 11, SUN, 1), "Daylight saving time ends (US, clocks back)"),
        (date(year, 1, 3), "Quadrantids meteor shower peak"),
        (date(year, 4, 22), "Lyrids meteor shower peak"),
        (date(year, 5, 5), "Eta Aquariids meteor shower peak"),
        (date(year, 8, 12), "Perseids meteor shower peak"),
        (date(year, 10, 21), "Orionids meteor shower peak"),
        (date(year, 11, 17), "Leonids meteor shower peak"),
        (date(year, 12, 13), "Geminids meteor shower peak"),
    ]
    return sorted(events)


def _parse_day(text):
    """Parse 'YYYY-MM-DD' (or return today for empty/bad input, saying so)."""
    text = str(text or "").strip()
    if not text:
        return date.today(), ""
    try:
        y, m, d = (int(p) for p in text.split("-"))
        return date(y, m, d), ""
    except (ValueError, TypeError):
        return date.today(), f"(I could not read '{text}' as a date, so I used today.) "


def _holidays_between(start, days):
    out = []
    for year in (start.year, start.year + 1):
        for when, name, region in holidays_for_year(year):
            if start <= when < start + timedelta(days=days):
                out.append((when, name, region))
    return sorted(set(out))


def holiday_today(day=""):
    """Say whether a day is a holiday. Optional day as YYYY-MM-DD; empty means today."""
    when, note = _parse_day(day)
    names = [f"{name} ({region})" for d, name, region in holidays_for_year(when.year) if d == when]
    label = "Today" if when == date.today() else when.strftime("%A, %B %d, %Y")
    if names:
        return note + f"{label} is: " + "; ".join(names) + "."
    upcoming = _holidays_between(when + timedelta(days=1), 60)
    nxt = f" The next holiday is {upcoming[0][1]} on {upcoming[0][0].strftime('%A, %B %d')}." if upcoming else ""
    return note + f"{label} is not a holiday on my calendar.{nxt}"


def upcoming_holidays(days=60):
    """List the holidays coming up in the next N days (default 60), with dates."""
    try:
        days = min(366, max(1, int(days)))
    except (TypeError, ValueError):
        days = 60
    today = date.today()
    found = _holidays_between(today, days)
    if not found:
        return f"No holidays on my calendar in the next {days} days."
    lines = [f"Holidays in the next {days} days:"]
    for when, name, region in found:
        away = (when - today).days
        when_text = "today" if away == 0 else ("tomorrow" if away == 1 else f"in {away} days")
        lines.append(f"- {name} ({region}) — {when.strftime('%A, %B %d')}, {when_text}.")
    lines.append("Lunar-calendar holidays like Ramadan, Diwali, Chinese New Year and Hanukkah "
                 "move every year; ask me to check the news for their exact dates.")
    return "\n".join(lines)


def world_events(days=90):
    """List upcoming scheduled world/calendar events, plus today's top headlines when online."""
    try:
        days = min(366, max(1, int(days)))
    except (TypeError, ValueError):
        days = 90
    today = date.today()
    found = []
    for year in (today.year, today.year + 1):
        for when, name in calendar_events_for_year(year):
            if today <= when < today + timedelta(days=days):
                found.append((when, name))
        for when, name, _region in holidays_for_year(year):
            if today <= when < today + timedelta(days=days):
                found.append((when, name))
    found = sorted(set(found))
    lines = [f"Scheduled events in the next {days} days:"]
    if found:
        for when, name in found:
            lines.append(f"- {when.strftime('%A, %B %d')}: {name}.")
    else:
        lines.append("- Nothing scheduled on my calendar in that window.")
    # Headlines ride the existing news tool (Google News RSS, free, needs internet).
    try:
        import assistant
        headlines = assistant.news("", 3)
        if headlines and "not reachable" not in headlines:
            lines.append("")
            lines.append(headlines)
        else:
            lines.append("Live headlines need internet; the news tool could not fetch them just now.")
    except Exception:
        lines.append("Live headlines need internet; the news tool is not available right now.")
    return "\n".join(lines)


# ================================================================ teach-me
# Every lesson is a list of short steps, one idea per step, written to be
# read aloud slowly. teach() hands them out one at a time.

LESSONS = {
    "spanish_basics": {
        "title": "Spanish basics",
        "intro": "Starter Spanish: greetings, numbers, and polite words. Say each one out loud after me.",
        "steps": [
            "Hello is 'hola' (say: OH-lah). Good morning is 'buenos días' (BWAY-nos DEE-ahs).",
            "Good afternoon is 'buenas tardes'. Good night is 'buenas noches'.",
            "Please is 'por favor'. Thank you is 'gracias' (GRAH-see-ahs). You're welcome is 'de nada'.",
            "Yes is 'sí', no is 'no'. Excuse me is 'perdón'. Goodbye is 'adiós'.",
            "Numbers one to five: uno, dos, tres, cuatro, cinco (OO-no, dose, trace, KWAH-tro, SEEN-ko).",
            "Numbers six to ten: seis, siete, ocho, nueve, diez (says, see-EH-tay, OH-cho, NWAY-vay, dee-ESS).",
            "'Me llamo...' means 'my name is...'. Try: 'Me llamo Solo.'",
            "'¿Cómo estás?' means 'how are you?'. Answer 'muy bien' — very well.",
            "Great work. Practice rule: ten minutes a day beats two hours once a week. Say 'teach me spanish basics' any time to run it again.",
        ],
    },
    "french_basics": {
        "title": "French basics",
        "intro": "Starter French: greetings, numbers, and polite words. Say each one out loud after me.",
        "steps": [
            "Hello is 'bonjour' (bon-ZHOOR). It works all day until evening.",
            "Good evening is 'bonsoir'. Good night is 'bonne nuit'. Goodbye is 'au revoir' (oh ruh-VWAR).",
            "Please is 's'il vous plaît' (seel voo PLEH). Thank you is 'merci' (mair-SEE).",
            "Yes is 'oui' (wee), no is 'non'. Excuse me is 'pardon'.",
            "Numbers one to five: un, deux, trois, quatre, cinq (uh, duh, trwah, KAT-ruh, sank).",
            "Numbers six to ten: six, sept, huit, neuf, dix (seess, set, weet, nuf, deess).",
            "'Je m'appelle...' means 'my name is...'. Try: 'Je m'appelle Solo.'",
            "'Comment ça va?' means 'how are you?'. Answer 'très bien' — very well.",
            "Well done. French trick: many English words ending in -tion are the same in French. Come back any time to practice.",
        ],
    },
    "japanese_basics": {
        "title": "Japanese basics",
        "intro": "Starter Japanese: greetings and polite words, in romaji (our letters) so you can say them right away.",
        "steps": [
            "Hello in the daytime is 'konnichiwa' (kon-nee-chee-wah). Good morning is 'ohayou gozaimasu'.",
            "Good evening is 'konbanwa'. Good night is 'oyasumi nasai'. Goodbye is 'sayounara'.",
            "Thank you is 'arigatou gozaimasu' (ah-ree-GAH-toh go-zai-mahs) — the polite, always-safe version.",
            "Please is 'onegaishimasu' when asking for something. Excuse me / sorry is 'sumimasen'.",
            "Yes is 'hai', no is 'iie' (EE-ay). Japanese speakers nod a lot; 'hai' often just means 'I'm listening'.",
            "Numbers one to five: ichi, ni, san, yon, go (EE-chee, nee, sahn, yohn, goh).",
            "Numbers six to ten: roku, nana, hachi, kyuu, juu.",
            "'Watashi wa Solo desu' means 'I am Solo'. 'Hajimemashite' means 'nice to meet you'.",
            "Nice work. Japanese is built from sounds, not letters — every written syllable is said the same way every time, which makes pronunciation friendly once you know the sounds.",
        ],
    },
    "how_computers_work": {
        "title": "How computers work (plain words)",
        "intro": "How a computer works, in plain words, one piece at a time.",
        "steps": [
            "A computer is a very fast instruction-follower. It does exactly what its instructions (the program) say, billions of times a second.",
            "The brain of it is the CPU — the processor. It does the maths and makes the decisions, one tiny step at a time, incredibly fast.",
            "Memory (RAM) is the desk the CPU works on: big enough for what is open right now, and it forgets everything when the power goes off.",
            "Storage (the drive, like an SSD) is the filing cabinet: games, photos and programs live there even with the power off, but it is slower to reach than the desk.",
            "The GPU is a specialist that is brilliant at drawing pictures — it does the same simple job on thousands of pixels at once. That is why games love it.",
            "Everything on screen is numbers underneath. Pictures, music and words are all stored as patterns of 1s and 0s that the parts agree how to read.",
            "When a computer feels slow, it is usually waiting: on the drive, on the internet, or on one part that cannot keep up with the rest.",
            "That is the whole picture: instructions, a fast worker, a desk, a filing cabinet, and a drawing specialist.",
        ],
    },
    "how_the_internet_works": {
        "title": "How the internet works (plain words)",
        "intro": "How the internet works, in plain words, one piece at a time.",
        "steps": [
            "The internet is a network of computers connected by cables and radio waves, all agreeing to pass messages for each other.",
            "Every connected computer has an address, called an IP address — like a phone number for machines.",
            "Names like twitch.tv are friendly labels. A system called DNS is the phone book that turns a name into an address.",
            "Your message is chopped into small packets. Each packet finds its own way across the network and they are reassembled at the other end — like posting a book one page per envelope.",
            "A server is just a computer whose job is to answer: it stores the website or video and sends copies to whoever asks politely.",
            "Wi-Fi is only the last few metres — your device talking to your router. The router is the doorway between your home and the whole network.",
            "Download speed is how fast pages of the book arrive; ping (latency) is how long one page takes to make the trip. Games care about ping more than speed.",
            "That is the internet: addresses, a phone book, packets, and computers that answer.",
        ],
    },
    "what_is_ai": {
        "title": "What AI is (plain words)",
        "intro": "What artificial intelligence is, in plain words — including the honest limits.",
        "steps": [
            "An AI model is a program that learned patterns from a huge pile of examples, instead of being given step-by-step rules.",
            "A language model (like the brain Jarvis talks with) learned the patterns of words: given the words so far, it predicts good words to say next.",
            "Because it predicts patterns, it can sound confident and still be wrong. Checking facts against a real source is always fair game.",
            "Training is the learning phase: slow and expensive. Answering you is the using phase: fast, one reply at a time.",
            "AI does not get tired or bored, but it also does not truly understand the way you do — it is pattern-matching at enormous scale.",
            "Good uses: drafting, explaining, translating, brainstorming, and doing the boring first pass so you can judge and fix.",
            "Rule of thumb: let AI draft and explain; let humans decide and verify. That is exactly how Jarvis and lilbear are set up to work with you.",
        ],
    },
    "how_a_game_runs": {
        "title": "How a video game runs (plain words)",
        "intro": "What your PC or phone is doing while a game runs, one piece at a time.",
        "steps": [
            "A game is a loop: read the controls, update the world, draw the picture, repeat — 30 to 120 times every second. Each turn of the loop is one frame.",
            "Update means: move the characters, check what bumped into what (collision), and run the rules — points, damage, timers.",
            "Drawing means the GPU builds the picture from shapes (models), skins (textures) and lights, then puts it on screen.",
            "If updating or drawing takes too long, frames arrive late and the game stutters. Lower graphics settings make each frame cheaper to draw.",
            "Loading screens exist because the filing cabinet (storage) is slower than the desk (RAM): the game moves the next area onto the desk before you reach it.",
            "Sound runs on its own track beside the loop, which is why music can keep playing while the picture hitches — and why choppy music means the whole machine is straining.",
            "That loop — input, update, draw — is every game you have ever played, from Puffle Rush to Fortnite.",
        ],
    },
    "game_design_basics": {
        "title": "Game design basics",
        "intro": "How good games are designed, one idea at a time — the same ideas I use when I help with your games.",
        "steps": [
            "Start with the core loop: the one thing the player does again and again — jump, match, drive, build. If the loop is fun for ten seconds, it can be fun for ten hours.",
            "Teach by playing: show one mechanic in a safe place, test it gently, then twist it. Never explain with a wall of text what one safe room can teach.",
            "Difficulty should climb in small steps with rest stops. A fair hard level feels like your fault when you fail; an unfair one feels like the game's fault.",
            "Reward exploring: put the good stuff slightly off the main path so curious players feel clever.",
            "Every game needs a goal the player can say in one sentence, and feedback that makes every action feel answered — a sound, a sparkle, a number going up.",
            "Playtest with fresh eyes. The first person who plays your level will find the confusing part in under a minute — that is gold, not criticism.",
            "Scope is a design skill: one polished world beats five half-finished ones. Finish small, then grow.",
        ],
    },
    "level_design_basics": {
        "title": "Level design basics",
        "intro": "How to design levels players love, drawing on level traditions from around the world.",
        "steps": [
            "Make the goal visible early. If the player can see where they are headed in the first few seconds, they relax and explore.",
            "Teach, test, twist: introduce a mechanic safely, test it with a small challenge, then combine it with another for the twist.",
            "Use landmarks — one big, unmistakable thing per area (a tower, a red tree, a giant statue). Players navigate by landmarks, not by maps. Disney's park designers call these 'weenies': they pull you forward.",
            "Japan's four-beat structure, kishotenketsu, shapes classic platformer levels: introduce, develop, twist, conclude. A level that surprises in beat three is remembered for years.",
            "Loops beat dead ends: a shortcut back to a place the player knows makes a world feel connected and bigger than it is.",
            "Pace like music: tension, release, tension, release. A quiet room after a hard fight is part of the design, not a gap in it.",
            "German euro board-game design teaches elegance: every rule must earn its place. If a mechanic does not change a decision, cut it.",
            "Always check the level can be finished, and that a brand-new player can finish level one without instructions. Then it is ready.",
        ],
    },
    "ideas_for_your_games": {
        "title": "Making good ideas for your own games",
        "intro": "How to come up with strong original ideas for your games — and how to ask me for them any time.",
        "steps": [
            "Steal the feeling, never the thing: you may chase 'fast and bouncy like a kart racer', but the characters, art, names and maps must be yours. That is the line Jarvis always builds on.",
            "Mix two things you love that do not usually meet: puffles plus a cooking contest, a bear plus a detective agency. The mix is where original ideas live.",
            "Design for your player first: your Cubs like cozy and funny with a little chaos — an idea that fits them beats a copy of what is trending.",
            "Give every game one sentence: 'a runner where you rescue puffles by colour-matching their doors'. If you cannot say it in one sentence, the idea is not ripe yet.",
            "Prototype the riskiest part first. If the fun part is the grappling hook, build only the hook and a grey room before any art.",
            "Keep an idea notebook: one line per idea, no judging on the day you write it. Judge next week, with tea.",
            "Ask me any time: 'Jarvis, game design ideas for Puffle Rush' — I keep a suggestion list for each of your games.",
        ],
    },
}


def list_lessons():
    """List every teach-me lesson Jarvis can walk you through, step by step."""
    lines = ["Teach-me lessons (say 'teach me' plus the topic):"]
    for key, lesson in LESSONS.items():
        lines.append(f"- {key.replace('_', ' ')}: {lesson['title']} ({len(lesson['steps'])} steps).")
    lines.append("I read one step at a time and wait for you to say 'next'.")
    return "\n".join(lines)


def _find_lesson(topic):
    key = str(topic or "").strip().lower().replace(" ", "_").replace("-", "_")
    if key in LESSONS:
        return key, LESSONS[key]
    for k, lesson in LESSONS.items():
        if key and (key in k or k in key or key in lesson["title"].lower()):
            return k, lesson
    return "", None


def teach(topic, step=0):
    """Teach a topic step by step, one step at a time. step=0 starts; then pass 2, 3, ... for the next step."""
    key, lesson = _find_lesson(topic)
    if lesson is None:
        return ("I don't have a lesson called that yet. " + list_lessons())
    try:
        step = int(step)
    except (TypeError, ValueError):
        step = 0
    total = len(lesson["steps"])
    if step <= 0:
        return (f"{lesson['title']}. {lesson['intro']}\n"
                f"Step 1 of {total}: {lesson['steps'][0]}\n"
                "Say 'next step' when you are ready, or 'teach me' another topic to switch.")
    if step > total:
        return (f"That was the whole lesson: {lesson['title']} ({total} steps). "
                "Say 'teach me' plus a topic for another one.")
    return (f"{lesson['title']}, step {step} of {total}: {lesson['steps'][step - 1]}\n"
            + ("Last step — lesson complete. Nice work." if step == total
               else "Say 'next step' when you are ready."))


# Original, per-game suggestion lists for Solo's own games. Ideas only --
# feelings and feature types, always original implementation.
GAME_IDEAS = {
    "armyverse": [
        "A neighbourhood favour board: small jobs for the people on your street (drive Mrs. Lee to the clinic, find a lost dog) that raise your standing on that block — the whole city slowly learns your name, district by district.",
        "Weather radio with a real voice: when a storm event rolls in, the in-game radio interrupts music with the alert AND the evacuation destination, exactly like your world-weather design promises.",
        "A 'first car' ceremony: the game remembers the first vehicle each character ever owns and lets you keep it forever in a home garage, dents and all — players get attached to things with history.",
        "Rival radio hosts: two in-game DJs who comment on things YOU did in the world (a heist, a rescue, winning mayor) from opposite viewpoints — cheap to write, makes the world feel watched.",
    ],
    "puffle_rush": [
        "Colour-door rescue levels: each puffle must be rolled to the door painted its own colour; wrong door, gentle bounce and a giggle sound — perfect cozy puzzle twist on the runner.",
        "A weekly 'long-lost puffle' — one hidden puffle appears in an old level every week, so finished levels keep a reason to be replayed.",
        "Puffle postcards: finishing a world sends a postcard picture of that world to the Beardex, so the collection tells the story of where you have been.",
    ],
    "candy_rush": [
        "Recipe levels: each level is 'cooking' one candy recipe — collect the ingredients in order and the finished sweet appears in a recipe book players can fill.",
        "Sweet-and-sour gates: gates that flip a candy between sweet (safe) and sour (fast but slippery) — one tap, big strategy, very Candy Rush.",
        "A candy museum between worlds: every candy type you have ever collected on display, with the level where you first found it.",
    ],
    "super_bear_rush": [
        "Den decorating with level souvenirs: every world leaves one trophy for the Den — a tiny cactus from the desert world, a snow globe from the ice world — so progress is something you can walk around in.",
        "Shadow-clone time trials: race your own shadow clone's best run on any finished level; beat it for the third star's bonus.",
        "Helper-bear requests: the helper bear sometimes asks YOU for an item from a specific world, turning old levels into delivery quests through the mystery portals.",
    ],
    "spritehollow": [
        "Seasonal strays: a few SpriteHollow creatures only wander the city in certain in-game seasons, so collectors keep checking back all year.",
        "A lost-and-found board at the shelter: strays you feed three days in a row show up there with a little name tag you chose — kindness made visible.",
    ],
    "general": [
        "One-sentence test: describe the game in one sentence; if a stranger gets it, the idea is ready to prototype.",
        "Prototype the riskiest mechanic in a grey room before any art — fun first, pretty second.",
        "Add one thing only YOUR game has: a mascot habit, a sound, a ritual. Signature details are what players remember and imitate.",
    ],
}


def game_design_ideas(game="general"):
    """Give original game-design suggestions for one of Solo's games (or 'general')."""
    key = str(game or "general").strip().lower().replace(" ", "_").replace("-", "_")
    ideas = GAME_IDEAS.get(key)
    label = key.replace("_", " ")
    if ideas is None:
        return ("I keep idea lists for: " + ", ".join(k.replace("_", " ") for k in GAME_IDEAS)
                + ". Here are general ones:\n- " + "\n- ".join(GAME_IDEAS["general"]))
    return (f"Original ideas for {label} (yours to use, built the original way):\n- "
            + "\n- ".join(ideas)
            + "\nWant more? Say 'game design ideas for " + label + "' again and I will vary them, "
              "or ask me to teach level design basics.")


# ================================================================ game guides
# Structured so the teach-me / screen-buddy flow can show one step at a time,
# on phone or PC. "mode" drives play-for-you safety: autoplay is only ever
# allowed for guides marked "single_player".

GUIDES = {
    "fortnite": {
        "title": "Fortnite (Battle Royale)",
        "mode": "online",
        "goal": "Be the last player (or squad) standing out of 100 as the storm circle shrinks.",
        "controls": {
            "phone": "Left thumb moves, right thumb aims; tap buttons to jump, crouch, shoot, build and open doors/chests.",
            "pc": "WASD moves, mouse aims, left-click shoots, E interacts, Q or F builds, Space jumps, Shift sprints.",
        },
        "steps": [
            "In the lobby, pick Battle Royale and ready up. While the bus flies, look at the map and pick a quiet landing spot away from the bus path for an easier start.",
            "Glide to a building roof or a house with chests. Loot fast: a weapon, shield potions, and materials from furniture and walls.",
            "Drink small shields first, then big ones, to reach 100 shield. Keep moving toward the circle when the storm timer runs down.",
            "Build a wall the moment someone shoots at you — in build mode, one wall between you and the shots buys time to heal or run.",
            "Fight from high ground and from cover. Third-party fights (joining a fight already happening) are the easiest wins.",
            "Late game: stay at the circle's edge, keep materials up, and let the other players fight each other. Last one standing wins.",
        ],
        "tips": [
            "Sound is information: turn on visual sound effects in settings if hearing footsteps is hard.",
            "Land, loot, shield, rotate — that rhythm wins more games than fancy aim.",
        ],
        "safe_buttons": [],
    },
    "fall_guys": {
        "title": "Fall Guys",
        "mode": "online",
        "goal": "Qualify through silly obstacle rounds and be the last bean standing in the final.",
        "controls": {
            "phone": "On-screen stick moves; buttons jump, dive and grab.",
            "pc": "WASD or stick moves, Space jumps, Shift (or Ctrl) dives, and holding the grab button holds ledges, eggs and other players.",
        },
        "steps": [
            "Race rounds: run the course, jump gaps, and dive at the end of slopes to gain speed. Follow the crowd to learn the route the first time.",
            "Survival rounds: stay away from edges and moving sweepers; the middle is usually safest.",
            "Team rounds: do your job simply — push your ball, guard your zone — and don't chase the other team's side.",
            "Finals: stay calm, take the safe line, and let others fall. In Hex-A-Gone, hop slowly tile to tile to save floor.",
            "Grabbing: hold grab near a ledge to climb it; grab a tail or a crown and run in open space, not corners.",
        ],
        "tips": [
            "Diving right after a jump goes farther than jumping alone.",
            "Camera forward, bean forward — most falls come from fighting the camera.",
        ],
        "safe_buttons": [],
    },
    "lego": {
        "title": "LEGO games (LEGO Star Wars, Harry Potter, Marvel, City and friends)",
        "mode": "single_player",
        "goal": "Play through the story, smash LEGO objects for studs, solve simple puzzles, and unlock characters for Free Play.",
        "controls": {
            "phone": "On-screen stick moves; buttons jump, attack, build and swap character.",
            "pc": "Arrow keys or WASD move, Space jumps, J/K or mouse buttons attack and use abilities, U swaps character.",
        },
        "steps": [
            "Follow the story path and smash everything smashable — studs are the money, and blue studs are worth the most.",
            "When you are stuck, the answer is almost always: smash more things, then build the bouncing pile of bricks.",
            "Each character has an ability (explosions, magic, strength, hacking). Swap to the one whose icon matches the puzzle.",
            "Gold and silver objects need special abilities — remember them and come back in Free Play with the right character.",
            "True Jedi / True Hero: fill the stud meter in a level for the bonus. Collect studs before exploring side rooms.",
            "Red bricks unlock fun extras like stud multipliers — turn those on first and every replay pays more.",
        ],
        "tips": [
            "You cannot really fail: falling or breaking apart just costs a few studs.",
            "Co-op drop-in: a second player can join any time by pressing start on a second controller.",
        ],
        "safe_buttons": ["play", "start", "continue", "next", "ok", "retry"],
    },
    "injustice_2": {
        "title": "Injustice 2",
        "mode": "both",
        "goal": "Win fighting matches with DC heroes and villains; story mode is single-player, versus can be online.",
        "controls": {
            "phone": "Tap and swipe to attack, hold to block, swipe back to dash away; special moves are buttons on screen.",
            "pc": "Light, medium and heavy attacks on three buttons, block by holding back, throws and interactables on their own keys — check Settings > Controls for your layout.",
        },
        "steps": [
            "Learn one character first. In practice mode, learn: one fast combo, one launcher, and your character's best special move.",
            "Block more than you attack. Hold back, let the enemy finish their string, then take your turn — most beginner wins come from patience.",
            "Use the stage: interactables (flashing objects) are free damage, and cornering the enemy limits their escapes.",
            "Meter: spend it to power up a special move or to clash; save it when you are learning — health first, style later.",
            "Story mode: watch the cutscenes like a movie and treat fights as practice; difficulty can be lowered any time in settings.",
            "Online versus is against real people — play story and towers first until your one character feels automatic.",
        ],
        "tips": [
            "Autoplay note: I can only ever autoplay the single-player story/towers — never online versus.",
            "Losing to one move? Practice mode lets the dummy repeat that move so you can find the answer.",
        ],
        "safe_buttons": ["play", "start", "continue", "next", "ok", "retry", "story"],
    },
    "puffle_rush": {
        "title": "Puffle Rush (Solo's game)",
        "mode": "single_player",
        "goal": "Run the course, collect and rescue puffles, and reach the end of each level.",
        "controls": {
            "phone": "Tap or swipe to steer and jump; on-screen buttons on touch devices.",
            "pc": "Arrow keys or WASD steer; Space jumps.",
        },
        "steps": [
            "Start the level and follow the main path; puffles off the path are the bonus, so peek down side routes.",
            "Keep a steady pace — most misses come from rushing a jump you already know.",
            "Watch for the level's special feature (doors, gates, weather) in the first ten seconds; every level teaches its trick early.",
            "Finish the level to bank your puffles; replay any level any time to find the ones you missed.",
        ],
        "tips": ["This is a single-player game, so autoplay is allowed here under your safety rules."],
        "safe_buttons": ["play", "start", "next", "continue", "level", "go", "retry", "ok"],
    },
    "candy_rush": {
        "title": "Candy Rush (Solo's game)",
        "mode": "single_player",
        "goal": "Race through candy levels, collect the sweets and pets, and finish each recipe course.",
        "controls": {
            "phone": "Tap or swipe to steer and jump; on-screen buttons on touch devices.",
            "pc": "Arrow keys or WASD steer; Space jumps.",
        },
        "steps": [
            "Follow the candy trail — it usually marks the safe line through the level.",
            "Collect ingredients in the order the recipe shows when a recipe level starts.",
            "Slow down at gates and moving candy; one calm pass beats three fast crashes.",
            "Bank your collection at the finish, then check the museum/recipe book to see what is still missing.",
        ],
        "tips": ["Single-player, so autoplay is allowed here under your safety rules."],
        "safe_buttons": ["play", "start", "next", "continue", "level", "go", "retry", "ok"],
    },
    "spritehollow": {
        "title": "SpriteHollow (Solo's game)",
        "mode": "single_player",
        "goal": "Explore, meet and collect the hollow's sprites and creatures, and complete each area.",
        "controls": {
            "phone": "Tap where to go; on-screen buttons interact.",
            "pc": "Mouse or arrow keys move; Enter/click interacts.",
        },
        "steps": [
            "Walk the area slowly once — note where creatures appear and what they react to.",
            "Feed or help a creature the way its entry in your collection suggests; kindness unlocks most of SpriteHollow.",
            "Check your collection after each new friend so you know which areas still hide someone.",
        ],
        "tips": ["Single-player, so autoplay is allowed here under your safety rules."],
        "safe_buttons": ["play", "start", "next", "continue", "go", "ok", "collect"],
    },
    "super_bear_rush": {
        "title": "Super Bear Rush (Solo's game)",
        "mode": "single_player",
        "goal": "Explore branching 3D worlds, earn three stars per level, find the hidden puffles, and light the portal.",
        "controls": {
            "phone": "Virtual stick moves the bear; buttons jump, roll and toss.",
            "pc": "WASD moves, Space jumps, Shift rolls.",
        },
        "steps": [
            "Explore the whole branch before the flag — hidden puffles are the bonus and they hide off the main path.",
            "Three stars finish a level for real: finish it, find its secrets, and beat its challenge.",
            "If the level has a boss, the portal only lights after the boss — save your buddy's skill for the boss's charge.",
            "No boss? Reach and climb the flag to open the portal.",
            "Toss a Honey Orb at a wild puffle to catch it for the Den; check the Beardex to see who is still missing.",
        ],
        "tips": ["Single-player, so autoplay is allowed here under your safety rules."],
        "safe_buttons": ["play", "start", "next", "continue", "level", "go", "retry", "ok"],
    },
    # ---- genre guides -------------------------------------------------
    "shooter": {
        "title": "Shooter games (genre guide)",
        "mode": "varies",
        "goal": "Aim, use cover, and complete the mission or outlast the other side.",
        "controls": {
            "phone": "Left stick moves, right side aims; fire, aim-down-sights, jump and crouch buttons.",
            "pc": "WASD + mouse; left-click fire, right-click aim, R reload, Shift sprint, Ctrl/C crouch.",
        },
        "steps": [
            "Set your sensitivity so one comfortable swipe turns you about half-way around; lower is steadier.",
            "Move cover to cover; never stand in the open to reload.",
            "Aim at chest height while moving — heads move, chests are big.",
            "Learn one map at a time in the safest mode the game offers.",
        ],
        "tips": ["Most big shooters are online games — autoplay never applies to those."],
        "safe_buttons": [],
    },
    "racing": {
        "title": "Racing games (genre guide)",
        "mode": "varies",
        "goal": "Finish first (or fastest) by taking clean lines and not crashing.",
        "controls": {
            "phone": "Tilt or on-screen wheel steers; pedals as buttons.",
            "pc": "Arrows/WASD or a wheel; brake before the corner, accelerate out of it.",
        },
        "steps": [
            "Brake in a straight line BEFORE the corner, then steer, then accelerate out.",
            "Follow the racing line: wide in, clip the inside, wide out.",
            "One clean lap beats three crashed fast laps — consistency is speed.",
            "Learn braking points by landmarks: a sign, a shadow, a kerb colour.",
        ],
        "tips": ["Time trials are single-player in most racers; online races are never autoplayed."],
        "safe_buttons": ["play", "start", "race", "next", "continue", "retry", "ok"],
    },
    "fighting": {
        "title": "Fighting games (genre guide)",
        "mode": "varies",
        "goal": "Read the opponent, block their string, and punish with the combo you know best.",
        "controls": {
            "phone": "Tap/swipe attacks and on-screen special buttons (mobile fighters).",
            "pc": "Stick/d-pad moves; light/medium/heavy buttons; hold back to block.",
        },
        "steps": [
            "Block first. Most rounds are lost by attacking into the opponent's turn.",
            "Learn ONE combo until it is automatic; depth beats variety while learning.",
            "Practice mode is the real school: set the dummy to repeat the move that beats you.",
            "Play story/arcade before online — real people are the exam, not the lesson.",
        ],
        "tips": ["Story and arcade modes are single-player; online versus is never autoplayed."],
        "safe_buttons": ["play", "start", "continue", "next", "ok", "retry", "story", "arcade"],
    },
    "puzzle": {
        "title": "Puzzle games (genre guide)",
        "mode": "single_player",
        "goal": "Solve each board or room with the fewest, smartest moves.",
        "controls": {
            "phone": "Tap and drag pieces; pinch to zoom on big boards.",
            "pc": "Mouse drags; keyboard shortcuts for undo/restart in most games.",
        },
        "steps": [
            "Look before you touch: find the goal shape first, then work backwards.",
            "Use undo freely — puzzles are thinking games, not reflex games.",
            "Stuck for five minutes? Change the angle: rotate, zoom out, or solve a different corner.",
            "Match games: set up cascades from the bottom; combos you plan beat combos you find.",
        ],
        "tips": ["Single-player by nature — autoplay is allowed under your safety rules."],
        "safe_buttons": ["play", "start", "next", "continue", "level", "ok", "retry"],
    },
    "platformer": {
        "title": "Platformer games (genre guide)",
        "mode": "single_player",
        "goal": "Jump, climb and explore to the goal, collecting what the level hides.",
        "controls": {
            "phone": "Virtual stick + jump button; some use swipe-to-jump.",
            "pc": "Arrows/WASD move, Space jumps; hold jump for a higher jump in most games.",
        },
        "steps": [
            "Learn your jump: how far and how high, in a safe spot, before any hard section.",
            "Watch an enemy's patrol once before crossing it — patterns are promises.",
            "Coins and sparkles usually mark the intended path; a trail going up means a secret.",
            "After a hard section, expect a checkpoint or a rest — push a little further before giving up.",
        ],
        "tips": ["Single-player by nature — autoplay is allowed under your safety rules."],
        "safe_buttons": ["play", "start", "next", "continue", "level", "go", "retry", "ok"],
    },
}


def _find_guide(name):
    key = str(name or "").strip().lower().replace(" ", "_").replace("-", "_").replace("'", "")
    aliases = {
        "fort_nite": "fortnite", "fallguys": "fall_guys", "fall_guy": "fall_guys",
        "lego_games": "lego", "lego_star_wars": "lego", "lego_harry_potter": "lego",
        "lego_marvel": "lego", "injustice2": "injustice_2", "injustice": "injustice_2",
        "puffle": "puffle_rush", "candy": "candy_rush", "superbearrush": "super_bear_rush",
        "shooters": "shooter", "fps": "shooter", "racer": "racing", "race": "racing",
        "fighter": "fighting", "puzzles": "puzzle", "platformers": "platformer",
        "party_platformer": "fall_guys", "party": "fall_guys",
    }
    key = aliases.get(key, key)
    if key in GUIDES:
        return key, GUIDES[key]
    for k, guide in GUIDES.items():
        if key and (key in k or k in key):
            return k, guide
    return "", None


def list_game_guides():
    """List every game and genre Jarvis has a how-to-play guide for."""
    lines = ["How-to-play guides I have:"]
    for key, guide in GUIDES.items():
        lines.append(f"- {guide['title']} ({key.replace('_', ' ')}) — {guide['mode'].replace('_', ' ')}.")
    lines.append("Say 'how to play' plus a name and I will walk you through it step by step.")
    return "\n".join(lines)


def how_to_play(game, step=0, device=""):
    """Teach how to play a game or genre, one step at a time. step=0 starts; device can be 'phone' or 'pc'."""
    key, guide = _find_guide(game)
    if guide is None:
        return "I don't have a guide for that one yet. " + list_game_guides()
    try:
        step = int(step)
    except (TypeError, ValueError):
        step = 0
    total = len(guide["steps"])
    dev = str(device or "").strip().lower()
    controls = ""
    if dev in guide["controls"]:
        controls = f"Controls ({dev}): {guide['controls'][dev]}\n"
    elif step <= 0:
        controls = (f"Controls (phone): {guide['controls']['phone']}\n"
                    f"Controls (PC): {guide['controls']['pc']}\n")
    if step <= 0:
        return (f"{guide['title']}. Goal: {guide['goal']}\n{controls}"
                f"Step 1 of {total}: {guide['steps'][0]}\n"
                "Say 'next step' when you are ready.")
    if step > total:
        tips = " ".join(guide["tips"])
        return f"That is the whole guide for {guide['title']}. Tips: {tips}"
    return (f"{guide['title']}, step {step} of {total}: {guide['steps'][step - 1]}\n"
            + ("Last step. Tips: " + " ".join(guide["tips"]) if step == total
               else "Say 'next step' when you are ready."))


# ================================================================ play for you
# Solo's standing safety rules, enforced here AND in the mobile service:
#   - permission is asked first, every time;
#   - single-player / offline games only -- online, multiplayer, ranked and
#     competitive play is REFUSED (no cheating, ever);
#   - sessions run 1 minute to 2 hours (the service clamps to that too);
#   - a floating red STOP button is on screen for the whole session;
#   - buy / pay / delete / login / password controls are never tapped;
#   - the service learns each game separately (per-game profiles).

MIN_MINUTES, MAX_MINUTES = 1, 120
AUTOPLAY_STYLES = ("active", "gentle", "learn")


def _clamp_minutes(minutes):
    try:
        value = int(minutes)
    except (TypeError, ValueError):
        value = 30
    return max(MIN_MINUTES, min(MAX_MINUTES, value)), value


def _autoplay_verdict(guide):
    """(allowed, note) for a guide under the single-player rule."""
    if guide is None:
        return False, "I don't have a how-to-play guide for that game, so I can't play it for you yet."
    if guide["mode"] == "single_player":
        return True, ""
    if guide["mode"] == "both":
        return True, ("Only the single-player parts (story / towers / arcade) — never online versus. "
                      "If the game shows an online screen, autoplay stops itself.")
    return False, (f"{guide['title']} is online or varies by mode, and autoplay is single-player only. "
                   "I will never autoplay online, multiplayer, ranked or competitive play.")


def autoplay_plan(game, minutes=30, style="active"):
    """Build the safety-checked autoplay session plan for a game, without starting anything."""
    key, guide = _find_guide(game)
    allowed, note = _autoplay_verdict(guide)
    if not allowed:
        return note
    minutes, asked = _clamp_minutes(minutes)
    style = str(style or "active").strip().lower()
    if style not in AUTOPLAY_STYLES:
        style = "active"
    clamp_note = f" (you asked for {asked}; sessions run {MIN_MINUTES} to {MAX_MINUTES} minutes)" if asked != minutes else ""
    lines = [
        f"Autoplay plan for {guide['title']}: {minutes} minutes, {style} style{clamp_note}.",
        f"Goal it plays toward: {guide['goal']}",
    ]
    if note:
        lines.append(note)
    if guide["safe_buttons"]:
        lines.append("Buttons it may tap (learned per game, from the guide): "
                     + ", ".join(guide["safe_buttons"]) + ".")
    lines.append("It will never tap buy, pay, purchase, delete, login or password controls, "
                 "and it stops itself if an online/multiplayer/ranked screen appears.")
    lines.append("A red STOP button floats over the game for the whole session — tap it any time.")
    lines.append("Guide steps it follows:")
    for i, step_text in enumerate(guide["steps"], 1):
        lines.append(f"  {i}. {step_text}")
    return "\n".join(lines)


def play_game_for_me(game, minutes=30, style="active"):
    """Ask permission, then prepare an autoplay session for a single-player game on the phone (1-120 minutes)."""
    key, guide = _find_guide(game)
    allowed, note = _autoplay_verdict(guide)
    if not allowed:
        return note + " I can still teach you how to play it — say 'how to play " + str(game) + "'."
    minutes, _asked = _clamp_minutes(minutes)
    plan = autoplay_plan(game, minutes, style)
    question = (f"Start autoplay for {guide['title']} for {minutes} minutes? "
                "Single-player only, red STOP button on screen the whole time, "
                "and it never taps buy, pay, delete or login.")
    if not _ask(question):
        return ("Okay — I have not started anything. Here is the plan for when you want it:\n" + plan)
    return ("Permission given. " + plan + "\n"
            "To start it: open Jarvis on your phone, go to the Games tab (Autoplay), "
            "pick this game, set " + str(minutes) + " minutes, and tap Start autoplay. "
            "Android only lets the session start inside the app, after you turned on "
            "Jarvis Autoplay in Accessibility settings — that is Google's rule, not mine. "
            "The STOP button stays on screen the whole session.")


def play_on_pc(game):
    """Ask permission, then hand a single-player game's guide to the PC desktop agent as a task."""
    key, guide = _find_guide(game)
    allowed, note = _autoplay_verdict(guide)
    if not allowed:
        return note + " The PC agent follows the same single-player rule."
    if not _ask(f"Let the PC agent play {guide['title']} for you, following its how-to-play guide? "
                "It clicks and types for real; press ESC or say stop to end it."):
        return "Okay — I have not started the PC agent."
    task = (f"Play the single-player game {guide['title']} for the user, following this guide. "
            f"Goal: {guide['goal']} Steps: " + " ".join(f"{i + 1}. {s}" for i, s in enumerate(guide["steps"]))
            + " Never click anything about buying, paying, deleting, logging in, online play, "
              "multiplayer or ranked matches. If an online screen appears, stop and report.")
    try:
        import desktop_agent
        started = desktop_agent.start_background(task)
    except Exception as exc:
        return (f"The PC agent could not start here ({exc}). The task it would run is:\n" + task)
    mode = ""
    try:
        mode = desktop_agent.current_mode()
    except Exception:
        pass
    return (f"PC agent started for {guide['title']}" + (f" in {mode} mode" if mode else "")
            + ". It works one small action at a time and checks risky clicks; "
              "press ESC on the PC or say 'stop the agent' to end it. "
              "Honest limit: the PC agent plays by looking at the screen with the vision model, "
              "so it is a helper, not a pro player — fast or precise games may beat it.")


TOOLS = {
    "holiday_today": holiday_today,
    "upcoming_holidays": upcoming_holidays,
    "world_events": world_events,
    "list_lessons": list_lessons,
    "teach": teach,
    "game_design_ideas": game_design_ideas,
    "list_game_guides": list_game_guides,
    "how_to_play": how_to_play,
    "autoplay_plan": autoplay_plan,
    "play_game_for_me": play_game_for_me,
    "play_on_pc": play_on_pc,
}
