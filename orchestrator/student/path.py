"""The student branch of the graph: its nodes in order and its edges. graph.py only routes into it, so later student
changes stay here. B (KG prerequisites) slots in as `link_kg` after fetch_analytics when a linker is given."""
from __future__ import annotations

from collections.abc import Callable
from itertools import pairwise
from typing import Any

from langgraph.graph import END

from common.protocols import ChatModel
from orchestrator.state import STUDENT_INTENTS, State
from orchestrator.student import progress_lines  # noqa: F401 - registers the student progress lines
from orchestrator.student.fetch import make_fetch_analytics
from orchestrator.student.models import StudentRules
from orchestrator.student.ports import KgLinker, StudentData
from orchestrator.student.resolve import make_resolve_subject
from orchestrator.student.synthesize import make_synthesize_student
from orchestrator.student.verify import verify_student

ENTRY = "resolve_subject"


def is_student_question(state: State) -> bool:
    """A student intent, unless the question names a standard code but no class or student: "A student is struggling
    with 4.G.A.3; what should they have learned?" is a curriculum question (review H1, 51-case gate)."""
    u = state.understanding
    if u is None or u.intent not in STUDENT_INTENTS:
        return False
    return bool(u.section or u.student) or not u.code


def make_link_kg(linker: KgLinker):
    """B slot: fill each standard row's `kg` list. Not used in the demo (no linker is configured)."""
    def link_kg(state: State) -> dict[str, Any]:
        a = state.analytics
        codes = [r.title.split(" — ")[0] for r in a.rows if r.kind in ("standard", "trend")]
        links = linker.link(codes)
        rows = [r.model_copy(update={"kg": links.get(r.title.split(" — ")[0], [])}) if r.kind in ("standard", "trend")
                else r for r in a.rows]
        return {"analytics": a.model_copy(update={"rows": rows})}

    return link_kg


def student_nodes(chat: ChatModel, data: StudentData | None, rules: StudentRules,
                  linker: KgLinker | None = None) -> list[tuple[str, Callable[[State], dict]]]:
    nodes: list[tuple[str, Callable[[State], dict]]] = [(ENTRY, make_resolve_subject(data, rules))]
    if data is not None:
        nodes.append(("fetch_analytics", make_fetch_analytics(data, rules)))
        if linker is not None:
            nodes.append(("link_kg", make_link_kg(linker)))
        nodes += [("synthesize_student", make_synthesize_student(chat)), ("verify_student", verify_student)]
    return nodes


def wire_student_edges(g, nodes: list[tuple[str, Callable]]) -> None:
    """Chain the nodes in order; any node that set a status (a fixed reply) ends the run."""
    names = [n for n, _ in nodes]
    for here, nxt in pairwise(names):
        g.add_conditional_edges(here, lambda s, nxt=nxt: END if s.status else nxt)
    g.add_edge(names[-1], END)
