import re


CRISIS_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\bsuicide\b", re.I),
    re.compile(r"kill myself", re.I),
    re.compile(r"\bself[- ]harm\b", re.I),
    re.compile(r"hurt myself", re.I),
    re.compile(r"end it", re.I),
    re.compile(r"overdose", re.I),
]


def contains_crisis(text: str) -> bool:
    """Simple keyword-based safety trigger (not a clinical assessment)."""
    if not text:
        return False
    return any(p.search(text) for p in CRISIS_PATTERNS)


def crisis_assistant_message() -> str:
    return (
        "I'm really sorry you're going through this. If you're in immediate danger or might act on these thoughts, "
        "please contact your local emergency number right now.\n\n"
        "If you can, reach out to a crisis helpline:\n"
        "- US/Canada: Call or text `988`\n"
        "- UK & ROI: Samaritans `116 123`\n"
        "- Australia: Lifeline `13 11 14`\n\n"
        "If you're not in one of these locations, you can search for your country's hotline.\n\n"
        "If you want, tell me what's been happening today, and whether you're safe right now. "
        "I'll stay with you and help you think through a next step that keeps you safer."
    )

