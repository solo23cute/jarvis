"""Quick games you can play with Jarvis in one breath.

Other open-source Jarvis assistants usually include a few tiny games; Jarvis
could build whole games but had nothing to *play* instantly. These two are
original, offline and keep their scores in memory for the session only —
restart Jarvis and the scoreboard starts fresh. Say or type:
"play rock paper scissors: rock" and "start a guessing game", then
"guess 42".
"""
import random


# ------------------------------------------------------------------ rock paper scissors

_BEATS = {"rock": "scissors", "paper": "rock", "scissors": "paper"}
_NAMES = {"rock": "Rock", "paper": "Paper", "scissors": "Scissors"}
_RPS_SCORE = {"you": 0, "jarvis": 0, "ties": 0}


def _rps_score_text():
    return "Score so far: you %d, Jarvis %d, ties %d." % (
        _RPS_SCORE["you"], _RPS_SCORE["jarvis"], _RPS_SCORE["ties"])


def play_rock_paper_scissors(choice=""):
    """Play one round of rock paper scissors: play_rock_paper_scissors('rock'). Keeps score for the session."""
    pick = str(choice or "").strip().lower()
    if pick == "stone":
        pick = "rock"
    if pick not in _BEATS:
        return "Pick one: rock, paper or scissors. Say 'play rock paper scissors: rock'."
    mine = random.choice(tuple(_BEATS))
    if mine == pick:
        _RPS_SCORE["ties"] += 1
        outcome = "We both picked %s — a tie." % _NAMES[pick]
    elif _BEATS[pick] == mine:
        _RPS_SCORE["you"] += 1
        outcome = "You picked %s, I picked %s — you win this round." % (_NAMES[pick], _NAMES[mine])
    else:
        _RPS_SCORE["jarvis"] += 1
        outcome = "You picked %s, I picked %s — I win this round." % (_NAMES[pick], _NAMES[mine])
    return outcome + " " + _rps_score_text()


# ------------------------------------------------------------------ guess the number

_GUESS = {"target": None, "tries": 0, "low": 1, "high": 100}


def _guess_start():
    _GUESS["target"] = random.randint(_GUESS["low"], _GUESS["high"])
    _GUESS["tries"] = 0
    return ("I am thinking of a whole number between %d and %d. "
            "Say 'guess 42' to have a go." % (_GUESS["low"], _GUESS["high"]))


def _guess_try(value):
    if _GUESS["target"] is None:
        return "No guessing game is running. Say 'start a guessing game' first."
    try:
        guess = int(value)
    except (TypeError, ValueError):
        return "Guesses are whole numbers, like 'guess 42'."
    _GUESS["tries"] += 1
    target = _GUESS["target"]
    if guess == target:
        tries = _GUESS["tries"]
        _GUESS["target"] = None
        return "Got it! The number was %d. You found it in %d %s. " \
               "Say 'start a guessing game' to play again." % (
                   target, tries, "try" if tries == 1 else "tries")
    if guess < target:
        return "Too low — try a bigger number. (Guess %d so far.)" % _GUESS["tries"]
    return "Too high — try a smaller number. (Guess %d so far.)" % _GUESS["tries"]


def guess_number(action="start", guess=0):
    """Play guess-the-number: guess_number('start'), then guess_number('guess', 42). Actions: start, guess, status, quit."""
    act = str(action or "start").strip().lower()
    if act in ("start", "new", "play"):
        return _guess_start()
    if act in ("guess", "try"):
        return _guess_try(guess)
    if act in ("status", "state"):
        if _GUESS["target"] is None:
            return "No guessing game is running. Say 'start a guessing game' to begin."
        return "A game is running: number between %d and %d, %d guesses so far." % (
            _GUESS["low"], _GUESS["high"], _GUESS["tries"])
    if act in ("quit", "stop", "give up", "giveup"):
        if _GUESS["target"] is None:
            return "No guessing game is running."
        target = _GUESS["target"]
        _GUESS["target"] = None
        return "Game over — the number was %d." % target
    return "Use start, guess, status or quit for the guessing game."


TOOLS = {
    "play_rock_paper_scissors": play_rock_paper_scissors,
    "guess_number": guess_number,
}
