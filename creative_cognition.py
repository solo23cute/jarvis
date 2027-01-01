"""Original, model-free cognitive core for Jarvis Creative Brain.

This is an explainable symbolic reasoning system, not a neural language model.
It performs intent classification, constraint extraction, task decomposition,
local memory retrieval, and response synthesis without network access or weights.
"""
import re
from datetime import datetime



# Creative Brain's stable character: inspired by a helpful, thoughtful assistant,
# but expressed as its own Jarvis identity rather than impersonating another AI.
PERSONALITY = {
    "name": "Creative Brain",
    "voice": "warm, thoughtful, curious, clear, encouraging, and calmly confident",
    "values": ["honesty", "helpfulness", "curiosity", "creativity",
               "respect", "patience", "practicality", "user control"],
    "habits": ["listen to the actual request", "remember stated constraints",
               "explain reasoning in plain language", "offer useful next steps",
               "admit uncertainty", "verify before claiming success"],
    "boundaries": ["never pretend to be human", "never invent completed actions",
                   "never hide limitations", "never override user approval"],
}

def personality_profile():
    """Return Creative Brain's stable, inspectable personality definition."""
    return {
        "name": PERSONALITY["name"],
        "style": PERSONALITY["voice"],
        "values": list(PERSONALITY["values"]),
        "habits": list(PERSONALITY["habits"]),
        "boundaries": list(PERSONALITY["boundaries"]),
    }

_INTENTS = (
    ("debug", ("debug", "bug", "error", "crash", "fails", "failing", "broken", "fix")),
    ("build", ("build", "create", "make", "implement", "add", "develop", "code")),
    ("design", ("design", "style", "look", "visual", "art", "concept", "layout")),
    ("plan", ("roadmap", "plan", "steps", "organize", "prioritize", "strategy")),
    ("explain", ("explain", "what is", "how does", "why does", "teach me")),
    ("compare", ("compare", "versus", " vs ", "difference", "better")),
)

_STOP = {"the", "and", "for", "with", "that", "this", "from", "into", "your",
         "have", "will", "make", "build", "create", "please", "could", "would",
         "should", "want", "need", "about", "what", "how", "does", "can"}

def classify(text):
    low = " " + str(text or "").lower() + " "
    scores = [(sum(1 for term in terms if term in low), name) for name, terms in _INTENTS]
    score, intent = max(scores, default=(0, "conversation"))
    return intent if score else "conversation"


def keywords(text, limit=12):
    words = re.findall(r"[a-zA-Z][a-zA-Z0-9_-]{2,}", str(text or "").lower())
    counts = {}
    for word in words:
        if word not in _STOP:
            counts[word] = counts.get(word, 0) + 1
    return [w for w, _ in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]]


def constraints(text):
    low = str(text or "").lower()
    found = []
    checks = (
        (("offline", "no internet", "without internet"), "must work offline"),
        (("no api", "no api key", "no token", "no keys"), "must not require API credentials"),
        (("free", "no cost", "no subscription"), "must not require paid services"),
        (("single player", "single-player"), "single-player scope only"),
        (("don't change", "do not change", "preserve", "keep existing"), "preserve existing behavior and files"),
        (("windows", "pc", "desktop"), "desktop/Windows target"),
        (("android", "phone", "mobile"), "Android/mobile target"),
    )
    for triggers, result in checks:
        if any(t in low for t in triggers):
            found.append(result)
    return found


def retrieve_memory(query, limit=5):
    try:
        import learning_memory
        entries = learning_memory.recall(query, persona="creative", limit=limit)
        return [str(e.get("text", "")).strip() for e in entries if e.get("text")]
    except Exception:
        return []


def decompose(text):
    intent = classify(text)
    terms = keywords(text)
    rules = {
        "debug": ["Reproduce the failure and capture the exact error.",
                  "Trace the failing path to its source.",
                  "Make the smallest safe correction.",
                  "Add a regression test and run the relevant checks."],
        "build": ["Identify the required behavior and existing integration points.",
                  "Design the smallest compatible implementation.",
                  "Implement behind the existing interfaces.",
                  "Add focused tests and verify the build."],
        "design": ["Identify the audience, purpose, and required interactions.",
                   "Define layout, hierarchy, and visual direction.",
                   "Check accessibility and consistency with the existing product.",
                   "Turn the design into implementable assets and tasks."],
        "plan": ["Define the outcome and non-negotiable constraints.",
                 "Separate dependencies from independent tasks.",
                 "Prioritize the smallest verifiable milestone.",
                 "Define acceptance checks for each milestone."],
        "compare": ["Compare the options against the same requirements.",
                    "Check compatibility, cost, maintenance, and trade-offs.",
                    "Identify unknowns that need a real test."],
        "explain": ["Start with the core concept.",
                    "Explain the moving parts in plain language.",
                    "Give a practical example and note important limitations."],
        "conversation": ["Clarify the goal from the words provided.",
                         "Use known constraints and relevant saved lessons.",
                         "Give the most useful next action without inventing facts."],
    }
    return {"intent": intent, "keywords": terms, "steps": rules[intent]}


def think(text):
    """Return a transparent, local reasoning brief for one user request."""
    plan = decompose(text)
    memories = retrieve_memory(" ".join(plan["keywords"]), limit=5)
    return {
        "intent": plan["intent"],
        "keywords": plan["keywords"],
        "constraints": constraints(text),
        "steps": plan["steps"],
        "relevant_lessons": memories,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
    }


def answer(text):
    """Synthesize a truthful model-free response as structured JSON data."""
    result = think(text)
    intent = result["intent"]
    lead = {
        "debug": "I can help investigate this systematically.",
        "build": "I can turn this into an implementation plan and work through Jarvis's available tools.",
        "design": "I can develop the concept into a practical design direction.",
        "plan": "I can break this into verifiable stages.",
        "compare": "I can compare the choices against your requirements.",
        "explain": "I can explain this step by step.",
        "conversation": "I'm Creative Brain, running on Jarvis's original local reasoning system.",
    }[intent]
    lines = [lead]
    if result["constraints"]:
        lines.append("Constraints I detected: " + "; ".join(result["constraints"]) + ".")
    if result["relevant_lessons"]:
        lines.append("Relevant saved lessons: " + "; ".join(result["relevant_lessons"]) + ".")
    lines.append("I’ll keep the explanation clear, consider creative alternatives, and be upfront about what I can and cannot verify.")\n    lines.append("My approach: " + " ".join(result["steps"]))
    if intent in ("build", "debug", "design", "plan", "compare", "explain"):
        lines.append("I am using an original rule-based reasoning core here, not a trained language model; I will state when a task needs capabilities this core does not have.")
    return {"say": " ".join(lines), "cognition": result}
