"""Pipeline state. Each node reads it and returns only the fields it changes."""
from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field

from kg_tools.tools import LessonContent, NodeSummary
from orchestrator.student.models import Analytics


class Intent(str, Enum):
    PREREQUISITES = "prerequisites"
    LOOKUP = "lookup"
    SECTION_SUMMARY = "section_summary"    # student data: how a class is doing
    STUDENT_PROGRESS = "student_progress"  # student data: how one student is doing over time
    RETEACH = "reteach"                    # student data: what to reteach a class or a student
    CHAT = "chat"                # small talk: greeting, "who are you?", thanks
    UNSUPPORTED = "unsupported"


# questions answered from the student database (orchestrator/student), not the knowledge graph
STUDENT_INTENTS = frozenset({Intent.SECTION_SUMMARY, Intent.STUDENT_PROGRESS, Intent.RETEACH})


class Status(str, Enum):
    ANSWERED = "answered"
    CLARIFY = "clarify"          # we need the user to say which jurisdiction
    NOT_FOUND = "not_found"
    UNSUPPORTED = "unsupported"
    CHAT = "chat"                # small talk answered with a fixed guidance note
    REFUSED = "refused"          # fail-closed: the answer could not be verified


class Understanding(BaseModel):
    intent: Intent = Intent.UNSUPPORTED
    concept: str | None = None       # free-text topic, e.g. "multiplying fractions"
    code: str | None = None          # statement code, e.g. "8.EE.C.8"
    jurisdiction: str | None = None  # only if the user said it, e.g. "Texas"
    # student questions: names copied exactly as written, never completed (looked up by code, never guessed)
    section: str | None = None       # a class name, e.g. "Algebra 1 (3)"
    student: str | None = None       # a student's name or id
    teacher: str | None = None       # a teacher name written with the class, e.g. "Smith0010"


class Evidence(BaseModel):
    ref: int                         # the [n] the answer may cite
    node: NodeSummary
    distance: int | None = None      # hops from the target (None for the target itself)
    aligned: bool = False            # an equivalent standard whose prerequisites stand in for the target's
    content: LessonContent | None = None  # lesson groupings only: what the grouping teaches


class FurtherItem(BaseModel):
    """An indirect prerequisite saved for "show further back": only its id and how many steps back it was."""
    id: str
    distance: int
    ref: int  # the [n] it had in the original answer, so a follow-up keeps the numbers the teacher saw


class TurnIds(BaseModel):
    """What one answered turn leaves in memory. Ids and numbers only, never text."""
    target_id: str
    refs: dict[int, str] = Field(default_factory=dict)  # the [n] the reply cited -> node id
    further_back: list[FurtherItem] = Field(default_factory=list)


class Recalled(BaseModel):
    """Everything memory knows about the conversation so far, oldest turn first."""
    version: int = 1
    turns: list[TurnIds] = Field(default_factory=list)


class FollowupAction(str, Enum):
    EXPLAIN = "explain"              # "what is [2]?"
    FURTHER_BACK = "further_back"    # "what comes even earlier?"
    NONE = "none"                    # a new question: take the normal path


class Followup(BaseModel):
    action: FollowupAction = FollowupAction.NONE
    ref: int | None = None           # the [n] to explain


class ResolveCandidate(BaseModel):
    """One hit Resolve looked at, for the audit log. It never feeds back into the choice."""
    rank: int                         # 1-based position in the list Resolve received
    node: NodeSummary
    score: float | None = None        # fused rank score from the topic search; None on the code path
    kept: bool
    reason: str | None = None         # why it was dropped


class ResolveTrace(BaseModel):
    path: Literal["code", "concept"]
    query: str | None = None
    jurisdiction_asked: str | None = None   # what Understand returned
    jurisdiction_used: str | None = None    # what survived validation
    jurisdiction_note: str | None = None    # why it was not used
    candidates: list[ResolveCandidate] = Field(default_factory=list)  # capped rows
    total: int = 0                    # hits before the row cap
    decision: str = ""                # one line, written by code


class ReplyParts(BaseModel):
    """The pieces of a verified reply, as Verify wrote them, so orchestrator/layout.py can fold the long ones
    (branding/answer-fold-plan.md). Verify still writes the full reply; these are the same strings."""
    lead: list[str] = Field(default_factory=list)     # code notes that change how the summary reads: stay visible
    summary: str                                      # the verified model text, or the code-written fallback
    details: list[str] = Field(default_factory=list)  # code text that can be folded (notes, table, further back)
    sources: str                                      # "Sources:" block (and the student data line)
    n_sources: int
    table: str | None = None          # student answers: the cited rows as a table, shown under the summary
    chart: str | None = None          # class answers, on request: the caption and the Vega-Lite block (orchestrator/charts.py)


class State(BaseModel):
    messages: list[dict[str, str]]
    resolve_trace: ResolveTrace | None = None  # audit only: how the target was picked
    analytics: Analytics | None = None  # student path only: the class or student, and the code-written evidence
    recalled: Recalled | None = None  # set only when memory recognised the previous reply
    followup: Followup | None = None
    understanding: Understanding | None = None
    jurisdiction: str | None = None  # validated against the KG
    target: NodeSummary | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    truncated: bool = False
    draft: str | None = None          # the model's own text; Verify judges this alone
    preamble: str | None = None       # fixed text built by code, shown before the draft
    appendix: str | None = None       # fixed text built by code, shown after the draft
    reply_parts: ReplyParts | None = None  # set by Verify on an answer; layout.py may fold the reply from it
    # audit trail
    prompt: list[dict[str, str]] = Field(default_factory=list)  # the augmented prompt sent to the model
    understand_prompt: list[dict[str, str]] = Field(default_factory=list)  # what Understand sent to the model
    understand_raw: str | None = None  # the model's JSON text exactly as returned, before parsing
    verify_reason: str | None = None  # which check decided the outcome
    steps: list[dict[str, str | int]] = Field(default_factory=list)  # node name and duration
    model_name: str | None = None
    status: Status | None = None
    reply: str | None = None
    citations: list[str] = Field(default_factory=list)  # node ids cited in the verified reply
