"""Claim check: a number copied from the evidence must also keep its meaning (claim-wording-plan.md step 2).

Code only, no model. Runs per sentence after verify_student's number checks, using the roles, bands and change that
evidence.py records next to each fact. Five misreadings: a score read as a share of students, a band word next to a
score that is not its band, a band count that is not that band's count, a comparative in front of a copied percent,
and a trend direction claim that contradicts the row.

Limits (kept narrow on purpose, so true sentences keep the model text): only fixed phrasings are recognised;
interpretation sentences ("the class struggles most") are not checked; a direction claim is compared with the
change from the first to the latest snapshot, not with one step ("dropped at MP2, then rose").
"""
from __future__ import annotations

import re
from collections.abc import Sequence

from orchestrator.student.models import StudentRow

# a code or code-like token (A.REI.B.3, HS-ETS1-2, 5.NF.B.5, 6.1.12.GEOGI.12.A); verify.py uses the same pattern
CODE = re.compile(r"(?<![\w.\-])(?=[\w.\-]*[A-Za-z])(?=[\w.\-]*\d)[A-Za-z0-9]+(?:[.\-][A-Za-z0-9]+)+(?![\w\-]|\.\w)")
_I = re.IGNORECASE
_PCT = r"(\d+(?:\.\d+)?%)"
_WHO = r"(?:students|class|learners|pupils|them|group|section)\b"
_OF_WHO = r"of\s+(?:the\s+|all\s+(?:the\s+)?|her\s+|his\s+|their\s+|its\s+)?(?:\d+\s+)?" + _WHO
_NOT_A_SHARE = r"(?!\s*(?:cut-?off|line|threshold|band|level|mark)\b)"   # "80.0% mastered cut-off" is the band rule
# "the share of students who mastered": allowed only for the number the row gives that role ("78.3% of students
# mastered (18 of 23)"); the class average is not that share
_MASTERED_SHARE = [re.compile(p, _I) for p in (
    _PCT + r"\s+(?:" + _OF_WHO + r"\s+)?(?:students?\s+)?(?:have\s+|has\s+|had\s+)?(?:mastered|reached\s+mastery)\b"
    + _NOT_A_SHARE,
    r"\bmastery\s+(?:rate|level)s?\s+(?:of\s+|at\s+|is\s+|was\s+)?" + _PCT,
    r"\bmastered\s+by\s+(?:only\s+|just\s+)?" + _PCT,
)]
# a share of students is allowed only where the row says so (questions: "66.7% of students fully right")
_SHARE = [re.compile(p, _I) for p in (
    _PCT + r"\s+" + _OF_WHO,
    _PCT + r"\s+(?:got|answered|were)\s+(?:it\s+)?(?:fully\s+)?(?:right|correct)",
)]
_BAND_AFTER = re.compile(_PCT + r"\s*(?:\(\s*[\"“']?|,?\s+(?:which\s+is|and\s+is\s+marked\s+as|is\s+marked\s+as|"
                         r"marked\s+as|in\s+the)\s+[\"“']?|\s+[—–-]\s+)(mastered|near|not yet)\b", _I)
_BAND_COUNT = re.compile(r"(?<![\d.%])(?<!of\s)\b(\d+)\s+(?:students?\s+)?(?:are\s+|were\s+|is\s+|have\s+|has\s+)?"
                         r"(?:still\s+)?(?:in\s+the\s+)?(mastered|near|not yet)\b", _I)
_COMPARATIVE = re.compile(r"\b(above|below|over|under|more than|less than|higher than|lower than|at least|at most|"
                          r"close to|about|nearly|almost|around|roughly|approximately)\s+" + _PCT, _I)
# direction CLAIMS only: past or perfect verbs, "up/down N points", "a drop"; not advice ("needs to improve") or
# bare nouns ("need improvement"), which say nothing about the trend
_UP = (r"improved|increased|rose|risen|grew|grown|climbed|jumped|gained|went\s+up|up\s+\d+(?:\.\d+)?\s+points|"
       r"an?\s+(?:\w+\s+)?(?:increase|improvement|gain|rise)(?!\s+than)|(?:shown|showed|made)\s+(?:recent\s+|some\s+|strong\s+)?"
       r"(?:gains|improvement)")
_DOWN = (r"dropped|declined|decreased|fell|fallen|slipped|dipped|went\s+down|down\s+\d+(?:\.\d+)?\s+points|"
         r"an?\s+(?:\w+\s+)?(?:drop|decline|decrease|dip|fall)(?!\s+than)")
_DIRECTION = re.compile(rf"\b(?:(?P<up>{_UP})|(?P<down>{_DOWN}))\b", _I)
_CLAUSE = re.compile(r"\s+(?:but|while|whereas)\s+|,\s+and\s+|;", _I)   # "A [3] and B [7] rose" stays one clause
_UNLIKE = re.compile(r"\bunlike\s+" + CODE.pattern, _I)    # "Unlike F.BF.B.3, A.REI.A.2 improved": not about F.BF.B.3
_THRESHOLD = re.compile(r"\d+(?:\.\d+)?%")


def _code_of(row: StudentRow) -> set[str]:
    return set(CODE.findall(row.title.split(" — ")[0]))


def _roles(rows: Sequence[StudentRow], number: str) -> set[str]:
    return {role for r in rows for role in r.roles.get(number, [])}


def _named_scope(sentence: str, rows: Sequence[StudentRow], all_rows: Sequence[StudentRow]) -> list[StudentRow]:
    """The rows of the standards the sentence names; without a named code, the rows it may use (cited + subject)."""
    named = set(CODE.findall(sentence))
    return [r for r in all_rows if named & _code_of(r)] if named else list(rows)


def _share(sentence: str, rows: Sequence[StudentRow], all_rows: Sequence[StudentRow],
           thresholds: set[str]) -> str | None:
    mastered_scope = _named_scope(sentence, rows, all_rows)     # the share belongs to the standard that is named
    for pattern in _MASTERED_SHARE:
        for m in pattern.finditer(sentence):
            if m.group(1) not in thresholds and "share_mastered" not in _roles(mastered_scope, m.group(1)):
                return f"score read as a share of students who mastered: {m.group(0).strip()}"
    for pattern in _SHARE:
        for m in pattern.finditer(sentence):
            allowed = {"share_of_students", "share_mastered"}
            if m.group(1) not in thresholds and not allowed & _roles(rows, m.group(1)):
                return f"score read as a share of students: {m.group(0).strip()}"
    return None


def _band_word(sentence: str, all_rows: Sequence[StudentRow]) -> str | None:
    for m in _BAND_AFTER.finditer(sentence):
        bands = {r.bands[m.group(1)] for r in all_rows if m.group(1) in r.bands}   # a band depends on the number only
        if bands and m.group(2).lower() not in bands:
            return f"band word does not match the score: {m.group(1)} {m.group(2)} (band {', '.join(sorted(bands))})"
    return None


def _band_count(sentence: str, rows: Sequence[StudentRow], all_rows: Sequence[StudentRow]) -> str | None:
    # the count belongs to the standard the sentence names, not to any row it happens to cite
    scope = _named_scope(sentence, rows, all_rows)
    counted = [r for r in scope if any(role.startswith("band_count:") for roles in r.roles.values() for role in roles)]
    if not counted:
        return None
    for m in _BAND_COUNT.finditer(sentence):
        if f"band_count:{m.group(2).lower()}" not in _roles(counted, m.group(1)):
            return f"band count does not match: {m.group(1)} {m.group(2)}"
    return None


def _comparative(sentence: str, thresholds: set[str]) -> str | None:
    for m in _COMPARATIVE.finditer(sentence):
        if m.group(2) not in thresholds:    # "below the 80.0% line" restates the band rule
            return f"comparative before a copied number: {m.group(1)} {m.group(2)}"
    return None


def _mismatch(code: str, kind: str, text: str, trends: dict[str, list[StudentRow]]) -> str | None:
    changes = {r.change for r in trends.get(code, [])}
    if changes and kind not in changes:
        return f"direction does not match the trend: {code} {text} (recorded {', '.join(sorted(changes))})"
    return None


def _direction(sentence: str, trends: dict[str, list[StudentRow]], titles: Sequence[str]) -> str | None:
    """Per clause: a direction claim must match every code named since the previous claim ("F.BF.B.3 has dropped");
    a claim with no code before it applies to the next code ("improved on 6.1.12.GEOGI.12.A")."""
    for title in titles:       # a copied description ("...increasing or decreasing") is not a claim
        sentence = sentence.replace(title, " ")
    sentence = _UNLIKE.sub(" ", sentence)
    for clause in _CLAUSE.split(sentence):
        events = sorted([(m.start(), "code", m.group(0)) for m in CODE.finditer(clause)]
                        + [(m.start(), "up" if m.group("up") else "down", m.group(0))
                           for m in _DIRECTION.finditer(clause)])
        pending: list[str] = []
        waiting: tuple[str, str] | None = None
        for _, kind, text in events:
            if kind == "code":
                if waiting:
                    if problem := _mismatch(text, *waiting, trends):
                        return problem
                    waiting = None
                else:
                    pending.append(text)
                continue
            for code in pending:
                if problem := _mismatch(code, kind, text, trends):
                    return problem
            waiting = None if pending else (kind, text)
            pending = []
    return None


def check(all_rows: Sequence[StudentRow], sentences: Sequence[tuple[str, Sequence[StudentRow]]],
          notes: Sequence[str] = ()) -> str | None:
    """The first misreading found, or None. `sentences` pairs each (NFKC-normalised) sentence with the rows it may
    use; `notes` are the global notes, whose band thresholds may be restated freely."""
    thresholds = {n for note in notes if note.startswith("Bands:") for n in _THRESHOLD.findall(note)}
    trends: dict[str, list[StudentRow]] = {}
    for r in all_rows:
        if r.change is not None:
            for code in _code_of(r):
                trends.setdefault(code, []).append(r)
    titles = sorted({r.title.split(" — ", 1)[1] for r in all_rows if " — " in r.title}, key=len, reverse=True)
    for sentence, rows in sentences:
        problem = (_share(sentence, rows, all_rows, thresholds) or _band_word(sentence, all_rows)
                   or _band_count(sentence, rows, all_rows) or _comparative(sentence, thresholds)
                   or _direction(sentence, trends, titles))
        if problem:
            return problem
    return None
