"""Renders one request's audit trail as a collapsed block under the reply (Markdown, off by default).

It shows what the model was given, what it wrote and how Verify judged it. Everything that came from the
model, the user or the graph sits inside a code fence, so unverified text can never render as a link or image.
"""
from __future__ import annotations

import re

from orchestrator.display import node_title
from orchestrator.state import ResolveTrace, State

SUMMARY = "<summary>Audit log</summary>"
_BLOCK = re.compile(r"\n*<details>\s*" + re.escape(SUMMARY) + r".*\Z", re.DOTALL)
MAX_BLOCK_CHARS = 8000


def strip_audit(text: str) -> str:
    """Remove the block from an earlier reply, so it never returns to the model or counts against size limits."""
    return _BLOCK.sub("", text)


def _fence(text: str) -> str:
    if len(text) > MAX_BLOCK_CHARS:
        text = text[:MAX_BLOCK_CHARS] + "\n… (cut)"
    longest = max((len(m) for m in re.findall(r"`+", text)), default=0)
    ticks = "`" * max(3, longest + 1)
    return f"{ticks}text\n{text}\n{ticks}"


def _evidence_lines(state: State) -> str:
    lines = []
    for e in state.evidence:
        role = "aligned" if e.aligned else "target" if e.distance is None else f"distance {e.distance}"
        extra = ""
        if e.content:
            codes = ", ".join(s.code or "(no code)" for s in e.content.standards) or "none"
            extra = f" | standards: {codes} | lessons: {len(e.content.lessons)}"
        lines.append(f"[{e.ref}] {role} | {node_title(e.node)} | id={e.node.id}{extra}")
    return "\n".join(lines)


def _one_line(text: str, limit: int = 200) -> str:
    return " ".join(text.split())[:limit]


def _resolve_lines(trace: ResolveTrace) -> str:
    """How the target was picked. Titles come from the graph, so this text is only ever shown inside a code fence."""
    # header: what was searched, which jurisdiction was asked for and used, and the one-line decision
    # model and graph text must stay on its own line, or a newline in it could forge another header line
    head = [
        f"path: {trace.path}",
        f"query: {_one_line(trace.query or 'none')}",
        f"jurisdiction asked: {_one_line(trace.jurisdiction_asked or 'none')}",
        f"jurisdiction used: {_one_line(trace.jurisdiction_used or 'none')}" + (f" ({trace.jurisdiction_note})" if trace.jurisdiction_note else ""),
        f"decision: {_one_line(trace.decision)}",
        "",
    ]
    # one row per hit Resolve received, with the reason it was dropped, so a wrong pick can be traced
    rows = []
    for c in trace.candidates:
        status = "kept" if c.kept else f"dropped ({c.reason})"
        score = f" | score (rank fusion) {c.score:.4f}" if c.score is not None else ""
        where = c.node.jurisdiction or "none"
        row = f"#{c.rank} {status} | {c.node.label} | {node_title(c.node)} | jurisdiction: {where}{score} | id={c.node.id}"
        rows.append(" ".join(row.split()))  # one line per hit: a title with newlines cannot forge another row
    if trace.total > len(trace.candidates):
        rows.append(f"… {trace.total - len(trace.candidates)} more not shown")
    return "\n".join(head + rows)


def render_audit(state: State) -> str:
    u = state.understanding
    steps = ", ".join(f"{s['node']} {s['ms']} ms" for s in state.steps)
    target = f"{node_title(state.target)} | id={state.target.id}" if state.target else "none"
    summary = [
        f"status: {state.status.value if state.status else 'unknown'}",
        f"model: {state.model_name or 'unknown'}",
        f"steps: {steps or 'not recorded (the run did not finish)'}",
        f"target: {target}",
        f"jurisdiction: {state.jurisdiction or 'none'}",
        f"verify: {state.verify_reason or 'not run'}",
    ]
    parts = [f"<details>\n{SUMMARY}", "**Run**", _fence("\n".join(summary))]
    if state.understand_prompt:
        asked = "\n\n".join(f"--- {m['role']} ---\n{m['content']}" for m in state.understand_prompt)
        parts += ["**Understand: prompt sent to the model**", _fence(asked)]
    if state.understand_raw is not None:
        parts += ["**Understand: JSON the model returned (sent on to Resolve after parsing)**", _fence(state.understand_raw)]
    if u:
        parts += ["**Understand: parsed request handed to Resolve**", _fence(u.model_dump_json(indent=2))]
    if state.resolve_trace:
        parts += ["**Resolve: how the target was picked**", _fence(_resolve_lines(state.resolve_trace))]
    if state.evidence:
        parts += ["**Evidence**", _fence(_evidence_lines(state))]
    if state.prompt:
        prompt = "\n\n".join(f"--- {m['role']} ---\n{m['content']}" for m in state.prompt)
        parts += ["**Augmented prompt sent to the model**", _fence(prompt),
                  "**Raw model output (before Verify; may be unverified)**", _fence(state.draft or "")]
    parts.append("</details>")
    return "\n\n" + "\n\n".join(parts)
