"""Charts in a class answer, only when the teacher asks for one (charts/chart-build-plan.md, v1 = mastery-band pies).

attach() runs in Pipeline.run after Verify and before layout.fold. The request is found by a keyword detector in code
(orchestrator/chart_request.py); the model never sees it and Understand, Synthesize and Verify are not changed. The
numbers are copied by code from the rows' fact strings (orchestrator/student/chart.py). A request that cannot be met
gets one fixed line instead of a chart. When no chart is asked for, the state comes back as it was received.
"""
from __future__ import annotations

from orchestrator import messages
from orchestrator.chart_request import classify
from orchestrator.state import FollowupAction, Intent, State, Status
from orchestrator.student.chart import band_counts, pie_block
from orchestrator.student.models import StudentRow
from orchestrator.student.path import is_student_question
from orchestrator.student.table import code_of

_OPEN, _CLOSE = "```vega-lite\n", "\n```"
_CAPTION_GAP = f"{messages.CHART_CAPTION}\n\n"
_EARLIER = " (earlier code)"
_CLASS_INTENTS = (Intent.SECTION_SUMMARY.value, Intent.RETEACH.value)


def _last_user(state: State) -> str:
    return next((m["content"] for m in reversed(state.messages) if m["role"] == "user"), "")


def _student_turn(state: State) -> bool:
    """Only questions about classes or students can be charted. "graph", "chart" and "pie" are ordinary words in
    standards questions ("show the graph of prerequisites"): those answers are never touched."""
    return state.analytics is not None or is_student_question(state)


def _is_class_answer(state: State) -> bool:
    a = state.analytics
    return a is not None and a.section is not None and a.student is None and a.intent in _CLASS_INTENTS


def _folds(state: State) -> bool:
    """True when layout.fold will rebuild the reply from the pieces (so the pieces are what counts)."""
    followup = state.followup is not None and state.followup.action is not FollowupAction.NONE
    return state.status is Status.ANSWERED and state.reply_parts is not None and not followup


def _with_note(state: State, note: str) -> State:
    """The note goes at the top of an answer, or at the end of a reply that is not an answer."""
    if _folds(state):
        p = state.reply_parts
        return state.model_copy(update={"reply_parts": p.model_copy(update={"lead": [*p.lead, note]})})
    if state.reply is None:
        return state
    return state.model_copy(update={"reply": f"{state.reply}\n\n{note}"})


def _standard_rows(state: State) -> list[StudentRow]:
    """The standard rows to draw, in the order of the table: the named standard, else the cited ones (none: no chart,
    owner decision 2026-12-06, so the chart always matches the table)."""
    a = state.analytics
    standards = [r for r in a.rows if r.kind == "standard"]
    named = state.understanding.code if state.understanding else None
    if named:
        want = named.strip().casefold()
        exact = [r for r in standards if code_of(r).casefold() == want]
        # an earlier code reads "A.REI.3 (earlier code)" in the table: asking for "A.REI.3" finds it too
        return exact or [r for r in standards if code_of(r).casefold().removesuffix(_EARLIER) == want]
    by_id = {r.cite_id: r for r in standards}
    cited = [by_id[c] for c in dict.fromkeys(state.citations) if c in by_id]
    return cited


def _pie(state: State, max_pies: int) -> State:
    rows = _standard_rows(state)
    named = state.understanding.code if state.understanding else None
    if not rows:
        return _with_note(state, messages.chart_no_standard(named) if named else messages.CHART_NO_CITED_STANDARD)
    drawable = [r for r in rows if band_counts(r) is not None]   # cap what can be drawn, not what was asked
    shown = drawable[:max_pies]
    block = pie_block(shown)
    if block is None:
        return _with_note(state, messages.CHART_FAILED)
    chart = _CAPTION_GAP + block
    if len(drawable) > len(shown):
        chart += "\n\n" + messages.CHART_CAPPED.format(n=len(shown))
    p = state.reply_parts
    return state.model_copy(update={"reply_parts": p.model_copy(update={"chart": chart})})


def attach(state: State, max_pies: int) -> State:
    """Add the pie chart, or the one line that says why there is none, to a finished reply."""
    kind = classify(_last_user(state))
    if kind == "none" or not _student_turn(state):
        return state
    if kind == "other_chart":
        return _with_note(state, messages.CHART_ONLY_PIES)
    if _folds(state) and _is_class_answer(state):
        return _pie(state, max_pies)
    # a teacher who named a class and got no answer (too small, no data) must not be told to name one
    named_class = state.understanding is not None and bool(state.understanding.section)
    if state.status is not Status.ANSWERED and named_class:
        return state
    return _with_note(state, messages.CHART_ONLY_CLASS)


def _closing_fence(text: str, pos: int) -> int:
    """Index of the next line that is exactly a closing fence ("```" alone), or -1. The next block's opening fence
    ("```vega-lite") is not a closer."""
    while (i := text.find(_CLOSE, pos)) != -1:
        after = i + len(_CLOSE)
        if after == len(text) or text[after] == "\n":
            return i
        pos = i + 1
    return -1


def strip_blocks(text: str) -> str:
    """Remove chart blocks (and the caption line above each) from an earlier assistant message, so a long chat is not
    cut off by the character limit because of them. A block that never closes is left alone. Linear: str.find only."""
    if _OPEN not in text:
        return text
    out: list[str] = []
    pos = 0
    while (start := text.find(_OPEN, pos)) != -1:
        end = _closing_fence(text, start + len(_OPEN))
        if end == -1:
            break
        cut = start - len(_CAPTION_GAP) if text.startswith(_CAPTION_GAP, max(start - len(_CAPTION_GAP), 0)) else start
        out.append(text[pos:cut])
        pos = end + len(_CLOSE)
        # the blank line that followed the block goes with it
        while text.startswith("\n", pos) and (not out[-1] or out[-1].endswith("\n")):
            pos += 1
    out.append(text[pos:])
    return "".join(out)
