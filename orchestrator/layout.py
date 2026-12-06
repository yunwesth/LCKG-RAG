"""Answer layout "summary + one fold" (branding/answer-fold-plan.md). Applied once, in Pipeline.run, after Verify and
BEFORE turn memory stores the reply: memory keys hash the reply the client echoes back, so the fold must already be in
it. Only answered replies with pieces from Verify change; everything else passes through unchanged."""
from __future__ import annotations

import html

from orchestrator import next_step
from orchestrator.state import FollowupAction, State, Status
from orchestrator.student.table import CAPTION

SUMMARY = "Details and sources"
FOLD_OPEN = f"<details>\n<summary>{SUMMARY} ("  # turn memory keys on the text before this (turn_memory._visible)


def _shown(text: str) -> str:
    # graph, database and model text: a stray "<details>" or "</details>" must not open or close the fold
    return html.escape(text, quote=False)


def fold(state: State) -> State:
    p = state.reply_parts
    if state.status is not Status.ANSWERED or p is None:
        return state
    # a follow-up reply ("what comes even earlier?") is short and its list IS the answer: never folded
    if state.followup is not None and state.followup.action is not FollowupAction.NONE:
        return state
    details, step = list(p.details), None
    if state.analytics is not None:
        step = next_step.for_student(state.analytics)
    else:
        # KG: the "look further back" sentence ends the appendix, which may be followed by the truncation note
        for i, text in enumerate(details):
            rest, step = next_step.split_go_further(text)
            if step:
                details[i:i + 1] = [rest] if rest else []
                break
    # the cited-rows table (student answers) is written by code with safe cells: shown as is, so it renders
    table = [f"{CAPTION}\n\n{p.table}"] if p.table else []
    chart = [p.chart] if p.chart else []   # the block is written by code (orchestrator/student/chart.py): shown as is
    visible = [*p.lead, _shown(p.summary), *chart, *table, *([step] if step else [])]
    inside = "\n\n".join(_shown(x) for x in (*details, p.sources) if x)
    block = f"{FOLD_OPEN}{p.n_sources})</summary>\n\n{inside}\n\n</details>"
    return state.model_copy(update={"reply": "\n\n".join(visible) + "\n\n" + block})
