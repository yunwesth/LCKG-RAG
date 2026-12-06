"""Pie chart builder (charts/chart-build-plan.md T2): numbers come only from the code-written fact string
"students by band: ..." of a standard row, never from `roles`; the block cannot be broken by database text."""
import json
import re

import pytest

from orchestrator.student import chart
from orchestrator.student.models import StudentRow
from orchestrator.student.table import code_of


def std(ref, code, m, n, ny, desc="Some description", roles=None):
    total = m + n + ny
    return StudentRow(
        ref=ref, kind="standard", cite_id=f"section:1/std:{code}", title=f"{code} — {desc}",
        facts=["class average score 78.3% (near)", f"{total} students",
               f"students by band: {m} mastered, {n} near, {ny} not yet (of {total})"],
        roles=roles or {})


def spec_of(block: str) -> dict:
    m = re.fullmatch(r"```vega-lite\n(.*)\n```", block, re.DOTALL)
    assert m, block
    return json.loads(m.group(1))


def test_counts_come_from_the_fact_string():
    assert chart.band_counts(std(2, "S.ID.B.6", 18, 0, 5)) == (18, 0, 5, 23)


def test_counts_ignore_roles():
    # roles keys are number strings, so equal counts collide: a wrong roles must not change the chart
    row = std(2, "A.B.C", 7, 7, 7, roles={"7": ["band_count:mastered"], "99": ["band_count:near"]})
    assert chart.band_counts(row) == (7, 7, 7, 21)


@pytest.mark.parametrize("facts", [
    [], ["students by band: 1 mastered, 2 near (of 3)"],
    ["students by band: 1 mastered, 1 near, 1 not yet (of 3)", "students by band: 1 mastered, 1 near, 1 not yet (of 3)"],
    ["students by band: a mastered, 1 near, 1 not yet (of 3)"],
])
def test_unreadable_fact_gives_none(facts):
    row = std(2, "A.B.C", 1, 1, 1).model_copy(update={"facts": facts})
    assert chart.band_counts(row) is None
    assert chart.pie_block([row]) is None


def test_one_row_gives_one_pie_with_counts_in_the_legend():
    spec = spec_of(chart.pie_block([std(2, "S.ID.B.6", 18, 0, 5)]))
    assert spec["title"]["text"] == "S.ID.B.6"
    vals = spec["data"]["values"]
    assert [(v["band"], v["students"]) for v in vals] == [("Mastered", 18), ("Near", 0), ("Not yet", 5)]
    assert [v["label"] for v in vals] == ["Mastered: 18", "Near: 0", "Not yet: 5"]  # a zero band stays in the legend
    assert spec["encoding"]["color"]["scale"]["range"] == ["#2166ac", "#e0a526", "#c4451c"]
    assert spec["background"] == "transparent"


def test_sum_of_values_equals_n():
    spec = spec_of(chart.pie_block([std(2, "X.1", 10, 9, 5)]))
    assert sum(v["students"] for v in spec["data"]["values"]) == 24


def test_several_rows_make_one_faceted_spec_three_per_row_in_the_order_given():
    rows = [std(i + 2, f"S.{i}", 10, 5, i) for i in range(7)]
    spec = spec_of(chart.pie_block(rows))
    assert spec["columns"] == 3
    titles = [f"S.{i}" for i in range(7)]
    assert spec["facet"]["sort"] == titles          # the facet would sort A-Z by itself
    assert list(dict.fromkeys(v["standard"] for v in spec["data"]["values"])) == titles
    assert len(spec["data"]["values"]) == 21


def test_earlier_code_is_marked_in_the_title():
    row = std(3, "A.REI.3 (earlier code)", 17, 7, 0)
    assert code_of(row) == "A.REI.3 (earlier code)"
    assert spec_of(chart.pie_block([row]))["title"]["text"] == "A.REI.3 (earlier code)"


def test_unreadable_rows_are_skipped_and_the_rest_drawn():
    bad = std(3, "B.1", 1, 1, 1).model_copy(update={"facts": ["nothing"]})
    spec = spec_of(chart.pie_block([std(2, "A.1", 5, 5, 5), bad]))
    assert spec["title"]["text"] == "A.1"          # one readable row: a single pie


def test_duplicate_titles_stay_two_pies():
    rows = [std(2, "A.1", 5, 5, 5), std(3, "A.1", 6, 6, 6)]
    spec = spec_of(chart.pie_block(rows))
    assert len({v["standard"] for v in spec["data"]["values"]}) == 2


def test_no_rows_gives_none():
    assert chart.pie_block([]) is None


@pytest.mark.parametrize("code", ["```", "<script>alert(1)</script>", "</details>", "A" * 200, 'a"b\\c', "x\ny"])
def test_hostile_titles_cannot_break_the_block(code):
    block = chart.pie_block([std(2, code, 5, 5, 5), std(3, "B.1", 5, 5, 5)])
    assert block.count("```") == 2                  # opening and closing fence only
    assert block.startswith("```vega-lite\n") and block.endswith("\n```")
    assert "<" not in block and ">" not in block
    for v in spec_of(block)["data"]["values"]:
        assert len(v["standard"]) <= 40
        assert re.fullmatch(r"[A-Za-z0-9 .()\-]*", v["standard"])
