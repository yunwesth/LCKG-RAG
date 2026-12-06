"""Pie charts of the mastery bands (charts/chart-build-plan.md), written by code, never by the model.

Every number is copied from the fact string evidence.py wrote for the row ("students by band: A mastered, B near, C not
yet (of N)"), never from `roles` (its keys are number strings, so equal counts collide) and never recomputed. The block
is a Vega-Lite spec in a ```vega-lite fence, which Open WebUI draws. Database text (the standard code) is cut to a safe
alphabet first, so it cannot close the fence or add markup. A new chart kind adds one builder to _BUILDERS."""
from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence

from orchestrator.student.models import StudentRow
from orchestrator.student.table import code_of

BANDS = ["Mastered", "Near", "Not yet"]
COLORS = ["#2166ac", "#e0a526", "#c4451c"]   # owner decision 10, 2026-12-06
GREY = "#8a8a8a"                              # readable on light and dark
PER_ROW = 3
TITLE_CHARS = 40
SCHEMA = "https://vega.github.io/schema/vega-lite/v5.json"
_BAND_FACT = re.compile(r"students by band: (\d+) mastered, (\d+) near, (\d+) not yet \(of (\d+)\)")
_UNSAFE = re.compile(r"[^A-Za-z0-9 .()\-]")


def band_counts(row: StudentRow) -> tuple[int, int, int, int] | None:
    """(mastered, near, not yet, n) from the one matching fact of a standard row, or None."""
    hits = [h for h in (_BAND_FACT.fullmatch(f) for f in row.facts) if h]
    if row.kind != "standard" or len(hits) != 1:
        return None
    mastered, near, not_yet, n = (int(x) for x in hits[0].groups())
    return mastered, near, not_yet, n


def _clean(text: str, cap: int = TITLE_CHARS) -> str:
    return " ".join(_UNSAFE.sub("", text).split())[:cap].strip() or "Standard"


def _titles(rows: Sequence[StudentRow]) -> list[str]:
    """One distinct, safe title per row, in order: a repeated title gets " (2)", so two rows are never merged."""
    seen: dict[str, int] = {}
    out = []
    for r in rows:
        title = _clean(code_of(r))
        seen[title] = seen.get(title, 0) + 1
        out.append(title if seen[title] == 1 else f"{_clean(title, TITLE_CHARS - 4)} ({seen[title]})")
    return out


def _values(counts: tuple[int, int, int, int], title: str | None = None) -> list[dict]:
    vals = []
    for name, v in zip(BANDS, counts[:3], strict=True):
        d: dict = {"band": name, "students": v, "label": f"{name}: {v}"}
        if title is not None:
            d["standard"] = title
        vals.append(d)
    return vals


def _one(title: str, counts: tuple[int, int, int, int]) -> dict:
    """One pie. The legend names each band with its count, so a zero band is still listed."""
    vals = _values(counts)
    return {
        "$schema": SCHEMA,
        "title": {"text": title, "color": GREY},
        "background": "transparent",
        "data": {"values": vals},
        "mark": {"type": "arc", "outerRadius": 80},
        "encoding": {
            "theta": {"field": "students", "type": "quantitative", "stack": True},
            "color": {"field": "label", "type": "nominal", "sort": None,
                      "scale": {"domain": [v["label"] for v in vals], "range": COLORS},
                      "legend": {"title": None}},
        },
        "config": {"legend": {"labelColor": GREY}},
    }


def _many(items: list[tuple[str, tuple[int, int, int, int]]]) -> dict:
    """Several pies in one spec, three per row, the student count written inside each slice. `columns` sits at the top
    level (inside "facet" Vega-Lite ignores it); the facet is sorted by the order given, not A-Z."""
    vals = [v for title, c in items for v in _values(c, title)]
    theta = {"field": "students", "type": "quantitative", "stack": True}
    return {
        "$schema": SCHEMA,
        "background": "transparent",
        "data": {"values": vals},
        "facet": {"field": "standard", "type": "nominal", "title": None, "sort": [t for t, _ in items],
                  "header": {"labelFontSize": 13}},
        "columns": PER_ROW,
        "spec": {"layer": [
            {"mark": {"type": "arc", "outerRadius": 70},
             "encoding": {"theta": theta,
                          "color": {"field": "band", "type": "nominal", "sort": BANDS,
                                    "scale": {"domain": BANDS, "range": COLORS}, "legend": {"title": None}}}},
            # a zero band has no slice, so no number there (the table and Details have it)
            {"transform": [{"filter": "datum.students !== 0"}],
             "mark": {"type": "text", "radius": 42, "color": "white", "fontWeight": "bold"},
             "encoding": {"theta": theta, "text": {"field": "students", "type": "quantitative"}}},
        ]},
        "config": {"header": {"labelColor": GREY}, "legend": {"labelColor": GREY}},
    }


def _pies(rows: Sequence[StudentRow]) -> dict | None:
    readable = [(r, c) for r in rows if (c := band_counts(r)) is not None]
    if not readable:
        return None
    titles = _titles([r for r, _ in readable])
    items = [(t, c) for t, (_, c) in zip(titles, readable, strict=True)]
    return _one(*items[0]) if len(items) == 1 else _many(items)


_BUILDERS: dict[str, Callable[[Sequence[StudentRow]], dict | None]] = {"pie": _pies}


def pie_block(rows: Sequence[StudentRow]) -> str | None:
    """The fenced Vega-Lite block for these standard rows (in the order given), or None when no row has a readable fact."""
    spec = _BUILDERS["pie"](rows)
    return None if spec is None else "```vega-lite\n" + json.dumps(spec, separators=(",", ":")) + "\n```"
