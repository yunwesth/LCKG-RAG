"""Counts of students written as words (claim-check-gaps-plan.md gap 3b): "Seven students mastered" is checked as
"7 students mastered", so the number check and the band-count check see it.

Check-only: only the claim check (band counts) reads this copy, so a converted word can cause a fallback, never a
refusal (python review round 2); the model text shown is not changed. Only zero..ten (and "no" / "none of the")
right before a word for students are turned into digits, and not after a determiner ("these three students"). Counts of standards or questions ("she missed three questions")
are left as words: the model counts its own lists that way, and refusing those true sentences costs more (rag
review 3). eleven and up are refused outright by verify_student.
"""
from __future__ import annotations

import re

_WORDS = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
          "eight": "8", "nine": "9", "ten": "10", "no": "0", "none of the": "0"}
# a number word right before a word for students; "no" only before the plural ("no student data" is not a count)
_COUNT_WORD = re.compile(r"\b(?:(zero|one|two|three|four|five|six|seven|eight|nine|ten)(?=\s+(?:students?|learners?|pupils?)\b)"
                         r"|(no|none\s+of\s+the)(?=\s+(?:students|learners|pupils)\b))\b", re.IGNORECASE)
_DETERMINER = re.compile(r"\b(?:these|those|the|all|both|her|his|their|its|my|our|your)\s+$", re.IGNORECASE)


def as_digits(text: str) -> str:
    """The text with counts of students written as words turned into digits."""
    def digit(m: re.Match[str]) -> str:
        if _DETERMINER.search(text, 0, m.start()):
            return m.group(0)
        return _WORDS[" ".join((m.group(1) or m.group(2)).lower().split())]
    return _COUNT_WORD.sub(digit, text)
