"""Verify: fail closed. The answer is only released if every citation points at real evidence and
nothing in it (codes, links, leftover reasoning) is missing from that evidence."""
from __future__ import annotations

import re
from typing import Any

from orchestrator import messages
from orchestrator.display import node_title
from orchestrator.state import ReplyParts, State, Status

MIN_PROSE = 20  # a reply that is only citation numbers says nothing
_REF = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")  # [2], [2, 3]; "[2][3]" is two matches
_URL = re.compile(r"https?://|www\.", re.IGNORECASE)
_CODES = (
    re.compile(r"\b\d{1,2}\.[A-Z]{1,4}\.[A-Z]\.\d{1,2}\b"),        # 5.NF.B.5, 8.EE.C.8
    re.compile(r"\b[A-Z]{2,6}-[A-Z]{1,4}\.[A-Z]\.\d{1,2}\b"),      # HSS-ID.C.7
)


def _cited(draft: str) -> list[int]:
    return [int(n) for group in _REF.findall(draft) for n in re.findall(r"\d+", group)]


def _evidence_text(state: State) -> str:
    parts: list[str] = []
    for e in state.evidence:
        parts += [x for x in (e.node.code, e.node.name, e.node.description) if x]
        if e.content:
            parts += [x for s in e.content.standards for x in (s.code, s.description) if x]
            parts += e.content.lessons
    return " ".join(parts)


def _ungrounded_code(draft: str, haystack: str) -> bool:
    return any(c not in haystack for pattern in _CODES for c in pattern.findall(draft))


def _refuse(reason: str) -> dict[str, Any]:
    return {"status": Status.REFUSED, "reply": messages.refused(), "verify_reason": reason}


def verify(state: State) -> dict[str, Any]:
    draft = state.draft or ""
    by_ref = {e.ref: e for e in state.evidence}
    cited = _cited(draft)
    prose = _REF.sub("", draft).strip(" \n-:,.")
    if not cited:
        return _refuse("failed: the model text has no citation")
    if len(prose) < MIN_PROSE:
        return _refuse("failed: the model text has almost no prose")
    if any(n not in by_ref for n in cited):
        return _refuse("failed: a citation points at no evidence")
    if "<think" in draft or "</think" in draft:
        return _refuse("failed: leftover model reasoning")
    if _URL.search(draft):
        return _refuse("failed: the model text contains a link")
    if _ungrounded_code(draft, _evidence_text(state)):
        return _refuse("failed: a standard code is not in the evidence")
    # preamble and appendix are written by code; their citations count but cannot make a bad draft pass
    body = "\n\n".join(x for x in (state.preamble, draft, state.appendix) if x)
    ordered = sorted(set(_cited(body)) & set(by_ref))
    sources = "\n".join(f"[{n}] {node_title(by_ref[n].node)}" for n in ordered)
    header = "Sources"
    note = ""
    if state.truncated:
        note = "\n\n(Results were truncated; only the nearest are shown.)"
    # the truncation note stays visible when folded: it says the list is incomplete (owner decision 2026-12-05)
    parts = ReplyParts(lead=[x for x in (state.preamble, note.strip()) if x], summary=draft,
                       details=[state.appendix] if state.appendix else [],
                       sources=f"{header}:\n{sources}", n_sources=len(ordered))
    return {
        "status": Status.ANSWERED,
        "reply": f"{body}{note}\n\n{header}:\n{sources}",
        "reply_parts": parts,
        "citations": [by_ref[n].node.id for n in ordered],
        "verify_reason": "passed: citations exist, no links, no unknown standard codes (claim wording is NOT checked)",
    }
