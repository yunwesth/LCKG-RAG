"""What the student path needs from the student-data layer, as Protocols, so nodes are tested with fakes.
Lives here, not in common/protocols.py, because it returns student_tools models (same precedent as
orchestrator/ports.py::KnowledgeTools). Access control later = a wrapper implementing StudentData with a viewer scope."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from orchestrator.student.models import KgLink
from student_tools.models import (
    MissedQuestions,
    SectionMatch,
    SectionSummary,
    Snapshot,
    StudentLookup,
    StudentTrend,
)


class StudentData(Protocol):
    def snapshots(self) -> list[Snapshot]: ...

    def find_sections(self, name: str, *, teacher: str | None = None) -> list[SectionMatch]: ...

    def find_students(self, text: str, *, cap: int) -> StudentLookup: ...

    def section_summary(self, data_section_id: int, *, snapshot: str) -> SectionSummary: ...

    def student_trend(self, student_id: int) -> StudentTrend: ...

    def missed_questions(self, data_section_id: int, code: str, *, snapshot: str, limit: int) -> MissedQuestions: ...

    def student_missed_questions(self, student_id: int, section_id: int, code: str, *, snapshot: str,
                                 limit: int) -> MissedQuestions: ...


class KgLinker(Protocol):
    """Slot for B (KG prerequisites, after the demo). No implementation in the demo."""

    def link(self, codes: Sequence[str]) -> dict[str, list[KgLink]]: ...
