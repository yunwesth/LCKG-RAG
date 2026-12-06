"""Chart request detector (charts/chart-build-plan.md T1). The sentence sets are the ones measured in POC P3
(tests/fixtures/chart_request_sets.json): pie requests, requests for other charts, and sentences that must stay
untouched (eval set, C1 questions, curriculum sentences with chart words)."""
import json
import time
from pathlib import Path

import pytest

from orchestrator.chart_request import classify

SETS = json.loads((Path(__file__).parent / "fixtures" / "chart_request_sets.json").read_text())


@pytest.mark.parametrize("text", SETS["pie"])
def test_pie_requests_are_pie(text):
    assert classify(text) == "pie"


@pytest.mark.parametrize("text", SETS["other_chart"])
def test_other_chart_requests_are_other_chart(text):
    assert classify(text) == "other_chart"


@pytest.mark.parametrize("text", SETS["none"])
def test_everything_else_is_none(text):
    assert classify(text) == "none"


def test_pie_beats_other_chart_in_one_message():
    assert classify("Show a bar chart. Also show a pie chart for Algebra 1 (3).") == "pie"


def test_empty_text_is_none():
    assert classify("") == "none"


def test_long_input_is_fast():
    text = ("How is Algebra 1 (3) doing? " * 800)[:20_000]
    start = time.perf_counter()
    assert classify(text) == "none"
    assert time.perf_counter() - start < 0.05


def test_long_input_with_a_request_is_fast():
    text = ("show " * 3000) + "a pie chart" + (" word" * 1000)
    start = time.perf_counter()
    classify(text[:20_000])
    assert time.perf_counter() - start < 0.05
