"""POC P1 (charts/chart-poc-plan.md): fake OpenAI-compatible server with canned answers.

Purpose: see whether Open WebUI 0.13.4 draws `vega-lite` and `mermaid` code blocks inside a chat message, before any
product code is written. Nothing here touches the real pipeline, the database or a model.
Pass criteria are fixed in the plan (P1a-P1i); results go to charts/POC1-result.md.

The last user message picks the answer: it must contain a keyword such as `render-1a` (see CASES at the bottom).
Run (only while `scripts.serve` is stopped, same address):
    .venv/bin/python charts/scripts/poc_stub_server.py
Logs never print headers, so the Bearer key is not written anywhere.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repo root (project rule: POC scripts do this)

import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import JSONResponse, StreamingResponse  # noqa: E402

MODEL = os.environ.get("ORCH_MODEL_ID", "NVAI")
SCHEMA = "https://vega.github.io/schema/vega-lite/v6.json"
BANDS = ("Mastered", "Near", "Not yet")
COLORS = ["#2166ac", "#e0a526", "#c4451c"]  # blue / gold / vermilion: separable without red-green


def _rows(code: str, counts: tuple[int, int, int]) -> list[dict]:
    return [{"standard": code, "band": b, "students": n, "label": f"{b}: {n}"} for b, n in zip(BANDS, counts)]


# ---------- Vega-Lite builders ----------
def vega_pie(code: str, counts: tuple[int, int, int], theme: str = "default", title: str | None = None) -> dict:
    n = sum(counts)
    spec: dict = {
        "$schema": SCHEMA,
        "title": title or f"{code}: students by band (of {n})",
        "data": {"values": _rows(code, counts)},
        "width": 160, "height": 160,
        "layer": [
            {"mark": {"type": "arc", "outerRadius": 75},
             "encoding": {"theta": {"field": "students", "type": "quantitative", "stack": True},
                          "order": {"field": "band", "sort": "ascending"},
                          "color": {"field": "label", "type": "nominal", "sort": None, "title": "Band: students",
                                    "scale": {"domain": [r["label"] for r in _rows(code, counts)], "range": COLORS}}}},
            {"mark": {"type": "text", "radius": 55, "fontWeight": "bold", "color": "white"},
             "transform": [{"filter": "datum.students > 0"}],
             "encoding": {"theta": {"field": "students", "type": "quantitative", "stack": True},
                          "order": {"field": "band", "sort": "ascending"},
                          "text": {"field": "students", "type": "quantitative"}}},
        ],
        "view": {"stroke": None},
    }
    if theme == "transparent":  # no own background, mid-tone text readable on white and on dark
        spec["background"] = "transparent"
        spec["config"] = {"title": {"color": "#8a8a8a"}, "legend": {"labelColor": "#8a8a8a", "titleColor": "#8a8a8a"}}
    elif theme == "dark":
        spec["background"] = "#1e1e1e"
        spec["config"] = {"title": {"color": "#eeeeee"}, "legend": {"labelColor": "#eeeeee", "titleColor": "#eeeeee"}}
    return spec


def vega_facet(codes: list[str], counts: tuple[int, int, int]) -> dict:
    """One spec, several small pies (facet by standard)."""
    values = [r for c in codes for r in _rows(c, counts)]
    return {
        "$schema": SCHEMA,
        "title": f"Students by band, {len(codes)} standards (of {sum(counts)})",
        "data": {"values": values},
        "facet": {"field": "standard", "type": "nominal", "title": None}, "columns": 3,
        "spec": {"width": 110, "height": 110,
                 "layer": [
                     {"mark": {"type": "arc", "outerRadius": 50},
                      "encoding": {"theta": {"field": "students", "type": "quantitative", "stack": True},
                                   "order": {"field": "band", "sort": "ascending"},
                                   "color": {"field": "band", "type": "nominal", "title": "Band",
                                             "scale": {"domain": list(BANDS), "range": COLORS}}}},
                     {"mark": {"type": "text", "radius": 36, "fontWeight": "bold", "color": "white", "fontSize": 11},
                      "transform": [{"filter": "datum.students > 0"}],
                      "encoding": {"theta": {"field": "students", "type": "quantitative", "stack": True},
                                   "order": {"field": "band", "sort": "ascending"},
                                   "text": {"field": "students", "type": "quantitative"}}}]},
    }


def vega_block(spec: dict) -> str:
    return "```vega-lite\n" + json.dumps(spec, indent=1, ensure_ascii=False) + "\n```"


# ---------- Mermaid builders ----------
def mermaid_pie(code: str, counts: tuple[int, int, int], title: str | None = None, keep_zero: bool = True) -> str:
    n = sum(counts)
    lines = [f'pie showData title {title or f"{code}: students by band (of {n})"}']
    for b, c in zip(BANDS, counts):
        if c or keep_zero:
            lines.append(f'    "{b}" : {c}')
    return "```mermaid\n" + "\n".join(lines) + "\n```"


# ---------- reply shape (what layout.fold writes today) ----------
def shape(chart: str, code: str = "S.ID.B.6", n: int = 23, mastered: int = 18, not_yet: int = 5,
          title_extra: str = "") -> str:
    return (
        f"Class {code} [1] has {mastered} of {n} students mastered and {not_yet} not yet {title_extra}.\n\n"
        f"{chart}\n\n"
        "Lines cited above (every line is under Details and sources):\n\n"
        "| # | Standard | Class avg | Mastered | Notes |\n|---|---|---|---|---|\n"
        f"| [1] | {code} | 78.3% | {mastered} of {n} | nothing new since MP2 |\n\n"
        "You could ask: which questions on this standard were missed most?\n\n"
        "<details>\n<summary>Details and sources (1)</summary>\n\n"
        f"[1] {code}: students by band: {mastered} mastered, 0 near, {not_yet} not yet (of {n})\n\n"
        "Sources: [1] Algebra 1 (3) with Smith0010\n\n</details>"
    )


PLAIN = "Here is the chart you asked for."

HAZARD = ("Hazard `tick` \"quote\" 'single' </details> <script>alert('xss-ran')</script> "
          + "long description " * 12)  # about 200 chars


def hazard_title() -> str:
    return HAZARD[:200]


def _vega_hazard() -> str:
    spec = vega_pie("S.ID.B.6", (18, 0, 5), title=hazard_title())
    spec["data"]["values"][0]["standard"] = hazard_title()
    return vega_block(spec)


def _mermaid_hazard() -> str:
    return mermaid_pie("S.ID.B.6", (18, 0, 5), title=hazard_title())


def _codes(k: int) -> list[str]:
    return ["S.ID.B.6", "A.REI.B.3", "A.REI.3", "F.IF.C.7", "G.CO.B.6", "A.SSE.A.1"][:k]


def _blocks_vega(k: int) -> str:
    return "\n\n".join(vega_block(vega_pie(c, (18, 0, 5))) for c in _codes(k))


def _blocks_mermaid(k: int) -> str:
    return "\n\n".join(mermaid_pie(c, (18, 0, 5)) for c in _codes(k))


# keyword -> builder of the full reply text
CASES: dict[str, Callable[[], str]] = {
    "render-1a": lambda: shape(vega_block(vega_pie("S.ID.B.6", (18, 0, 5)))),
    "render-1b": lambda: shape(mermaid_pie("S.ID.B.6", (18, 0, 5))),
    "render-1c-v3-facet": lambda: PLAIN + "\n\n" + vega_block(vega_facet(_codes(3), (18, 0, 5))),
    "render-1c-v3-blocks": lambda: PLAIN + "\n\n" + _blocks_vega(3),
    "render-1c-v6-facet": lambda: PLAIN + "\n\n" + vega_block(vega_facet(_codes(6), (18, 0, 5))),
    "render-1c-v6-blocks": lambda: PLAIN + "\n\n" + _blocks_vega(6),
    "render-1c-m3": lambda: PLAIN + "\n\n" + _blocks_mermaid(3),
    "render-1c-m6": lambda: PLAIN + "\n\n" + _blocks_mermaid(6),
    # P1d: a zero band and one band with everyone; Mermaid keeps the zero slice (tests whether it is accepted)
    "render-1d-v1": lambda: PLAIN + "\n\n" + vega_block(vega_pie("S.ID.B.6", (18, 0, 5))),
    "render-1d-v2": lambda: PLAIN + "\n\n" + vega_block(vega_pie("S.ID.B.6", (23, 0, 0))),
    "render-1d-m1": lambda: PLAIN + "\n\n" + mermaid_pie("S.ID.B.6", (18, 0, 5), keep_zero=True),
    "render-1d-m2": lambda: PLAIN + "\n\n" + mermaid_pie("S.ID.B.6", (23, 0, 0), keep_zero=True),
    "render-1d-m3": lambda: PLAIN + "\n\n" + mermaid_pie("S.ID.B.6", (18, 0, 5), keep_zero=False),
    # P1e is read off 1a/1b (counts on slices and in the legend); no separate answer.
    "render-1f-v-default": lambda: PLAIN + "\n\n" + vega_block(vega_pie("S.ID.B.6", (18, 0, 5))),
    "render-1f-v-transparent": lambda: PLAIN + "\n\n" + vega_block(vega_pie("S.ID.B.6", (18, 0, 5), "transparent")),
    "render-1f-v-dark": lambda: PLAIN + "\n\n" + vega_block(vega_pie("S.ID.B.6", (18, 0, 5), "dark")),
    "render-1f-m": lambda: PLAIN + "\n\n" + mermaid_pie("S.ID.B.6", (18, 0, 5)),
    "render-1g-v": lambda: shape(vega_block(vega_pie("S.ID.B.6", (18, 0, 5), "transparent"))),
    "render-1g-m": lambda: shape(mermaid_pie("S.ID.B.6", (18, 0, 5))),
    "render-1h-v": lambda: shape(_vega_hazard(), title_extra=HAZARD[:60].replace("<", "")),
    "render-1h-m": lambda: shape(_mermaid_hazard(), title_extra=HAZARD[:60].replace("<", "")),
    "render-1i-v": lambda: shape(vega_block(vega_pie("S.ID.B.6", (18, 0, 5)))),
}
SLOW = {"render-1i-v"}  # P1i: sent in small pieces, slowly


def pick(question: str) -> tuple[str, str]:
    q = question.lower()
    for key in sorted(CASES, key=len, reverse=True):  # longest keyword first
        if key in q:
            return key, CASES[key]()
    return "", "Stub server: send a keyword like render-1a (see charts/scripts/poc_stub_server.py)."


def last_user_text(body: dict) -> str:
    for m in reversed(body.get("messages", [])):
        if m.get("role") == "user":
            c = m.get("content")
            if isinstance(c, list):
                c = " ".join(p.get("text", "") for p in c if isinstance(p, dict))
            return str(c or "")
    return ""


def _sse(cid: str, delta: dict, finish: str | None = None) -> str:
    chunk = {"id": cid, "object": "chat.completion.chunk", "created": int(time.time()), "model": MODEL,
             "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
    return f"data: {json.dumps(chunk)}\n\n"


app = FastAPI()


@app.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok"}


@app.get("/readyz")
async def readyz() -> dict:
    return {"status": "ready", "stub": True}


@app.get("/v1/models")
async def models() -> dict:
    return {"object": "list", "data": [{"id": MODEL, "object": "model", "owned_by": "stub"}]}


@app.post("/v1/chat/completions")
async def completions(request: Request):
    body = await request.json()
    key, text = pick(last_user_text(body))
    print(f"stub: case={key or 'none'} chars={len(text)} stream={bool(body.get('stream'))}", flush=True)
    cid = f"stub-{int(time.time() * 1000)}"
    if not body.get("stream"):
        return JSONResponse({"id": cid, "object": "chat.completion", "created": int(time.time()), "model": MODEL,
                             "choices": [{"index": 0, "message": {"role": "assistant", "content": text},
                                          "finish_reason": "stop"}],
                             "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}})

    async def gen():
        yield _sse(cid, {"role": "assistant", "content": ""})
        if key in SLOW:
            for i in range(0, len(text), 30):
                yield _sse(cid, {"content": text[i:i + 30]})
                await asyncio.sleep(0.15)
        else:
            for i in range(0, len(text), 400):
                yield _sse(cid, {"content": text[i:i + 400]})
        yield _sse(cid, {}, "stop")
        yield "data: [DONE]\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


if __name__ == "__main__":
    uvicorn.run(app, host=os.environ.get("ORCH_HOST", "127.0.0.1"), port=int(os.environ.get("ORCH_PORT", "8000")),
                log_level="warning")
