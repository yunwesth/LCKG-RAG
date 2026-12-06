"""Visible table of the rows a student answer cites (owner decision 2026-12-05, branding/answer-fold-plan.md).

Written by code, never by the model. Every cell is copied from the fact strings evidence.py wrote for the row, so the
table cannot contradict the folded data table or the claim check. A missing fact shows "—" rather than a number
computed again. A new row kind adds one builder to _BUILDERS; the others do not change."""
from __future__ import annotations

import re
from collections.abc import Callable

from orchestrator.student.models import Analytics, StudentRow

CAPTION = "Lines cited above (every line is under Details and sources):"
CELL_CHARS = 60
NOTE_CHARS = 110     # the Notes cell may hold two notes; cutting one mid-phrase hides its point
_DASH = "—"
_EARLIER = re.compile(r"^(\S+) is the earlier code of (\S+);")
# database text is shown on screen here, outside Verify: no links, images or emphasis (python review 2026-12-05)
_SCHEME = re.compile(r"\b[A-Za-z][A-Za-z0-9+.-]*:(?://)?\S+")
_MARKUP = re.compile(r"[<>`\[\]!*_#\\~{}]")
_MASTERED = re.compile(r"of students mastered \((\d+ of \d+)\)$")


def _cell(text: str | None, cap: int = CELL_CHARS) -> str:
    """Data text in a markdown cell: one line, no column breaks, no markup."""
    text = " ".join((text or "").split()).replace("|", "/")
    text = " ".join(_MARKUP.sub("", _SCHEME.sub("", text)).split())
    if len(text) > cap:
        text = text[:cap - 1].rstrip() + "…"
    return text or _DASH


def code_of(row: StudentRow) -> str:
    """The standard code as the table shows it; an earlier code reads "A.REI.3 (earlier code)". The pie chart uses it too."""
    return row.title.split(" — ")[0]


_code = code_of


def _after(row: StudentRow, start: str) -> str | None:
    """The rest of the first fact that starts with `start`."""
    return next((f[len(start):] for f in row.facts if f.startswith(start)), None)


def _notes(a: Analytics, row: StudentRow) -> str:
    notes = [n.replace("nothing new assessed on this standard since", "nothing new since") for n in row.notes]
    for g in a.notes:  # "A.REI.3 is the earlier code of A.REI.B.3; ..." belongs to the A.REI.B.3 row
        m = _EARLIER.match(g)
        if m and m.group(2) == _code(row):
            notes.append(f"earlier code {m.group(1)}")
    return "; ".join(notes) or " "


def _md(header: list[str], rows: list[list[str | None]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    caps = [NOTE_CHARS if h == "Notes" else CELL_CHARS for h in header]
    # column 0 is the code-written "[n]"; every other cell is data text and goes through _cell
    lines += ["| " + " | ".join([str(r[0]), *(" " if c == " " else _cell(c, cap)
                                              for c, cap in zip(r[1:], caps[1:], strict=True))]) + " |" for r in rows]
    return "\n".join(lines)


def _standards(a: Analytics, rows: list[StudentRow]) -> str:
    def mastered(r: StudentRow) -> str | None:
        return next((m.group(1) for f in r.facts if (m := _MASTERED.search(f))), None)
    body = [[f"[{r.ref}]", _code(r), _after(r, "class average score "), mastered(r), _notes(a, r)] for r in rows]
    return _md(["[n]", "Standard", "Class avg", "Mastered", "Notes"], body)


def _trends(a: Analytics, rows: list[StudentRow]) -> str:
    # one column per snapshot any cited row has, in date order; a row without that snapshot shows "—"
    snaps: dict[str, str] = {}
    for r in rows:
        for p in r.points:
            snaps.setdefault(p.name, p.date)
    names = sorted(snaps, key=lambda n: snaps[n])
    codes = [_code(r) for r in rows]
    by_class = len(set(codes)) < len(codes)   # one code in two classes: the rows need the class to tell them apart
    body = []
    for r in rows:  # change text copied after "change since <first snapshot>: "
        score = {p.name: p.score for p in r.points}
        change = next((f.split(": ", 1)[1] for f in r.facts if f.startswith("change since ") and ": " in f), None)
        cls = [_class_of(r)] if by_class else []
        body.append([f"[{r.ref}]", _code(r), *cls, *(score.get(n) for n in names), change, _notes(a, r)])
    return _md(["[n]", "Standard", *(["Class"] if by_class else []), *(_cell(n) for n in names), "Change", "Notes"],
               body)


def _class_of(r: StudentRow) -> str | None:
    """'class Algebra 2 (2), teacher Smith0015' -> 'Algebra 2 (2)'."""
    fact = _after(r, "class ")
    return fact.rsplit(", teacher ", 1)[0] if fact else None


def _title(r: StudentRow) -> str:
    """A question title cut in its assessment name, so ', question N' survives and two rows never look alike."""
    name, sep, num = _cell(r.title, 10_000).rpartition(", question ")
    if not sep or len(r.title) <= CELL_CHARS:
        return _cell(r.title)
    keep = CELL_CHARS - len(sep + num) - 1
    return name[:keep].rstrip() + "…" + sep + num


def _questions(a: Analytics, rows: list[StudentRow]) -> str:
    def share(r: StudentRow) -> str | None:
        return next((f.split(" ")[0] for f in r.facts if f.endswith(" of students fully right")), None)
    if any(share(r) for r in rows):   # class questions: the share of students fully right
        # full and partial side by side, never "% right" alone (evidence.question_facts, concern 2.4)
        counts = [next((f for f in r.facts if " full, " in f and " partial, " in f), None) for r in rows]
        body = [[f"[{r.ref}]", _title(r), _after(r, "tagged "), share(r), c] for r, c in zip(rows, counts, strict=True)]
        return _md(["[n]", "Question", "Standard", "Fully right", "Answers"], body)
    # one student's questions: what they answered ("answered D", "partial credit", "no response") and the key
    body = [[f"[{r.ref}]", _title(r), _after(r, "tagged "), _after(r, "answered ") or (r.facts[0] if r.facts else None),
             _after(r, "answer key ") or next((f for f in r.facts if f.startswith("point-scored")), None)]
            for r in rows]
    return _md(["[n]", "Question", "Standard", "Their answer", "Key"], body)


_BUILDERS: dict[str, Callable[[Analytics, list[StudentRow]], str]] = {
    "standard": _standards,
    "trend": _trends,
    "question": _questions,
}


def cited_table(a: Analytics, refs: list[int]) -> str | None:
    """One markdown table per row kind, in the order of `refs` (Verify passes them sorted); None when only [1]."""
    by_ref = {r.ref: r for r in a.rows}
    rows = [by_ref[n] for n in dict.fromkeys(refs) if n != 1 and n in by_ref and by_ref[n].kind in _BUILDERS]
    kinds = list(dict.fromkeys(r.kind for r in rows))
    return "\n\n".join(_BUILDERS[k](a, [r for r in rows if r.kind == k]) for k in kinds) or None
