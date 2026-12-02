"""Cheap word matching between a teacher's topic and a node's title. No model: it only decides whether
Resolve may trust the survivors of the jurisdiction filter."""
from __future__ import annotations

import re
from itertools import pairwise

from kg_tools.tools import NodeSummary

MIN_TOKEN_LEN = 4     # shorter words ("pi", "of") are too common to prove a match
MAX_ELSEWHERE = 4     # how many other jurisdictions the reply names
DESCRIPTION_CHARS = 300  # standards often have only a long description; the start says what it is about

_SPLIT = re.compile(r"[^a-z0-9]+")
# function words plus words that appear in almost every title and prove nothing about the topic
STOPWORDS = frozenset([
    "about", "after", "also", "and", "are", "before", "class", "course", "does", "each", "for", "from", "grade",
    "grades", "have", "into", "know", "learn", "learning", "lesson", "lessons", "math", "mathematics", "should",
    "skill", "skills", "standard", "standards", "student", "students", "that", "the", "their", "them", "then",
    "this", "those", "topic", "understand", "unit", "units", "using", "what", "when", "which", "with", "within",
    "would", "your",
    # words that fill almost every title in a math graph and prove nothing about a topic
    "apply", "basic", "concept", "concepts", "find", "model", "number", "numbers", "operation", "operations",
    "problem", "problems", "real", "represent", "solve", "solving", "world", "write",
])
# short forms teachers type; any other prefix must be 6+ letters ("line" is not "linear", "ratio" is not "rational")
ABBREVIATIONS = frozenset({"calc", "trig", "geom", "stat", "stats"})


def _stem(word: str) -> str:
    """Drops a plural s ("fractions" -> "fraction") but not the s of "calculus", "class" or "analysis"."""
    if len(word) > MIN_TOKEN_LEN and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def _tokens(text: str) -> frozenset[str]:
    words = [w for w in _SPLIT.split(text.casefold()) if w]
    found = {_stem(w) for w in words if len(w) >= MIN_TOKEN_LEN and w not in STOPWORDS}
    # "pre calc" and "pre-calculus" are one word in other titles ("precalculus"): join neighbours, short words included
    for a, b in pairwise(words):
        if a not in STOPWORDS and b not in STOPWORDS and len(a + b) >= MIN_TOKEN_LEN:
            found.add(_stem(a + b))
    return frozenset(found)


def concept_tokens(text: str | None) -> frozenset[str]:
    return _tokens(text) if text else frozenset()


def node_tokens(node: NodeSummary) -> frozenset[str]:
    return _tokens(f"{node.name or ''} {(node.description or '')[:DESCRIPTION_CHARS]}")


def _same_word(a: str, b: str) -> bool:
    """Equal, or one is the start of the other: a known abbreviation ("calc" / "calculus") or a prefix of 6+ letters.
    Shorter prefixes over-match ("line" / "linear", "mean" / "meaning", "ratio" / "rational")."""
    short, long_ = sorted((a, b), key=len)
    if short == long_:
        return True
    return long_.startswith(short) and (len(short) >= MIN_TOKEN_LEN + 2 or short in ABBREVIATIONS)


def shares_word(concept: frozenset[str], node: NodeSummary) -> bool:
    tokens = node_tokens(node)
    return any(_same_word(c, t) for c in concept for t in tokens)


def elsewhere(concept: frozenset[str], dropped: list[NodeSummary]) -> list[str]:
    """Jurisdictions of the dropped hits that do match the topic: where the teacher could look instead."""
    names = {n.jurisdiction for n in dropped if n.jurisdiction and shares_word(concept, n)}
    return sorted(names)[:MAX_ELSEWHERE]
