"""Tests for the gap-fill extras: handy_tools.py and quick_games.py.

Written but NOT yet executed — this repo has no test CI, and the modules were
added through the GitHub connector without running Jarvis locally.
Run them with:  python -m pytest tests/test_gap_fill.py
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import handy_tools as h
import quick_games as g


# ------------------------------------------------------------------ calculator

def test_calculate_basic():
    assert h.calculate("2 + 2").endswith("= 4")
    assert h.calculate("23 * 4 + 5").endswith("= 97")
    assert h.calculate("10 / 4").endswith("= 2.5")


def test_calculate_words_and_functions():
    assert h.calculate("23 times 4").endswith("= 92")
    assert h.calculate("100 divided by 8").endswith("= 12.5")
    assert h.calculate("sqrt(144)").endswith("= 12")
    assert h.calculate("15% of 240").endswith("= 36")
    assert h.calculate("2 ** 10").endswith("= 1024")


def test_calculate_stays_safe():
    # Code is never run: names, calls and attributes outside the whitelist fail politely.
    assert "could not" in h.calculate("__import__('os')").lower()
    assert "could not" in h.calculate("open('secret.txt')").lower()
    assert "divides by zero" in h.calculate("1 / 0")
    assert "could not" in h.calculate("9 ** 9 ** 9").lower()


# ------------------------------------------------------------------ conversions

def test_convert_units_linear():
    assert "8.04672" in h.convert_units(5, "miles", "km")
    assert "2.20462" in h.convert_units(1, "kg", "pounds")
    assert h.convert_units(60, "minutes", "hours").endswith("1 hours.")


def test_convert_units_temperature():
    assert h.convert_units(100, "celsius", "fahrenheit").endswith("212 degrees fahrenheit.")
    assert h.convert_units(32, "fahrenheit", "celsius").endswith("0 degrees celsius.")
    assert h.convert_units(0, "celsius", "kelvin").endswith("273.15 degrees kelvin.")


def test_convert_units_rejects_mismatches():
    assert "different things" in h.convert_units(3, "miles", "grams")
    assert "do not know the unit" in h.convert_units(3, "miles", "smidges")


def test_convert_units_from_one_string():
    assert "8.04672" in h.convert_units("5 miles to km")


# ------------------------------------------------------------------ chance tools

def test_roll_dice():
    random.seed(7)
    out = h.roll_dice("2d6")
    assert out.startswith("Rolled") and " = " in out
    total = int(out.rsplit(" = ", 1)[1].rstrip("."))
    assert 2 <= total <= 12
    assert "shorthand" in h.roll_dice("banana")
    assert "between 1 and 100 dice" in h.roll_dice("0d6")


def test_flip_coin_and_random_number():
    random.seed(3)
    assert h.flip_coin(1) in ("It's Heads.", "It's Tails.")
    out = h.flip_coin(10)
    assert "heads" in out and "tails" in out
    random.seed(11)
    picked = h.random_number(1, 6)
    value = int(picked.split("picked ", 1)[1].split(" ", 1)[0])
    assert 1 <= value <= 6


def test_pick_one():
    random.seed(5)
    out = h.pick_one("pizza, tacos, salad")
    assert out.startswith("I pick: ")
    assert out.rstrip(".").endswith(("pizza", "tacos", "salad"))
    assert "at least two" in h.pick_one("pizza")


def test_joke_and_fact():
    assert len(h.tell_joke()) > 10
    assert len(h.fun_fact()) > 10
    assert h.tell_joke() in h._JOKES
    assert h.fun_fact() in h._FACTS


# ------------------------------------------------------------------ quick games

def test_rock_paper_scissors():
    random.seed(1)
    g._RPS_SCORE.update({"you": 0, "jarvis": 0, "ties": 0})
    out = g.play_rock_paper_scissors("rock")
    assert "Score so far" in out
    assert "Pick one" in g.play_rock_paper_scissors("banana")


def test_guess_number_game():
    random.seed(42)
    start = g.guess_number("start")
    assert "thinking of a whole number" in start
    target = g._GUESS["target"]
    wrong = target - 1 if target > 1 else target + 1
    hint = g.guess_number("guess", wrong)
    assert ("Too low" in hint) or ("Too high" in hint)
    won = g.guess_number("guess", target)
    assert "Got it" in won and str(target) in won
    assert "No guessing game" in g.guess_number("status")
