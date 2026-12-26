"""One-shot, explicit voice approvals for Jarvis actions.

Approvals are deliberately narrow: one clear affirmative utterance authorizes only
the currently described action. Silence, ambiguity, and negative language deny.
"""
import re
import unicodedata

_APPROVE = {
    "yes", "yes jarvis", "yes proceed", "yes go ahead", "go ahead",
    "proceed", "approve", "approved", "confirm", "confirmed",
    "do it", "allow once", "okay proceed", "ok proceed", "sure proceed",
}
_DENY = {
    "no", "no jarvis", "no stop", "stop", "cancel", "deny", "denied",
    "do not", "dont", "don't", "not now", "no thanks", "never mind",
}


def normalize_answer(value):
    value = unicodedata.normalize("NFKC", str(value or "")).lower().strip()
    value = re.sub(r"[^a-z0-9' ]+", " ", value)
    return " ".join(value.split())


def is_approval(value):
    """Return True only for an unambiguous affirmative phrase.

    Negation or refusal words always win; substring matches are intentionally
    avoided so phrases such as 'yesterday' or 'I'm not sure' cannot approve.
    """
    answer = normalize_answer(value)
    if not answer:
        return False
    words = set(answer.replace("'", "").split())
    if words.intersection({"no", "not", "dont", "never", "stop", "cancel", "deny", "denied"}):
        return False
    if answer in _APPROVE:
        return True
    # Permit a short wake-name/polite tail, but not arbitrary sentences.
    for phrase in _APPROVE:
        if answer.startswith(phrase + " ") and len(answer.split()) <= len(phrase.split()) + 3:
            return True
    return False


def ask_voice_approval(question, say, hear, timeout=10):
    """Speak a one-action consent prompt and listen once. Fail closed."""
    say(f"{question} Say 'yes, proceed' to approve this action, or 'no' to cancel.")
    try:
        answer = hear(timeout=timeout, phrase_limit=8)
    except TypeError:
        answer = hear()
    except Exception:
        answer = ""
    return is_approval(answer)
