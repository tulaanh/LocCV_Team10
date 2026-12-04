"""Skill spelling and mentions used when drafting job descriptions."""
import re
from unicodedata import normalize


SPELLINGS = (
    ("React", "ReactJS", "React.js"),
    ("TypeScript", "TS"),
    ("JavaScript", "JS"),
    ("Git",),
    ("Figma",),
    ("REST API", "REST APIs", "RESTful API", "RESTful APIs"),
)


def skill_key(value: str) -> str:
    return normalize("NFC", " ".join(value.split())).casefold()


def spellings(name: str) -> tuple[str, ...]:
    key = skill_key(name)
    return next((group for group in SPELLINGS if any(skill_key(term) == key for term in group)), (name,))


def skill_pattern(name: str, aliases: tuple[str, ...] | list[str] = ()) -> re.Pattern:
    names = {skill_key(term) for term in (*spellings(name), *aliases) if term.strip()}
    terms = "|".join(map(re.escape, sorted(names, key=lambda term: (-len(term), term))))
    return re.compile(rf"(?<![\w.+#])(?:{terms})(?![\w+#]|\.\w)", re.IGNORECASE)
