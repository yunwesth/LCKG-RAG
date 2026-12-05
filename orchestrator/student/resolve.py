"""resolve_subject: find the class or the student the question is about. Code only, never a guess.

The name must appear in the conversation Understand saw (copied, never invented). A lookup that is not exactly one
match ends the run with a fixed reply: "which one?", "please give the full name", or "not found" (POC A2, A4)."""
from __future__ import annotations

from typing import Any

from common.errors import StudentDataUnavailable
from orchestrator import messages as kg_messages
from orchestrator.state import Intent, State, Status
from orchestrator.student import messages
from orchestrator.student.models import Analytics, StudentRules
from orchestrator.student.ports import StudentData
from orchestrator.understand import render_conversation


def _norm(text: str) -> str:
    return " ".join(text.split()).casefold()


def written(name: str | None, conversation: str) -> str | None:
    """The name only if the user (or our own last reply) actually wrote it; otherwise None."""
    if name and name.strip() and _norm(name) in _norm(conversation):
        return " ".join(name.split())
    return None


def _end(status: Status, reply: str, reason: str) -> dict[str, Any]:
    return {"status": status, "reply": reply, "verify_reason": reason}


def make_resolve_subject(data: StudentData | None, rules: StudentRules):
    def resolve_subject(state: State) -> dict[str, Any]:
        if data is None:
            return _end(Status.UNSUPPORTED, messages.not_connected(), "student data is not configured")
        u = state.understanding
        intent = u.intent if u else Intent.UNSUPPORTED
        text = render_conversation(state.messages)
        student, section, teacher = (written(getattr(u, f, None), text) for f in ("student", "section", "teacher"))
        try:
            # a student question needs a student; reteach works for either, the student first if one is named
            if intent is Intent.STUDENT_PROGRESS or (intent is Intent.RETEACH and student):
                return _student(data, rules, intent, student)
            return _section(data, intent, section, teacher)
        except StudentDataUnavailable:
            return _end(Status.REFUSED, kg_messages.unavailable(), "student data unavailable")

    return resolve_subject


def _student(data: StudentData, rules: StudentRules, intent: Intent, student: str | None) -> dict[str, Any]:
    if not student:
        return _end(Status.CLARIFY, messages.which_subject(), "no student named in the conversation")
    found = data.find_students(student, cap=rules.max_candidates)
    if found.outcome == "none":
        return _end(Status.NOT_FOUND, messages.student_not_found(student), "no student matches")
    if found.outcome == "too_many":
        return _end(Status.CLARIFY, messages.too_many_students(found.total), f"{found.total} students match")
    if found.outcome == "several":
        return _end(Status.CLARIFY, messages.which_student(found.matches), f"{found.total} students match")
    return {"analytics": Analytics(intent=intent.value, student=found.matches[0])}


def _section(data: StudentData, intent: Intent, section: str | None, teacher: str | None) -> dict[str, Any]:
    if not section:
        return _end(Status.CLARIFY, messages.which_subject(), "no class named in the conversation")
    found = data.find_sections(section, teacher=teacher)
    if not found and teacher:
        # the class exists but the teacher was written another way ("Mr. Smith"): list the real teachers instead
        # of saying the class does not exist (review M3)
        found = data.find_sections(section)
        if found:
            return _end(Status.CLARIFY, messages.which_class(found), f"no class taught by that teacher; {len(found)} "
                        "classes by that name")
    if not found:
        return _end(Status.NOT_FOUND, messages.class_not_found(section), "no class matches")
    if len(found) > 1:
        return _end(Status.CLARIFY, messages.which_class(found), f"{len(found)} classes match")
    return {"analytics": Analytics(intent=intent.value, section=found[0])}
