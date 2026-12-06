"""POC P6 server (charts/chart-poc-plan.md): the real pipeline, wrapped INSIDE this script so a pie chart is added
between the summary and the cited-rows table when the last question asks for one. No product file is changed.

    OLLAMA_THINK=false POC_PORT=8001 .venv/bin/python charts/scripts/poc_e2e_server.py <scratch_dir>

Only class answers (a class summary or reteach with standard rows) get a chart. The numbers are read from the
code-written fact `students by band: ...` of the rows, never from the model text. Every request is logged as booleans
and counts only (no question or answer text) to <scratch_dir>/p6_wrap.jsonl.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

import uvicorn  # noqa: E402

from common.settings import orchestrator_settings  # noqa: E402
from orchestrator.api import create_app  # noqa: E402
from orchestrator.state import Status  # noqa: E402
from orchestrator.student.table import CAPTION  # noqa: E402
from orchestrator.wiring import build_pipeline  # noqa: E402
from poc_detector import classify  # noqa: E402
from poc_pie_builder import block, facet_spec, parse_counts, pie_spec  # noqa: E402

LOG = Path(sys.argv[1]) / "p6_wrap.jsonl"
MAX_PIES = 6  # P2d: more than this is too much for one answer (proposal for the formal plan)
CITE = re.compile(r"\[(\d+)\]")


def last_user(msgs: list[dict[str, str]]) -> str:
    return [m["content"] for m in msgs if m["role"] == "user"][-1]


def pick_rows(state) -> tuple[list, str]:
    """The standard rows to draw: the named standard if there is one, else the rows the summary cites."""
    a = state.analytics
    std = [r for r in a.rows if r.kind == "standard"]
    code = state.understanding.code if state.understanding else None
    if code:
        hit = [r for r in std if r.cite_id.endswith("/std:" + code)]
        return hit, ("named standard" if hit else "named standard has no row")
    refs = []
    for m in CITE.finditer(state.reply_parts.summary if state.reply_parts else ""):
        n = int(m.group(1))
        if n not in refs:
            refs.append(n)
    cited = [r for r in std if r.ref in refs]
    return cited, ("cited rows" if cited else "summary cites no standard")


def add_chart(state) -> tuple[str, dict]:
    """Returns the reply with the chart (or unchanged) and what happened."""
    info = {"chart_built": False, "n_pies": 0, "why": ""}
    a = state.analytics
    if state.status is not Status.ANSWERED or a is None or a.student is not None or a.section is None or not state.reply:
        info["why"] = "not a class answer"
        return state.reply or "", info
    rows, why = pick_rows(state)
    info["why"] = why
    # one (code, counts) per row, counts parsed from the code-written fact string
    items = []
    for r in rows[:MAX_PIES]:
        counts = parse_counts(r.facts)
        if counts is None:
            continue
        items.append((r.cite_id.split("/std:", 1)[1], counts))
    if not items:
        return state.reply, info
    spec = pie_spec(*items[0]) if len(items) == 1 else facet_spec(items)
    chart = block(spec)
    reply = state.reply
    # between the summary and the table; without a table, before the fold
    marker = f"{CAPTION}\n\n" if f"{CAPTION}\n\n" in reply else "<details>"
    if marker not in reply:
        info["why"] = "no place for the chart"
        return reply, info
    i = reply.index(marker)
    info.update(chart_built=True, n_pies=len(items), capped=len(rows) > MAX_PIES)
    return reply[:i] + chart + "\n\n" + reply[i:], info


class Wrapped:
    """Same surface the API needs: run(msgs, on_progress), plus everything else from the real pipeline."""

    def __init__(self, inner) -> None:
        self._inner = inner

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def run(self, msgs, on_progress=None):
        state = self._inner.run(msgs) if on_progress is None else self._inner.run(msgs, on_progress)
        kind = classify(last_user(msgs))
        rec = {"t": time.strftime("%H:%M:%S"), "detector": kind, "reply_chars": len(state.reply or ""),
               "chart_built": False, "n_pies": 0, "reply_unchanged": True, "builder_ms": 0.0, "why": ""}
        # only a pie request touches the reply; every other question returns the pipeline's reply as it is
        if kind == "pie":
            start = time.perf_counter()
            new, info = add_chart(state)
            rec["builder_ms"] = round((time.perf_counter() - start) * 1000, 2)
            rec.update(info, reply_unchanged=(new == (state.reply or "")))
            state = state.model_copy(update={"reply": new})
        with LOG.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        return state


def main() -> None:
    cfg = orchestrator_settings()
    pipeline = build_pipeline()
    try:
        uvicorn.run(create_app(Wrapped(pipeline), cfg), host=cfg.host, port=int(os.environ.get("POC_PORT", cfg.port)))
    finally:
        pipeline.close()


if __name__ == "__main__":
    main()
