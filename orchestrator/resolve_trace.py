"""Audit record of how Resolve picked its target. Pure functions: nothing here changes which node is chosen."""
from __future__ import annotations

from kg_tools.tools import NodeSummary
from orchestrator.state import ResolveCandidate, ResolveTrace

MAX_TRACE_ROWS = 20  # the code path can return 60 hits; the audit shows the first rows and the total


def jurisdiction_note(raw: str | None, known: list[str], used: str | None) -> str | None:
    """Why the jurisdiction Understand returned was not used (same three conditions as Resolve checks)."""
    if used:
        return None
    if not raw:
        return "not named by Understand"
    if raw.strip().casefold() not in {k.casefold() for k in known}:
        return "unknown to the KG"
    return "user did not write it"


def _decision(path: str, total: int, kept: int, picked_rank: int | None, spread: list[str] | None,
              asked_reason: str | None = None) -> str:
    # Resolve refused to pick a weak match and asked the user instead
    if asked_reason:
        return f"asked instead of picking: {asked_reason}"
    # Resolve asked the user which jurisdiction they mean
    if spread:
        return f"asked which jurisdiction: the top hits span {', '.join(spread)}"
    # nothing was picked: tell "the search found nothing" apart from "the filter removed everything"
    if picked_rank is None:
        if total == 0:
            return "not found: the search returned nothing"
        return f"not found: every hit ({total}) was dropped by the jurisdiction filter"
    # something was picked: say how far down the list it was and how many hits the filter removed first
    dropped = total - kept
    if dropped:
        return f"picked rank {picked_rank} of {total} after {dropped} were dropped by the jurisdiction filter"
    if path == "code":
        return f"picked rank {picked_rank} of {total} (sorted by jurisdiction, id)"
    return f"picked rank {picked_rank} of {total}"


def build_trace(*, path: str, query: str | None, asked: str | None, used: str | None, known: list[str],
                raw: list[tuple[NodeSummary, float | None]], kept_ids: set[str], picked_id: str | None,
                spread: list[str] | None = None, asked_reason: str | None = None) -> ResolveTrace:
    """`raw` is every hit Resolve received, in order, with its search score (None on the code path)."""
    rows = [
        ResolveCandidate(
            rank=i, node=node, score=score, kept=node.id in kept_ids,
            reason=None if node.id in kept_ids else f"jurisdiction {node.jurisdiction} is not {used}",
        )
        for i, (node, score) in enumerate(raw[:MAX_TRACE_ROWS], start=1)
    ]
    # the picked node's rank is looked up by id in the raw list: it is not position 1 once some hits are dropped
    picked_rank = next((i for i, (n, _) in enumerate(raw, start=1) if n.id == picked_id), None) if picked_id else None
    return ResolveTrace(
        path=path, query=query, jurisdiction_asked=asked, jurisdiction_used=used,
        jurisdiction_note=jurisdiction_note(asked, known, used), candidates=rows, total=len(raw),
        decision=_decision(path, len(raw), len(kept_ids), picked_rank, spread, asked_reason),
    )
