"""Keyword detector for "draw me a chart" requests (charts/chart-build-plan.md, owner decision 4).

classify(text) -> "pie" | "other_chart" | "none". It looks for a request to DRAW (a draw verb close to a chart noun,
or "as a pie", or a sentence that starts with "pie chart"), not for the chart words alone: "scatter plot", "line",
"pie" in a fraction sentence are curriculum topics. Measured in charts/POC3-result.md; the sentence sets are kept as
tests/fixtures/chart_request_sets.json. Pure code: no model call, no state, never raises.
"""
from __future__ import annotations

import re

VERB = r"(?:show|draw|make|create|give|generate|display|plot|visuali[sz]e|build|produce|see|chart|graph|put|turn|get)"
ART = r"(?:(?:me|us)\s+)?(?:(?:a|an|the|this|that|these|those|one|some|my|our)\s+)?"
GAP = r"(?:\s+[\w'.()-]+){0,3}?"          # at most 3 words between the verb and the chart noun

PIE_NOUN = r"(?:pie|pies|pie\s*(?:chart|graph|diagram|plot)s?)"
OTHER_NOUN = (r"(?:bar\s*(?:chart|graph|plot)s?|column\s*(?:chart|graph)s?|line\s*(?:chart|graph)s?|histograms?|"
              r"scatter\s*(?:plot|chart|graph)s?|donut\s*chart|doughnut\s*chart|area\s*chart|heat\s*map|trend\s*line|"
              r"charts?|graphs?|plots?|visuali[sz]ations?)")

# each pattern is one way of asking for a drawing; the first group is for pies
_PIE = [
    re.compile(rf"\b{VERB}\b{GAP}\s+{ART}{PIE_NOUN}\b"),
    re.compile(r"^\W*(?:a |the |one )?pie\s*(?:chart|graph|diagram)\b"),            # "Pie chart for Algebra 1 ..."
    re.compile(r"\b(?:as|in)\s+(?:a\s+|one\s+|the\s+)?pie(?:\s*(?:chart|graph|diagram))?\b(?!\s+model)"),
    re.compile(r"\bpie\s*(?:chart|graph)s?\s+(?:of|for|showing|with|please)\b"),
    re.compile(r"\b(?:i|we)\s+(?:want|need|would like|'d like|wish)\b.{0,20}\bpie\s*(?:chart|graph)"),
    re.compile(r"\b(?:can|could|would)\s+(?:you|i|we)\b.{0,25}\bpie\s*(?:chart|graph)"),
    re.compile(r"\bpie\s*(?:chart|graph)\s*(?:please|pls)\b"),
    re.compile(rf"\b{VERB}\b.{{0,45}}\binto\s+(?:a\s+|one\s+)?pie\b"),            # "make their bands into a pie chart"
]
# charts v1 does not draw (bar, line ...): detected so the answer can say so instead of ignoring the request
_OTHER = [
    re.compile(rf"\b{VERB}\b{GAP}\s+{ART}{OTHER_NOUN}\b"),
    re.compile(r"^\W*(?:a |the |one )?(?:bar|line|column|area)\s*(?:chart|graph|plot)\b"),
    re.compile(r"\b(?:as|in)\s+(?:a\s+|an\s+|the\s+)?(?:bar|line|column|area)\s*(?:chart|graph|plot)?\b(?!\s+model)"),
    re.compile(r"\b(?:graph|chart|plot)\s+(?:this|that|it|them|these|those)\b"),
    re.compile(r"\b(?:plot|graph|chart)\s+the\s+(?:trend|progress|scores?|growth|change|results?|data|bands?)\b"),
    re.compile(r"\b(?:i|we)\s+(?:want|need|would like|'d like)\b.{0,20}\b(?:bar|line)\s*(?:chart|graph)"),
    re.compile(r"\b(?:can|could|would)\s+(?:you|i|we)\b.{0,25}\b(?:bar|line)\s*(?:chart|graph)"),
]


# the one pattern list per kind that still counts inside a question or "how to" sentence: it names the picture wanted
# ("... as a pie chart", "... in a pie chart"), not an act of drawing that someone is asking about
_REPRESENTATION_PIE = (_PIE[2], _PIE[1])
_REPRESENTATION_OTHER = (_OTHER[2], _OTHER[1])

# "which standards ask students to draw a pie chart?" describes what students do, it is not a request to us
# (a third person doing the drawing: "students to draw", "before they make", "kids can plot")
_STUDENT_TASK = re.compile(
    rf"\b(?:students?|learners?|kids|children|pupils|they|he|she)\s+(?:\w+\s+)?(?:to\s+|can\s+|will\s+|should\s+)?{VERB}\b")
# a question about the world or a how-to is not a request to draw; "can you ..." and "could you ..." are requests
_NOT_A_REQUEST = re.compile(
    r"^\W*(?:how|what|why|which|where|when|who|whose|do|does|did|is|are|was|were|should|explain|describe|tell me how)\b"
    r"|\bhow\s+(?:to|do|does|can|should|would)\b")


def _sentence(text: str) -> str:
    t = " ".join(text.lower().split())
    if _STUDENT_TASK.search(t):
        return "none"
    frame = bool(_NOT_A_REQUEST.search(t))
    if frame:
        pie, other = _REPRESENTATION_PIE, _REPRESENTATION_OTHER
    else:
        pie, other = _PIE, _OTHER
    if any(p.search(t) for p in pie):
        return "pie"
    if any(p.search(t) for p in other):
        return "other_chart"
    return "none"


def classify(text: str) -> str:
    """Judge each sentence alone (so "How is it doing? Show a pie chart." works); pie beats other charts."""
    # split after . ? ! ; and a space: standard codes such as S.ID.B.6 have no space after their dots
    verdicts = {_sentence(part) for part in re.split(r"(?<=[.?!;])\s+", text) if part.strip()}
    return "pie" if "pie" in verdicts else "other_chart" if "other_chart" in verdicts else "none"
