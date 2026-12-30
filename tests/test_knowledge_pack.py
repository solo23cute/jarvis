"""Tests for the knowledge pack: knowledge.py (holidays, teach-me, game guides,
play-for-you safety wiring).

Run them with:  python -m pytest tests/test_knowledge_pack.py
"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import knowledge as k


def _by_name(year):
    return {name: when for when, name, _region in k.holidays_for_year(year)}


# ------------------------------------------------------------------ holidays

def test_fixed_holidays_any_year():
    for year in (2024, 2026, 2030, 1999):
        by_name = _by_name(year)
        assert by_name["Christmas Day"] == date(year, 12, 25)
        assert by_name["New Year's Day"] == date(year, 1, 1)
        assert by_name["Independence Day"] == date(year, 7, 4)
        assert by_name["Halloween"] == date(year, 10, 31)
        assert by_name["Valentine's Day"] == date(year, 2, 14)
        assert by_name["Canada Day"] == date(year, 7, 1)
        assert by_name["Bastille Day"] == date(year, 7, 14)


def test_nth_weekday_holidays():
    assert _by_name(2024)["Thanksgiving"] == date(2024, 11, 28)
    assert _by_name(2025)["Thanksgiving"] == date(2025, 11, 27)
    assert _by_name(2026)["Thanksgiving"] == date(2026, 11, 26)
    assert _by_name(2030)["Thanksgiving"] == date(2030, 11, 28)
    assert _by_name(2024)["Martin Luther King Jr. Day"] == date(2024, 1, 15)
    assert _by_name(2026)["Martin Luther King Jr. Day"] == date(2026, 1, 19)
    assert _by_name(2025)["Mother's Day"] == date(2025, 5, 11)
    assert _by_name(2026)["Mother's Day"] == date(2026, 5, 10)
    assert _by_name(2025)["Memorial Day"] == date(2025, 5, 26)
    assert _by_name(2026)["Memorial Day"] == date(2026, 5, 25)
    assert _by_name(2026)["Father's Day"] == date(2026, 6, 21)
    assert _by_name(2026)["Labor Day"] == date(2026, 9, 7)
    assert _by_name(2026)["Presidents' Day"] == date(2026, 2, 16)


def test_easter_computus():
    assert _by_name(2024)["Easter Sunday"] == date(2024, 3, 31)
    assert _by_name(2025)["Easter Sunday"] == date(2025, 4, 20)
    assert _by_name(2026)["Easter Sunday"] == date(2026, 4, 5)
    by_name = _by_name(2026)
    assert by_name["Good Friday"] == date(2026, 4, 3)
    assert by_name["Mardi Gras"] == date(2026, 2, 17)
    assert by_name["Ash Wednesday"] == date(2026, 2, 18)


def test_holidays_sorted_and_in_year():
    for year in (2025, 2027):
        days = [when for when, _n, _r in k.holidays_for_year(year)]
        assert days == sorted(days)
        assert all(d.year == year for d in days)


def test_holiday_today_tool():
    assert "Christmas Day" in k.holiday_today("2026-12-25")
    assert "Thanksgiving" in k.holiday_today("2026-11-26")
    assert "not a holiday" in k.holiday_today("2026-07-15")


def test_daylight_saving_rules():
    events = dict((name, when) for when, name in k.calendar_events_for_year(2026))
    assert events["Daylight saving time begins (US, clocks forward)"] == date(2026, 3, 8)
    assert events["Daylight saving time ends (US, clocks back)"] == date(2026, 11, 1)
    events = dict((name, when) for when, name in k.calendar_events_for_year(2025))
    assert events["Daylight saving time begins (US, clocks forward)"] == date(2025, 3, 9)
    assert events["Daylight saving time ends (US, clocks back)"] == date(2025, 11, 2)


import contextlib


@contextlib.contextmanager
def _real_modules(*names):
    """Swap parked fake modules for the real ones, then put the fakes back.

    tests/test_second_brain.py (which landed after this pack was first built)
    parks fake "brain"/"tools"/"assistant" modules in sys.modules at import
    time, and its own tests need them there — so any fake swapped out here is
    restored afterwards, even when the real import fails. A parked module
    counts as fake when it has no __file__.
    """
    import importlib

    parked = {}
    try:
        for name in names:
            mod = sys.modules.get(name)
            if mod is not None and getattr(mod, "__file__", None) is not None:
                continue  # the real module is already in place
            parked[name] = mod
            sys.modules.pop(name, None)
        yield {name: importlib.import_module(name) for name in names}
    finally:
        for name, mod in parked.items():
            if mod is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = mod


def test_world_events_tool_offline_safe():
    with _real_modules("assistant") as mods:
        assistant = mods["assistant"]
        original = assistant.news
        assistant.news = lambda topic="", max_results=5: "News is not reachable right now: offline"
        try:
            out = k.world_events(120)
        finally:
            assistant.news = original
    assert "Scheduled events" in out
    assert "meteor shower" in out or "solstice" in out or "equinox" in out


# ------------------------------------------------------------------ teach-me

def test_lessons_have_real_steps():
    assert len(k.LESSONS) >= 8
    for key, lesson in k.LESSONS.items():
        assert lesson["title"] and lesson["intro"]
        assert len(lesson["steps"]) >= 5, key
        assert all(isinstance(s, str) and len(s) > 20 for s in lesson["steps"]), key


def test_language_lessons_exist():
    for topic in ("spanish", "french", "japanese"):
        out = k.teach(topic, 0)
        assert "Step 1 of" in out


def test_teach_flow():
    first = k.teach("spanish_basics", 0)
    assert "Step 1 of" in first and "hola" in first
    second = k.teach("spanish_basics", 2)
    assert "step 2 of" in second
    total = len(k.LESSONS["spanish_basics"]["steps"])
    last = k.teach("spanish_basics", total)
    assert "lesson complete" in last.lower()
    beyond = k.teach("spanish_basics", total + 5)
    assert "whole lesson" in beyond
    unknown = k.teach("klingon_basics", 0)
    assert "don't have a lesson" in unknown


def test_game_design_ideas():
    for game in ("armyverse", "puffle_rush", "candy_rush", "super_bear_rush", "spritehollow"):
        out = k.game_design_ideas(game)
        assert "Original ideas for" in out
    assert "idea lists for" in k.game_design_ideas("unknown_game_xyz")


# ------------------------------------------------------------------ game guides

def test_guides_cover_named_games_and_genres():
    for name in ("fortnite", "fall_guys", "lego", "injustice_2",
                 "shooter", "racing", "fighting", "puzzle", "platformer"):
        _key, guide = k._find_guide(name)
        assert guide is not None, name


def test_guide_data_integrity():
    for key, guide in k.GUIDES.items():
        assert guide["title"] and guide["goal"], key
        assert guide["mode"] in ("single_player", "online", "both", "varies"), key
        assert len(guide["steps"]) >= 3, key
        assert all(len(s) > 20 for s in guide["steps"]), key
        assert guide["controls"]["phone"] and guide["controls"]["pc"], key
        assert guide["tips"], key


def test_how_to_play_flow():
    start = k.how_to_play("fortnite", 0)
    assert "Goal:" in start and "Step 1 of" in start
    mid = k.how_to_play("lego", 2, "pc")
    assert "step 2 of" in mid
    assert "don't have a guide" in k.how_to_play("some_unknown_game", 0)


# ------------------------------------------------------------------ play for you

def test_autoplay_refuses_online_games():
    for game in ("fortnite", "fall_guys"):
        out = k.play_game_for_me(game)
        assert "single-player only" in out
        plan = k.autoplay_plan(game)
        assert "single-player only" in plan


def test_autoplay_needs_permission():
    old = k.confirm_callback
    try:
        k.confirm_callback = None
        out = k.play_game_for_me("puffle_rush", 30)
        assert "have not started anything" in out
        k.confirm_callback = lambda q: False
        out = k.play_game_for_me("puffle_rush", 30)
        assert "have not started anything" in out
    finally:
        k.confirm_callback = old


def test_autoplay_permission_given_gives_start_steps():
    old = k.confirm_callback
    try:
        asked = []
        k.confirm_callback = lambda q: asked.append(q) or True
        out = k.play_game_for_me("puffle_rush", 45)
        assert "Permission given" in out
        assert "STOP" in out
        assert "45 minutes" in out
        assert asked and "Single-player only" in asked[0]
    finally:
        k.confirm_callback = old


def test_autoplay_minutes_clamped_to_service_limits():
    assert "120 minutes" in k.autoplay_plan("candy_rush", 500)
    assert "1 minutes" in k.autoplay_plan("candy_rush", 0)
    assert "30 minutes" in k.autoplay_plan("candy_rush", 30)


def test_autoplay_plan_lists_safety_rules():
    plan = k.autoplay_plan("super_bear_rush", 20)
    assert "never tap buy, pay" in plan
    assert "STOP" in plan


def test_injustice_autoplay_is_single_player_parts_only():
    plan = k.autoplay_plan("injustice_2", 15)
    assert "single-player parts" in plan


def test_play_on_pc_refuses_online():
    out = k.play_on_pc("fortnite")
    assert "single-player rule" in out


# ------------------------------------------------------------------ registry

def test_every_knowledge_tool_has_a_docstring():
    # The startup crash lesson: tool_help() reads the first docstring line of
    # every registered tool. A docstring-less tool must never ship again.
    for name, fn in k.TOOLS.items():
        doc = (fn.__doc__ or "").strip()
        assert doc, f"{name} has no docstring"
        assert doc.splitlines()[0].strip(), f"{name} has an empty first docstring line"


def test_knowledge_tools_register_in_tools_registry():
    # tools.py builds its registry from the real assistant/brain modules, so
    # all three fakes test_second_brain parks have to be swapped out together.
    with _real_modules("assistant", "brain", "tools") as mods:
        tools = mods["tools"]
        for name in k.TOOLS:
            assert name in tools.TOOLS
        help_text = tools.tool_help()
        for name in k.TOOLS:
            assert name in help_text
