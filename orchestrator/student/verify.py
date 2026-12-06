"""verify_student: fail closed. The model's summary is released only if every citation is a real row, it has no
link, markup or leftover reasoning, and every number and standard code in it is in the code-written evidence
(C3; owner decision 3: strict). orchestrator/verify.py is not edited; its helpers are reused.

Numbers are checked per sentence too: a number must be in a row cited or named by code in that same sentence, the
subject row [1] or a note (review M3), so a right number taken from another standard's row is refused. Then
claims.py checks five fixed misreadings (share, band word, band count, comparative, direction); a misreading
replaces the model text with a code-written answer (owner decision (c)). Interpretation sentences are not checked.
Counts of students written as words are checked as digits by the claim check (number_words.py, check copy only).
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any

from orchestrator.state import ReplyParts, State, Status
from orchestrator.student import claims, messages, number_words
from orchestrator.student import evidence as ev
from orchestrator.student.models import Analytics, StudentRow
from orchestrator.student.table import cited_table
from orchestrator.verify import _REF, _URL, MIN_PROSE, _cited

# a code or code-like token: letters and digits joined by "." or "-", with at least one letter and one digit
# (A.REI.B.3, HS-ETS1-2, 5.NF.B.5, 6.1.12.GEOGI.12.A); compared as whole tokens, never as substrings
_CODE = claims.CODE
_NAMEISH = re.compile(r"\b[A-Za-z]+\d+[A-Za-z0-9]*\b")      # Jane0003, MP1, ETS1: names, not numbers
_NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,/:\-]\d+)*%?")    # 78.3%, 24, 2027-01-29, 2026-27, 16/24, 1,024
_WORD_NUMBER = re.compile(r"\b(?:eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
                          r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|percent)\b",
                          re.IGNORECASE)
# links and markup: the draft is plain prose, so any of these is refused (security review M3)
_MARKUP = re.compile(r"\]\(|!\[|<|>|//|\bdata:|\bjavascript:", re.IGNORECASE)
_DOMAIN = re.compile(r"\b[\w-]+\.(?:com|net|org|io|edu|gov|ly|co|me|app|dev)\b", re.IGNORECASE)
_ARROW = re.compile(r"\s->\s")                                # copied from a trend line: allowed
_PER_PERIOD = re.compile(r"\bthis (?:marking period|period|quarter|semester|term)\b", re.IGNORECASE)
# "U.S. History II" is not a sentence end; "the key is B." is (python review round 3)
_SENTENCE_END = re.compile(r"(?<=[.!?])(?<![A-Z]\.[A-Z]\.)\s+")
_LEADING_REFS = re.compile(r"^((?:\[\d+(?:\s*,\s*\d+)*\]\s*)+)")


_QUOTES = str.maketrans({"\u2019": "'", "\u2018": "'"})     # "hasn’t" must read as "hasn't" (rag review round 2)


def _norm(text: str) -> str:
    # full-width "７４" becomes "74", so it is checked like any number
    return unicodedata.normalize("NFKC", text).translate(_QUOTES)


def code_tokens(text: str) -> set[str]:
    return set(_CODE.findall(_norm(text)))


def number_tokens(text: str) -> set[str]:
    """Numbers as written ("78.3%", "24", "2027-01-29"), also when glued to letters ("74.0%of"). Codes, names such as
    Jane0003 or MP2, and citations are removed first."""
    text = _NAMEISH.sub(" ", _CODE.sub(" ", _REF.sub(" ", _norm(text))))
    return set(_NUMBER.findall(text))


def has_link_or_markup(text: str) -> bool:
    """Markup, or a bare domain that is not part of a whole standard code in capitals: "G.CO.B.6" is a code
    (falsification S1), "evil.com.9" and "site.com.B.6" are hosts (owner decision 1, 2026-12-05)."""
    if _MARKUP.search(text):
        return True
    return any(not ev.is_code_token(text[m.start():].split(maxsplit=1)[0]) for m in _DOMAIN.finditer(text))


def _sentences(draft: str) -> list[str]:
    """Split into sentences; a citation that opens a sentence ("... 78.3%. [2] Next") belongs to the one before."""
    out: list[str] = []
    for part in _SENTENCE_END.split(draft.strip()):
        m = _LEADING_REFS.match(part)
        if m and out:
            out[-1] += " " + m.group(1)
            part = part[m.end():]
        if part.strip():
            out.append(part)
    return out


def _rows_for(a: Analytics, sentence: str) -> list[StudentRow]:
    """The rows one sentence may use: the rows it cites, the rows whose standard code it names (the 14B model often
    names the right standard but cites a neighbouring line; C3 run 3) and the subject row."""
    refs, named = set(_cited(sentence)), code_tokens(sentence)
    return [r for r in a.rows if r.ref in refs or r.ref == 1 or (named and named & code_tokens(r.title))]


def _row_text(a: Analytics, sentence: str) -> str:
    """What the numbers in one sentence may come from: its rows (see _rows_for) and every note, global and per row
    (dates such as "nothing new assessed since 2027-01-29")."""
    parts = [*a.notes, ev.snap_label(a.snapshot) if a.snapshot else ""]
    parts += [n for r in a.rows for n in r.notes]
    for r in _rows_for(a, sentence):
        parts += [r.title, *r.facts]
    return "\n".join(parts)


def _refuse(reason: str) -> dict[str, Any]:
    return {"status": Status.REFUSED, "reply": messages.refused(), "verify_reason": reason}


def _cited_notes(a: Analytics, refs: list[int]) -> str | None:
    """Row notes ("little evidence", "nothing new assessed since ...") of the cited rows, written by code right after
    the summary, so they sit next to the claims whatever the model wrote (review M3)."""
    by_ref = {r.ref: r for r in a.rows}
    lines = [f"- [{n}] {note}" for n in refs for note in by_ref[n].notes]
    return "Notes on the lines cited above:\n" + "\n".join(lines) if lines else None


def _check(a: Analytics, draft: str) -> str | None:
    """The first failed check, or None."""
    by_ref = {r.ref for r in a.rows}
    cited = _cited(draft)
    prose = _REF.sub("", draft).strip(" \n-:,.")
    # same order as the KG verify: citations, prose, leftovers, links
    if not cited:
        return "failed: the model text has no citation"
    if len(prose) < MIN_PROSE:
        return "failed: the model text has almost no prose"
    if any(n not in by_ref for n in cited):
        return "failed: a citation points at no row"
    if "<think" in draft or "</think" in draft:
        return "failed: leftover model reasoning"
    if _URL.search(draft) or has_link_or_markup(_ARROW.sub(" ", draft)):
        return "failed: the model text contains a link or markup"
    if _PER_PERIOD.search(draft):
        return "failed: scores are cumulative, but the text speaks of one period"
    # numbers and codes: anywhere in the evidence first, then per sentence against the rows that sentence cites
    everything = ev.evidence_text(a)
    if _WORD_NUMBER.search(draft):
        return "failed: a number is written as a word"
    unknown = number_tokens(draft) - number_tokens(everything)
    if unknown:
        return f"failed: number not in the evidence: {', '.join(sorted(unknown)[:5])}"
    if code_tokens(draft) - code_tokens(everything):
        return "failed: a standard code is not in the evidence"
    for sentence in _sentences(draft):
        wrong = number_tokens(sentence) - number_tokens(_row_text(a, sentence))
        if wrong:
            return f"failed: number not in the rows cited in its sentence: {', '.join(sorted(wrong)[:5])}"
    return None


def _reply(state: State, a: Analytics, text: str, ordered: list[int]) -> tuple[str, ReplyParts]:
    """Preamble (global notes), the text, the cited rows' notes, the appendix (the table), Sources: all but `text`
    written by code. Also the same strings as pieces, for orchestrator/layout.py (privacy notes stay visible)."""
    by_ref = {r.ref: r for r in a.rows}
    cited = _cited_notes(a, ordered)
    body = "\n\n".join(x for x in (state.preamble, text, cited, state.appendix) if x)
    sources = "\n".join(f"[{n}] {by_ref[n].title}" for n in ordered)
    data_line = f"Student data: synthetic nv-live, snapshot {ev.snap_label(a.snapshot)}" if a.snapshot else ""
    sources_block = f"Sources:\n{sources}" + (f"\n{data_line}" if data_line else "")
    lead = ev.note_lines([n for n in a.notes if ev.is_visible_note(n)])
    rest = ev.note_lines([n for n in a.notes if not ev.is_visible_note(n)])
    parts = ReplyParts(lead=[lead] if lead else [], summary=text, table=cited_table(a, ordered),
                       details=[x for x in (rest, cited, state.appendix) if x], sources=sources_block,
                       n_sources=len(ordered))
    return f"{body}\n\n{sources_block}", parts


def _fallback_rows(a: Analytics) -> list[StudentRow]:
    """The subject row and, when there is one, the first standard or trend row: every builder puts the weakest first."""
    subject = next((r for r in a.rows if r.ref == 1), a.rows[0])
    weakest = next((r for r in a.rows if r.kind in ("standard", "trend")), None)
    return [subject, weakest] if weakest else [subject]


def _fallback_text(rows: list[StudentRow]) -> str:
    """The code-written answer used when the model text misreads a number (review: it must still answer)."""
    text = f"Here are the details from the student data for {rows[0].title} [{rows[0].ref}]."
    if len(rows) > 1:
        w = rows[1]
        score = next((f for f in w.facts if "score" in f), None)
        text += f" The weakest standard is {w.title}" + (f" ({score})" if score else "") + f" [{w.ref}]."
    return text


def verify_student(state: State) -> dict[str, Any]:
    a = state.analytics
    if a is None or not a.rows:
        return _refuse("failed: no student evidence")
    draft = state.draft or ""
    problem = _check(a, draft)
    if problem:
        return _refuse(problem)
    by_ref = {r.ref: r for r in a.rows}
    # "seven students" is checked as "7 students" by the claim check only; the text shown is not changed
    misread = claims.check(a.rows, [(number_words.as_digits(_norm(s)), _rows_for(a, s)) for s in _sentences(draft)],
                           a.notes)
    if misread:
        # owner decision (c), claim-wording-plan.md: the numbers are right but a meaning is wrong, so the model text is
        # dropped and one code-written sentence goes on top of the notes and the table; no refusal on screen
        rows = _fallback_rows(a)
        sentence = _fallback_text(rows)
        reply, parts = _reply(state, a, sentence, [r.ref for r in rows])
        return {"status": Status.ANSWERED, "reply": reply, "reply_parts": parts,
                "citations": [r.cite_id for r in rows],
                "verify_reason": f"fallback: claim check failed ({misread}); the model text was replaced by a "
                                 "code-written sentence"}
    ordered = sorted(set(_cited(draft)))
    reply, parts = _reply(state, a, draft, ordered)
    return {
        "status": Status.ANSWERED,
        "reply": reply,
        "reply_parts": parts,
        "citations": [by_ref[n].cite_id for n in ordered],
        "verify_reason": ("passed: citations exist, no links or markup, every number is in a row cited or named in "
                          "its sentence, every code is in the evidence, numbers keep their meaning (share, band, "
                          "band count, no comparative, trend direction); interpretation sentences are NOT checked"),
    }
