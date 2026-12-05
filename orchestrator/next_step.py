"""The one next-question line shown under a folded answer (branding/answer-fold-plan.md section 4).
Written by code, never by the model: only questions the pipeline can answer, no [n] citations, and names only when
they pass the student-path allowlist (otherwise no line at all)."""
from __future__ import annotations

from orchestrator import messages
from orchestrator.state import Intent
from orchestrator.student.messages import safe
from orchestrator.student.models import Analytics

_PREFIX = "You could ask:"


def _clean(text: str) -> str | None:
    shown = safe(text, "")
    return shown or None


def _class(a: Analytics) -> str | None:
    if a.section is None or not a.section.teachers:
        return None
    words = (a.section.teachers[0] or "").split()   # a class may have no teacher name (LEFT JOIN on staff)
    if not words:
        return None
    name, teacher = _clean(a.section.name), _clean(words[-1])
    return f"{name} with {teacher}" if name and teacher else None


def _student(a: Analytics) -> str | None:
    if a.student is None:
        return None
    return _clean(f"{a.student.first_name} {a.student.last_name}")


def for_student(a: Analytics) -> str | None:
    """Class summary -> reteach for that class; student progress -> what to review; reteach -> back to how it is doing."""
    if a.intent == Intent.SECTION_SUMMARY.value and (cls := _class(a)):
        return f"{_PREFIX} What should I reteach in {cls}?"
    if a.intent == Intent.STUDENT_PROGRESS.value and (who := _student(a)):
        return f"{_PREFIX} What should {who} review?"
    if a.intent == Intent.RETEACH.value:
        subject = _class(a) if a.section is not None else _student(a)
        if subject:
            return f"{_PREFIX} How is {subject} doing?"
    return None


def split_go_further(appendix: str) -> tuple[str | None, str | None]:
    """The KG appendix ends with the code-written "To look one step further back, you can ask: ..." sentence; it becomes
    the visible next-question line and leaves the folded part, so it is shown once."""
    head, _, last = appendix.rpartition("\n")
    if last.startswith(messages.GO_FURTHER):
        return (head.rstrip("\n") or None), last
    return appendix, None
