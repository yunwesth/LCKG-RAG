"""Results of the student-data tools. Raw values only (Decimal, date): formatting is the orchestrator's job."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class Snapshot(BaseModel):
    name: str                          # e.g. "2026-27 MP1"; cumulative from the first school day
    date: date


class SectionMatch(BaseModel):
    """One class. A co-taught class is several section rows (one per teacher) but one match."""
    class_key: str                     # source_id without ":T<teacher>", or "row:<id>" when there is no such suffix
    name: str
    teachers: list[str]
    data_section_id: int | None        # the row that holds the mastery data; None = no row of the class has any


class StudentMatch(BaseModel):
    id: int
    first_name: str
    last_name: str
    grade_level: int | None = None


class StudentLookup(BaseModel):
    outcome: Literal["one", "several", "too_many", "none"]
    matches: list[StudentMatch] = Field(default_factory=list)  # empty for too_many and none
    total: int = 0


class StandardScores(BaseModel):
    code: str
    description: str | None = None
    scores: list[Decimal]              # one per student
    questions: int                     # tagged questions up to the snapshot date
    last_assessed: date | None = None  # latest assessment on this standard in this class


class SectionSummary(BaseModel):
    standards: list[StandardScores]
    truncated: bool = False


class TrendPoint(BaseModel):
    snapshot: Snapshot
    score: Decimal


class StandardTrend(BaseModel):
    code: str
    description: str | None = None
    section_id: int
    section_name: str
    teacher: str | None = None         # last name of the teacher of the row that holds the data
    points: list[TrendPoint]           # in date order
    questions: int
    last_assessed: date | None = None


class StudentTrend(BaseModel):
    standards: list[StandardTrend]
    truncated: bool = False


class QuestionStat(BaseModel):
    assessment: str
    assessment_date: date
    question: int
    key: str
    students: int
    full: int = 0
    partial: int = 0
    wrong: int = 0                     # wrong letters and "(no credit)"
    no_response: int = 0
    top_wrong: str | None = None       # most common wrong answer (ties by letter)


class MissedQuestions(BaseModel):
    code: str
    items: list[QuestionStat]          # only questions not everyone got fully right, lowest share first
    questions: int                     # all questions tagged with the standard
    truncated: bool = False
