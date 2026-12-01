"""Pipeline state. Each node reads it and returns only the fields it changes."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field

from kg_tools.tools import LessonContent, NodeSummary


class Intent(str, Enum):
    PREREQUISITES = "prerequisites"
    LOOKUP = "lookup"
    CHAT = "chat"                # small talk: greeting, "who are you?", thanks
    UNSUPPORTED = "unsupported"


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


class Evidence(BaseModel):
    ref: int                         # the [n] the answer may cite
    node: NodeSummary
    distance: int | None = None      # hops from the target (None for the target itself)
    aligned: bool = False            # an equivalent standard whose prerequisites stand in for the target's
    content: LessonContent | None = None  # lesson groupings only: what the grouping teaches


class State(BaseModel):
    messages: list[dict[str, str]]
    understanding: Understanding | None = None
    jurisdiction: str | None = None  # validated against the KG
    target: NodeSummary | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    truncated: bool = False
    draft: str | None = None          # the model's own text; Verify judges this alone
    preamble: str | None = None       # fixed text built by code, shown before the draft
    appendix: str | None = None       # fixed text built by code, shown after the draft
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
