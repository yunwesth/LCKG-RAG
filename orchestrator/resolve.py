"""Resolve: map the user's words to one KG node. No LLM. Policy (owner, 2026-11-22): when a standard
could belong to several jurisdictions and the user named none, ask which one instead of guessing."""
from __future__ import annotations

import logging
from typing import Any

from common.errors import RagError, UnsafeQuery
from kg_tools.tools import NodeSummary
from orchestrator import messages, suggest, topic_match
from orchestrator.ports import KnowledgeTools
from orchestrator.resolve_trace import build_trace
from orchestrator.state import Intent, ResolveTrace, State, Status

log = logging.getLogger(__name__)

SEARCH_LABELS = ("StandardsFrameworkItem", "LessonGrouping")
AMBIGUITY_WINDOW = 5   # top hits inspected for jurisdiction spread
CODE_LIMIT = 60
TOPIC_LIMIT = 10
STATE_LIMIT = 20  # the stated state's own standards fetched when Resolve asks
TOPIC_LIMIT_WITH_STATE = 50  # the filter runs after retrieval, so the stated state's own hits need room to appear


def _user_text(state: State) -> str:
    return " ".join(m["content"] for m in state.messages if m.get("role") == "user").casefold()


def _match_jurisdiction(raw: str | None, known: list[str], user_text: str) -> str | None:
    """A jurisdiction counts only if it is a real one AND the user actually wrote it ("never guess")."""
    if not raw:
        return None
    wanted = raw.strip().casefold()
    match = next((k for k in known if k.casefold() == wanted), None)
    return match if match and match.casefold() in user_text else None


def _state_hits(tools: Any, concept: str, jurisdiction: str) -> tuple[list[NodeSummary], str]:
    """The stated state's own closest standards, or ([], note) when the tool is missing or fails: the ask path must
    never break because a suggestion could not be found."""
    search = getattr(tools, "search_in_jurisdiction", None)
    if not callable(search):
        return [], ""
    try:
        hits = search(concept, jurisdiction, limit=STATE_LIMIT).items
    except UnsafeQuery:
        raise  # a guard failure is a bug, not an outage: never hide it
    except (RagError, ValueError) as exc:  # outage or bad input: fall back to the reply without state standards
        log.warning("state search failed: %s", type(exc).__name__)
        return [], f"state search failed ({type(exc).__name__})"
    found = [NodeSummary(**h.model_dump(exclude={"score"})) for h in hits if h.jurisdiction == jurisdiction]
    return found, f"state search: {len(found)} hit{'' if len(found) == 1 else 's'}"


def make_resolve(tools: KnowledgeTools):
    def resolve(state: State) -> dict[str, Any]:
        u = state.understanding
        if u is None or u.intent is Intent.UNSUPPORTED or not (u.code or u.concept):
            return {"status": Status.UNSUPPORTED, "reply": messages.unsupported()}

        known = tools.list_jurisdictions()
        jurisdiction = _match_jurisdiction(u.jurisdiction, known, _user_text(state))
        candidates: list[NodeSummary] = []
        raw: list[tuple[NodeSummary, float | None]] = []  # every hit received, with its score: audit only

        if u.code:
            found = tools.find_standard_by_code(u.code, jurisdiction=jurisdiction, limit=CODE_LIMIT).items
            candidates = sorted(found, key=lambda c: (c.jurisdiction or "", c.id))  # same code twice: pick deterministically
            raw = [(c, None) for c in candidates]
        if not u.code and u.concept:  # an explicit code is never silently swapped for a topic search
            hits = tools.search_nodes(u.concept, labels=SEARCH_LABELS,
                                      limit=TOPIC_LIMIT_WITH_STATE if jurisdiction else TOPIC_LIMIT).items
            raw = [(NodeSummary(**h.model_dump(exclude={"score"})), h.score) for h in hits]
            candidates = [h for h in hits if jurisdiction is None or h.jurisdiction in (None, jurisdiction)]
            candidates = [NodeSummary(**h.model_dump(exclude={"score"})) for h in candidates]

        def trace(picked: NodeSummary | None, spread: list[str] | None = None, asked_reason: str | None = None) -> ResolveTrace:
            return build_trace(path="code" if u.code else "concept", query=u.code or u.concept, asked=u.jurisdiction,
                               used=jurisdiction, known=known, raw=raw, kept_ids={c.id for c in candidates},
                               picked_id=picked.id if picked else None, spread=spread, asked_reason=asked_reason)

        if not candidates:
            return {"status": Status.NOT_FOUND, "reply": messages.not_found(), "jurisdiction": jurisdiction,
                    "resolve_trace": trace(None)}

        # The topic exists only in other jurisdictions: the hits that matched it were dropped by the jurisdiction
        # filter and what is left shares no word with it. Picking the first survivor would answer a different
        # question, so ask instead. Needs a match on the dropped side, so a bad word check keeps today's pick.
        if not u.code and jurisdiction:
            words = topic_match.concept_tokens(u.concept)
            kept_ids = {c.id for c in candidates}
            others = [o for o in topic_match.elsewhere(words, [n for n, _ in raw if n.id not in kept_ids]) if o in known]
            # only the first survivor counts: it is the node Resolve would pick, so a better one further down
            # the list cannot rescue it
            if words and others and not topic_match.shares_word(words, candidates[0]):
                reason = f'the first kept hit shares no word with "{u.concept}"; it appears in {", ".join(others)}'
                dropped = [n for n, _ in raw if n.id not in kept_ids]
                state, state_note = _state_hits(tools, u.concept or "", jurisdiction)
                nearby = suggest.build_with_state(state, candidates, words, suggest.grade_band(words, dropped))
                lines = [line for _, line in nearby]
                if nearby:
                    reason += "; suggested: " + ", ".join(n.id for n, _ in nearby)
                if state_note:
                    reason += "; " + state_note
                return {"status": Status.CLARIFY,
                        "reply": messages.not_in_jurisdiction(u.concept, jurisdiction, others, lines),
                        "jurisdiction": jurisdiction, "resolve_trace": trace(None, asked_reason=reason)}

        top = candidates[0]
        if jurisdiction is None and top.label == "StandardsFrameworkItem":
            window = candidates if u.code else candidates[:AMBIGUITY_WINDOW]
            spread = sorted({c.jurisdiction for c in window if c.jurisdiction})
            if len(spread) > 1:
                return {"status": Status.CLARIFY, "reply": messages.clarify_jurisdiction(spread),
                        "resolve_trace": trace(None, spread)}
        return {"target": top, "jurisdiction": jurisdiction, "resolve_trace": trace(top)}

    return resolve
