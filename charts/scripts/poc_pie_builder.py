"""POC P2 helper (charts/chart-poc-plan.md): build a Vega-Lite pie spec from a standard row's fact string.

The numbers come only from the code-written fact `students by band: A mastered, B near, C not yet (of N)`,
never from `roles` (its keys are number strings, so equal counts collide). POC code, not product code.
"""
from __future__ import annotations

import json
import re

BAND_FACT = re.compile(r"students by band: (\d+) mastered, (\d+) near, (\d+) not yet \(of (\d+)\)")
COLORS = ["#2166ac", "#e0a526", "#c4451c"]
BANDS = ["Mastered", "Near", "Not yet"]
BAD = re.compile(r"[<>`\[\]{}\"\\]")
SCHEMA = "https://vega.github.io/schema/vega-lite/v5.json"


def parse_counts(facts: list[str]) -> tuple[int, int, int, int] | None:
    """(mastered, near, not_yet, n) from the one matching fact, or None."""
    hits = [h for h in (BAND_FACT.fullmatch(f) for f in facts) if h]
    if len(hits) != 1:
        return None
    return tuple(int(x) for x in hits[0].groups())  # type: ignore[return-value]


def clean(text: str, cap: int = 40) -> str:
    return BAD.sub("", text)[:cap].strip()


def _values(counts: tuple[int, int, int, int], code: str | None = None) -> list[dict]:
    out = []
    for name, v in zip(BANDS, counts[:3]):
        d = {"band": name, "students": v, "label": f"{name}: {v}"}
        if code is not None:
            d["standard"] = code
        out.append(d)
    return out


def pie_spec(code: str, counts: tuple[int, int, int, int]) -> dict:
    """One pie. The color domain is the three labels, so a zero band still shows in the legend."""
    vals = _values(counts)
    # transparent background + grey text so the pie reads in light and dark mode (P1 finding)
    return {
        "$schema": SCHEMA,
        "title": {"text": clean(code), "color": "#8a8a8a"},
        "background": "transparent",
        "data": {"values": vals},
        "mark": {"type": "arc", "outerRadius": 80},
        "encoding": {
            "theta": {"field": "students", "type": "quantitative", "stack": True},
            "color": {"field": "label", "type": "nominal", "sort": None,
                      "scale": {"domain": [v["label"] for v in vals], "range": COLORS},
                      "legend": {"title": None}},
        },
        "config": {"legend": {"labelColor": "#8a8a8a"}},
    }


def facet_spec(items: list[tuple[str, tuple[int, int, int, int]]]) -> dict:
    """Several pies in one spec, 3 per row, with the student count written inside each slice (no hover needed).
    `columns` is a top-level property of the spec (inside "facet" Vega-Lite ignores it: P6 first run drew 6 in one row)."""
    # one data table with a "standard" column; the facet draws one pie per standard
    vals = [v for code, c in items for v in _values(c, clean(code))]
    theta = {"field": "students", "type": "quantitative", "stack": True}
    return {
        "$schema": SCHEMA,
        "background": "transparent",
        "data": {"values": vals},
        "facet": {"field": "standard", "type": "nominal", "title": None, "header": {"labelFontSize": 13}},
        "columns": 3,
        "spec": {
            "layer": [
                {"mark": {"type": "arc", "outerRadius": 70},
                 "encoding": {"theta": theta,
                              "color": {"field": "band", "type": "nominal", "sort": BANDS,
                                        "scale": {"domain": BANDS, "range": COLORS}, "legend": {"title": None}}}},
                # the count inside the slice; a zero band has no slice, so no number (the table and Details have it)
                {"transform": [{"filter": "datum.students > 0"}],
                 "mark": {"type": "text", "radius": 42, "color": "white", "fontWeight": "bold"},
                 "encoding": {"theta": theta, "text": {"field": "students", "type": "quantitative"}}},
            ]
        },
        "config": {"header": {"labelColor": "#8a8a8a"}, "legend": {"labelColor": "#8a8a8a"}},
    }


def block(spec: dict) -> str:
    return "```vega-lite\n" + json.dumps(spec, separators=(",", ":")) + "\n```"
