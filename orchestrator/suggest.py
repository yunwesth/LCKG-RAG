"""Nearby items to offer when Resolve asks instead of picking. Pure functions, no model: the reply skips Verify,
so every graph string is reduced to plain text before it is shown."""
from __future__ import annotations

import re
from collections import Counter

from kg_tools.tools import NodeSummary
from orchestrator import topic_match
from orchestrator.display import node_title

MAX_SUGGESTIONS = 5
MAX_STATE_SUGGESTIONS = 3  # the stated state's own standards come first, but lessons still get room
_SAFE_CODE = re.compile(r"[A-Za-z0-9.\-]{1,30}")
_NOT_PLAIN = re.compile(r"[^A-Za-z0-9 .,;:'\"()/+=%—…-]")  # drops [ ] * _ ` # < > | ! ~ and non-ASCII letters; the dashes and ellipsis the titles use are kept
_SAFE_ID = re.compile(r"[A-Za-z0-9:._\-]{1,80}")  # ids go into the audit text
_LINK = re.compile(r"https?|www\.|://|\b[\w-]+\.(?:com|org|net|io|edu|gov|us|info)\b", re.IGNORECASE)


def grade_band(words: frozenset[str], dropped: list[NodeSummary]) -> frozenset[str]:
    """Grades where the topic is taught: those named by at least half of the other states' matching items, so one
    odd item (an Oklahoma Precalculus spanning grades 7-12) does not pull grade 7-8 lessons in."""
    matching = [n for n in dropped if topic_match.shares_word(words, n)]
    counts = Counter(g for n in matching for g in set(n.grade_level or []))
    return frozenset(g for g, c in counts.items() if c * 2 >= len(matching))


def pick(kept: list[NodeSummary], words: frozenset[str], band: frozenset[str],
         limit: int = MAX_SUGGESTIONS) -> list[NodeSummary]:
    """Kept hits that share a word with the topic or sit in its grade band. Best first, search order breaks ties."""
    scored = []
    for order, n in enumerate(kept):
        word = topic_match.shares_word(words, n)
        grade = bool(band & set(n.grade_level or []))
        if word or grade:
            scored.append((not word, not grade, not n.code, order, n))
    out, seen = [], set()
    for *_, n in sorted(scored, key=lambda t: t[:4]):
        key = (n.code, n.name)  # the graph holds the same lesson more than once
        if key not in seen:
            seen.add(key)
            out.append(n)
    return out[:limit]


def plain_line(n: NodeSummary) -> str | None:
    """One line of plain text for a node, or None when it carries a link or nothing readable."""
    safe = n if n.code and _SAFE_CODE.fullmatch(n.code) else n.model_copy(update={"code": None})
    text = " ".join(_NOT_PLAIN.sub(" ", node_title(safe)).split())
    return None if not text or _LINK.search(text) else text


def build(kept: list[NodeSummary], words: frozenset[str], band: frozenset[str]) -> list[tuple[NodeSummary, str]]:
    """Ranked suggestions as (node, plain line). Unreadable lines are dropped and duplicates of the final text
    removed BEFORE the cap, so a rejected node does not leave the list short."""
    out, seen = [], set()
    for n in pick(kept, words, band, limit=len(kept)):
        line = plain_line(n)
        if line and line not in seen and _SAFE_ID.fullmatch(n.id):
            seen.add(line)
            out.append((n, line))
    return out[:MAX_SUGGESTIONS]


def build_with_state(state: list[NodeSummary], kept: list[NodeSummary], words: frozenset[str],
                     band: frozenset[str]) -> list[tuple[NodeSummary, str]]:
    """The stated state's own standards first (up to 3), then what `build` gives for the kept hits.
    A state hit needs no word or grade match to be listed: the search already matched it by meaning inside the
    state, and for a topic the state lacks (NJ Pre Calc) no title contains the word. The words and grades only
    order them. With no state hits this is exactly `build`."""
    ranked = sorted(enumerate(state), key=lambda t: (
        not topic_match.shares_word(words, t[1]), not (band & set(t[1].grade_level or [])), not t[1].code, t[0]))
    out, seen = [], set()
    for _, n in ranked:
        line = plain_line(n)
        if line and line not in seen and _SAFE_ID.fullmatch(n.id) and len(out) < MAX_STATE_SUGGESTIONS:
            seen.add(line)
            out.append((n, line))
    for n, line in build(kept, words, band):
        if line not in seen and len(out) < MAX_SUGGESTIONS:
            seen.add(line)
            out.append((n, line))
    return out
