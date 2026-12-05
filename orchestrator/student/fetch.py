"""fetch_analytics: read the data for the resolved class or student and build the code-written evidence.
One builder per question type in BUILDERS: a fourth type adds a builder, an intent and eval cases."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from common.errors import StudentDataUnavailable
from orchestrator import messages as kg_messages
from orchestrator.state import Intent, State, Status
from orchestrator.student import evidence as ev
from orchestrator.student import messages
from orchestrator.student.models import Analytics, StudentRules
from orchestrator.student.ports import StudentData
from student_tools.models import Snapshot


class NoData(Exception):
    """The class or student has nothing to report (concern 2.7), or must not be reported (a class too small):
    a fixed reply, never an empty table."""

    def __init__(self, reply: str, status: Status = Status.NOT_FOUND,
                 reason: str = "no data for this class or student") -> None:
        super().__init__(reply)
        self.reply, self.status, self.reason = reply, status, reason


Build = Callable[[StudentData, Analytics, list[Snapshot], Snapshot, StudentRules], Analytics]


def _class_summary(data, a, current, rules):
    """The class's scores, or NoData: no data at all, or fewer students than the owner's minimum (no numbers then)."""
    if a.section.data_section_id is None:
        raise NoData(messages.no_assessments(a.section))
    summary = data.section_summary(a.section.data_section_id, snapshot=current.name)
    if not summary.standards:
        raise NoData(messages.no_assessments(a.section))
    if ev.class_size(summary) < rules.min_class_size:
        raise NoData(messages.class_too_small(a.section, rules.min_class_size), Status.REFUSED,
                     "class below the minimum size")
    return summary


def _section_summary(data, a, snaps, current, rules):
    summary = _class_summary(data, a, current, rules)
    return ev.build_section_summary(a.intent, a.section, summary, current, rules, snapshots=snaps)


def _section_reteach(data, a, snaps, current, rules):
    summary = _class_summary(data, a, current, rules)
    sid = a.section.data_section_id
    missed = {s.code: data.missed_questions(sid, s.code, snapshot=current.name, limit=rules.missed_per_standard)
              for s in ev.weakest_standards(ev.reportable(summary, rules)[0], rules.reteach_standards)}
    return ev.build_section_reteach(a.intent, a.section, summary, missed, current, rules, snapshots=snaps)


def _trend(data, a):
    trend = data.student_trend(a.student.id)
    if not trend.standards:
        raise NoData(messages.no_student_data(a.student))
    return trend


def _student_progress(data, a, snaps, current, rules):
    return ev.build_student_progress(a.intent, a.student, _trend(data, a), snaps, current, rules)


def _student_reteach(data, a, snaps, current, rules):
    trend = _trend(data, a)
    missed = {(t.code, t.section_id): data.student_missed_questions(
        a.student.id, t.section_id, t.code, snapshot=current.name, limit=rules.missed_per_standard)
        for t in ev.weakest_trends(trend, rules.reteach_standards)}
    return ev.build_student_reteach(a.intent, a.student, trend, missed, snaps, current, rules)


# (intent, "section" or "student") -> builder
BUILDERS: dict[tuple[str, str], Build] = {
    (Intent.SECTION_SUMMARY.value, "section"): _section_summary,
    (Intent.RETEACH.value, "section"): _section_reteach,
    (Intent.STUDENT_PROGRESS.value, "student"): _student_progress,
    (Intent.RETEACH.value, "student"): _student_reteach,
}


def make_fetch_analytics(data: StudentData, rules: StudentRules):
    def fetch_analytics(state: State) -> dict[str, Any]:
        a = state.analytics
        build = BUILDERS.get((a.intent, "student" if a.student else "section")) if a else None
        if a is None or build is None:
            return {"status": Status.REFUSED, "reply": kg_messages.refused(), "verify_reason": "no builder for this question"}
        try:
            snaps = data.snapshots()
            current = next((s for s in snaps if s.name == rules.snapshot_current), None)
            if current is None:
                return {"status": Status.NOT_FOUND, "reply": messages.no_snapshot(rules.snapshot_current),
                        "verify_reason": "current snapshot missing"}
            return {"analytics": build(data, a, snaps, current, rules)}
        except NoData as nothing:
            return {"status": nothing.status, "reply": nothing.reply, "verify_reason": nothing.reason}
        except StudentDataUnavailable:
            return {"status": Status.REFUSED, "reply": kg_messages.unavailable(), "verify_reason": "student data unavailable"}

    return fetch_analytics
