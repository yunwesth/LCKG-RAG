"""Progress lines for the student nodes (registered with orchestrator.progress.line_for). Fixed wording; a name from
the data is shown only if it is plain text."""
from __future__ import annotations

from orchestrator.progress import line_for
from orchestrator.state import State
from orchestrator.student.messages import class_label, safe


@line_for("resolve_subject")
def _after_resolve_subject(state: State) -> str | None:
    a = state.analytics
    if state.status is not None or a is None:
        return None  # the run ended with a fixed reply
    who = class_label(a.section) if a.section else safe(f"{a.student.first_name} {a.student.last_name}", "the student")
    return f"Found {who}. Reading the mastery data…"


@line_for("fetch_analytics")
def _after_fetch(state: State) -> str | None:
    return None if state.status is not None else "Writing the summary…"


@line_for("synthesize_student")
def _after_synthesize_student(state: State) -> str | None:
    return "Checking every number against the data…"
