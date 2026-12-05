"""What the student path keeps in the pipeline state. Every text here is written by code from the data."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

from student_tools.models import SectionMatch, Snapshot, StudentMatch


class KgLink(BaseModel):
    """Slot for B (KG prerequisites, after the demo): a KG item linked to a student standard row."""
    code: str
    title: str


class PathPoint(BaseModel):
    """One snapshot of a trend row, as shown: lets the claim check compare a sentence with one step (gap 2)."""
    name: str                                 # snapshot name from the data, e.g. "2026-27 MP2"
    date: str                                 # ISO date, e.g. "2027-01-29"
    score: str                                # the rounded score as written, e.g. "36.4%"


class StudentRow(BaseModel):
    ref: int                                  # the [n] the answer may cite; [1] = the class or the student
    kind: Literal["subject", "standard", "trend", "question"]
    cite_id: str                              # e.g. "section:25", "section:25/std:S.ID.B.6"
    title: str                                # e.g. "S.ID.B.6 — Represent data on two quantitative variables..."
    facts: list[str] = Field(default_factory=list)   # pre-formatted, e.g. "class average score 78.3% (near)"
    notes: list[str] = Field(default_factory=list)   # fixed notes for this row, e.g. "little evidence"
    kg: list[KgLink] = Field(default_factory=list)   # B slot; always empty in the demo
    # what each number in `facts` means, for the claim check (claim-wording-plan.md step 2); written with the facts
    roles: dict[str, list[str]] = Field(default_factory=dict)  # "78.3%" -> ["score"], "5" -> ["band_count:not yet"]
    bands: dict[str, str] = Field(default_factory=dict)        # a score -> its band, e.g. "78.3%" -> "near"
    change: str | None = None                                  # trend rows: "up", "down" or "no change"
    points: list[PathPoint] = Field(default_factory=list)      # trend rows: every snapshot, in date order


class Analytics(BaseModel):
    intent: str                               # an orchestrator.state.Intent value (kept as text: no import cycle)
    section: SectionMatch | None = None       # the class asked about, once resolved
    student: StudentMatch | None = None       # the student asked about, once resolved
    snapshot: Snapshot | None = None          # the snapshot the numbers come from ("Current")
    rows: list[StudentRow] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)   # global fixed notes, shown verbatim before the model text
    truncated: bool = False


@dataclass(frozen=True)
class StudentRules:
    """Answer rules from settings (owner decisions D1, D2, D4). Defaults equal the .env.example values."""
    snapshot_current: str = "Current"
    band_mastered: float = 0.8
    band_near: float = 0.6
    little_evidence_min: int = 3
    max_candidates: int = 5
    max_rows: int = 15
    reteach_standards: int = 3
    missed_per_standard: int = 3
    min_class_size: int = 5

    @classmethod
    def from_settings(cls, s) -> StudentRules:
        return cls(snapshot_current=s.snapshot_current, band_mastered=s.band_mastered, band_near=s.band_near,
                   little_evidence_min=s.little_evidence_min, max_candidates=s.max_candidates, max_rows=s.max_rows,
                   reteach_standards=s.reteach_standards, missed_per_standard=s.missed_per_standard,
                   min_class_size=s.min_class_size)
