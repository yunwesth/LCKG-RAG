"""How one stored answer is read (POC A6, demo-synthetic-database DATA_SHAPE.md)."""
from __future__ import annotations

from typing import Literal

AnswerKind = Literal["full", "partial", "no_credit", "no_response", "wrong"]


def answer_kind(value: str | None, key: str) -> AnswerKind:
    """The key letter (or 'Full credit' on a point-scored question) is full; '(partial credit)' and '(no credit)'
    suffixes are partial and no credit; a missing or 'No response' answer is no response; anything else is wrong."""
    if value is None or not value.strip() or value == "No response":
        return "no_response"
    if value.endswith(" (partial credit)"):
        return "partial"
    if value.endswith(" (no credit)"):
        return "no_credit"
    if value == key:
        return "full"
    return "wrong"
