"""One short human-readable line for a node, used in sources and fixed messages."""
from __future__ import annotations

from kg_tools.tools import NodeSummary

NAME_CHARS = 110


def _short(text: str) -> str:
    if len(text) <= NAME_CHARS:
        return text
    return text[:NAME_CHARS].rsplit(" ", 1)[0].rstrip(",;:( ") + "…"


def node_title(n: NodeSummary) -> str:
    head = " — ".join(x for x in (n.code, _short(n.name or n.description or "")) if x) or n.id
    extra = ", ".join(x for x in (n.jurisdiction, ("grade " + "/".join(n.grade_level)) if n.grade_level else None) if x)
    return f"{head} ({extra})" if extra else head
