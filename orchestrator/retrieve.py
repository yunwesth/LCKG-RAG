"""Retrieve: fixed tool calls that gather evidence for the resolved node. No LLM."""
from __future__ import annotations

from typing import Any

from orchestrator.ports import KnowledgeTools
from orchestrator.state import Evidence, State

MAX_DEPTH = 3
EVIDENCE_LIMIT = 15
ALIGNMENT_REL = "hasStandardAlignment"
ALIGNMENT_LIMIT = 20
ENRICH_LIMIT = 6  # direct prerequisites that get lesson content (two queries each)


def _aligned_prerequisites(tools: KnowledgeTools, target):
    """The target has no recorded prerequisites: borrow them from an aligned standard that does.

    Candidates are tried in a fixed order (jurisdiction, id) so the same question gets the same answer.
    """
    near = tools.get_neighbors(target.id, rel_type=ALIGNMENT_REL, direction="both", limit=ALIGNMENT_LIMIT)
    candidates = sorted(
        (n for n in near.items if n.label == "StandardsFrameworkItem" and n.id != target.id),
        key=lambda n: (n.jurisdiction or "", n.id),
    )
    for cand in candidates:
        result = tools.get_prerequisites(cand.id, max_depth=MAX_DEPTH, limit=EVIDENCE_LIMIT)
        if result.items:
            return cand, result
    return None, None


def _add_lesson_content(tools: KnowledgeTools, evidence: list[Evidence]) -> list[Evidence]:
    """Lesson groupings are bare titles, so the target and its direct prerequisites get their standards and
    lesson names. Indirect ones stay bare: the answer only names them."""
    keep = [e for e in evidence if e.distance is None or e.distance == 1][: ENRICH_LIMIT + 1]
    wanted = {e.ref for e in keep}
    return [
        e.model_copy(update={"content": tools.get_lesson_content(e.node.id)}) if e.ref in wanted else e
        for e in evidence
    ]


def make_retrieve(tools: KnowledgeTools):
    def retrieve(state: State) -> dict[str, Any]:
        target = state.target
        if target is None:  # the graph only routes here after Resolve found a node
            raise RuntimeError("retrieve ran without a resolved target")
        evidence = [Evidence(ref=1, node=target)]
        truncated = False
        if target.label == "StandardsFrameworkItem":
            result = tools.get_prerequisites(target.id, max_depth=MAX_DEPTH, limit=EVIDENCE_LIMIT)
        elif target.label == "LessonGrouping":
            result = tools.get_lesson_prerequisites(target.id, max_depth=MAX_DEPTH, limit=EVIDENCE_LIMIT)
        else:
            result = None
        aligned = None
        if result is not None and not result.items and target.label == "StandardsFrameworkItem":
            aligned, result = _aligned_prerequisites(tools, target)
        if result is not None:
            truncated = result.truncated
            start = 2
            if aligned is not None and result.items:
                evidence.append(Evidence(ref=2, node=aligned, distance=0, aligned=True))
                start = 3
            for i, item in enumerate(result.items, start=start):
                evidence.append(Evidence(ref=i, node=item, distance=item.distance))
        if target.label == "LessonGrouping" and len(evidence) > 1:
            evidence = _add_lesson_content(tools, evidence)
        return {"evidence": evidence, "truncated": truncated}

    return retrieve
