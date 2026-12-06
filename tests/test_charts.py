"""charts.attach and strip_blocks (charts/chart-build-plan.md T3, T4), end to end with the fakes of test_student_path.
Flag off must leave every answer byte for byte as it was."""
import json
import re

import pytest
from test_student_path import SUMMARY_Q, SUMMARY_U, FakeChat, FakeData, NoKG

from common.errors import ConfigError
from orchestrator import charts, messages
from orchestrator.graph import Pipeline
from orchestrator.state import Status
from orchestrator.student.models import StudentRules

PIE_Q = "Show a pie chart of how Algebra 1 (3) with Smith0010 is doing."
CITES_ONLY_CLASS = "Algebra 1 (3) with Smith0010 has 3 students and is tracking 3 standards as of 2027-02-12 [1]."
THREE_CITED = ("Algebra 1 (3) with Smith0010 has 3 students and is tracking 3 standards [1]. S.ID.B.6 has 2 mastered, "
               "0 near, 1 not yet [2]. A.REI.B.3 has 3 mastered [3]. A.REI.3 has 3 mastered [4].")
BLOCK = re.compile(r"```vega-lite\n(.*?)\n```", re.DOTALL)


def run(question, understanding=None, answer=None, *, charts_on=True, fold=True, data=None, **kw):
    chat = FakeChat(understanding or SUMMARY_U, **({"answer": answer} if answer else {}))
    pipe = Pipeline(chat, NoKG(), student=data or FakeData(), student_rules=StudentRules(min_class_size=3),
                    fold_details=fold, charts_enabled=charts_on, **kw)
    return pipe.run([{"role": "user", "content": question}])


def specs(reply):
    return [json.loads(m) for m in BLOCK.findall(reply)]


# --- flag off / nothing asked: not one character changes -----------------------------------------------------
def test_flag_off_the_answer_is_unchanged_even_for_a_pie_request():
    off = run(PIE_Q, charts_on=False)
    plain = run(PIE_Q, charts_on=False)
    assert off.reply == plain.reply and "vega-lite" not in off.reply and messages.CHART_ONLY_CLASS not in off.reply


def test_flag_on_without_a_chart_request_changes_nothing():
    assert run(SUMMARY_Q).reply == run(SUMMARY_Q, charts_on=False).reply


def test_flag_on_with_a_chart_the_rest_of_the_answer_is_the_same():
    on, off = run(PIE_Q), run(PIE_Q, charts_on=False)
    without = BLOCK.sub("", on.reply).replace(f"{messages.CHART_CAPTION}\n\n\n\n", "")
    assert without == off.reply


# --- a class answer with a pie request ---------------------------------------------------------------------
def test_one_cited_standard_gives_one_pie_between_summary_and_table():
    s = run(PIE_Q)
    assert s.status is Status.ANSWERED, s.verify_reason
    [spec] = specs(s.reply)
    assert spec["title"]["text"] == "S.ID.B.6"
    assert [v["students"] for v in spec["data"]["values"]] == [2, 0, 1]
    r = s.reply
    summary = r.index("Algebra 1 (3) is weakest")
    assert summary < r.index(messages.CHART_CAPTION) < r.index("```vega-lite") < r.index("Lines cited above") \
        < r.index("<details>")


def test_pie_numbers_equal_the_fact_string_of_the_row():
    s = run(PIE_Q, answer=THREE_CITED)
    assert s.status is Status.ANSWERED, s.verify_reason
    for row in (r for r in s.analytics.rows if r.kind == "standard"):
        fact = next(f for f in row.facts if f.startswith("students by band"))
        m, n, y, total = (int(x) for x in re.findall(r"\d+", fact))
        spec = next(sp for sp in specs(s.reply) if row.title.split(" — ")[0] in
                    {v.get("standard") for v in sp["data"]["values"]})
        mine = [v["students"] for v in spec["data"]["values"] if v["standard"] == row.title.split(" — ")[0]]
        assert mine == [m, n, y] and sum(mine) == total


def test_no_standard_cited_gives_a_note_and_no_chart():
    # owner decision 2026-12-06: the chart must match the table, so nothing is drawn when the summary cites no standard
    s = run(PIE_Q, answer=CITES_ONLY_CLASS)
    assert s.status is Status.ANSWERED, s.verify_reason
    assert "vega-lite" not in s.reply and messages.CHART_NO_CITED_STANDARD in s.reply


def test_a_named_standard_draws_only_that_standard():
    s = run(PIE_Q + " For A.REI.B.3.", {**SUMMARY_U, "code": "A.REI.B.3"})
    [spec] = specs(s.reply)
    assert spec["title"]["text"] == "A.REI.B.3"


def test_a_named_standard_the_class_does_not_have_gets_no_chart_and_a_note():
    s = run(PIE_Q, {**SUMMARY_U, "code": "X.YZ.Q.1"})
    assert s.status is Status.ANSWERED and "vega-lite" not in s.reply
    assert messages.chart_no_standard("X.YZ.Q.1") in s.reply
    assert s.reply.index(messages.chart_no_standard("X.YZ.Q.1")) < s.reply.index("Algebra 1 (3) is weakest")


def test_a_hostile_named_standard_is_not_echoed():
    s = run(PIE_Q, {**SUMMARY_U, "code": "<script>x</script>"})
    assert "<script>" not in s.reply.split("<details>")[0]


def test_more_pies_than_the_cap_draw_the_first_ones_and_say_so():
    s = run(PIE_Q, answer=THREE_CITED, chart_max_pies=2)
    [spec] = specs(s.reply)
    assert len(spec["facet"]["sort"]) == 2 and messages.CHART_CAPPED.format(n=2) in s.reply


def test_unreadable_facts_say_the_chart_could_not_be_drawn(monkeypatch):
    monkeypatch.setattr(charts, "pie_block", lambda rows: None)
    s = run(PIE_Q)
    assert "vega-lite" not in s.reply and messages.CHART_FAILED in s.reply


# --- not a class answer ----------------------------------------------------------------------------------
def test_other_chart_kinds_get_the_only_pies_note():
    s = run("Show a bar chart of how Algebra 1 (3) with Smith0010 is doing.")
    assert s.status is Status.ANSWERED and "vega-lite" not in s.reply and messages.CHART_ONLY_PIES in s.reply


def test_student_answer_gets_the_class_only_note():
    u = {"intent": "student_progress", "student": "Jane0003 Doe0003"}
    s = run("Show a pie chart of how Jane0003 Doe0003 is doing.", u,
            answer="Jane0003 Doe0003 is at 91.7% on A.CED.A.1 [1][2], up from 85.7% [2].")
    assert s.status is Status.ANSWERED and "vega-lite" not in s.reply and messages.CHART_ONLY_CLASS in s.reply


def test_a_question_that_asks_which_class_gets_the_note_at_the_end():
    s = run("Show a pie chart of how my class is doing.", {"intent": "section_summary"})
    assert s.status is Status.CLARIFY and s.reply.endswith(messages.CHART_ONLY_CLASS)


def test_a_named_class_that_fails_does_not_get_the_class_only_note():
    # the teacher DID name a class: telling them to name one would be wrong
    s = run("Show a pie chart of Studio Art.", {"intent": "section_summary", "section": "Studio Art"})
    assert s.status is Status.NOT_FOUND and messages.CHART_ONLY_CLASS not in s.reply


def test_small_class_gets_no_numbers_and_no_chart():
    pipe = Pipeline(FakeChat(SUMMARY_U), NoKG(), student=FakeData(), student_rules=StudentRules(min_class_size=5),
                    fold_details=True, charts_enabled=True)
    s = pipe.run([{"role": "user", "content": PIE_Q}])
    assert "vega-lite" not in s.reply and "students by band" not in s.reply


# --- safety ----------------------------------------------------------------------------------------------
def test_an_attach_failure_still_sends_the_answer(monkeypatch):
    def boom(state, max_pies):
        raise RuntimeError("x")
    monkeypatch.setattr(charts, "attach", boom)
    s = run(PIE_Q)
    assert s.status is Status.ANSWERED and "Algebra 1 (3) is weakest" in s.reply and "vega-lite" not in s.reply


def test_charts_need_the_fold():
    with pytest.raises(ConfigError):
        Pipeline(FakeChat(SUMMARY_U), NoKG(), student=FakeData(), fold_details=False, charts_enabled=True)


# --- strip_blocks (T4) -----------------------------------------------------------------------------------
def fenced(body="{}"):
    return f"{messages.CHART_CAPTION}\n\n```vega-lite\n{body}\n```"


def test_strip_blocks_removes_the_chart_and_its_caption():
    text = f"Summary.\n\n{fenced()}\n\nTable."
    assert charts.strip_blocks(text) == "Summary.\n\nTable."


def test_strip_blocks_leaves_text_without_a_chart_untouched():
    for text in ["", "plain", "```python\nx\n```", "a ```vega-lite"]:
        assert charts.strip_blocks(text) == text


def test_strip_blocks_removes_several():
    assert charts.strip_blocks(f"a\n\n{fenced()}\n\nb\n\n{fenced('{1}')}\n\nc") == "a\n\nb\n\nc"


def test_unclosed_block_is_left_and_fast():
    import time
    text = "```vega-lite\n" * 5000
    start = time.perf_counter()
    assert charts.strip_blocks(text) == text
    assert time.perf_counter() - start < 0.2


def test_many_closed_blocks_are_fast():
    import time
    text = "x\n\n" + ("```vega-lite\n{}\n```\n\n" * 5000)
    start = time.perf_counter()
    assert "vega-lite" not in charts.strip_blocks(text)
    assert time.perf_counter() - start < 0.5


# --- review round 1 -------------------------------------------------------------------------------------------
def test_standards_questions_never_get_a_chart_note():
    # "graph" and "chart" words are normal in standards questions: the KG path is left alone
    from orchestrator.state import Intent, State, Understanding
    for q in ["Show me the graph of prerequisites for 8.EE.C.8", "Show me lessons on bar graphs",
              "Show a pie chart of fractions standards"]:
        s = State(messages=[{"role": "user", "content": q}], status=Status.ANSWERED, reply="Answer [1].",
                  understanding=Understanding(intent=Intent.PREREQUISITES, code="8.EE.C.8"))
        assert charts.attach(s, 9) is s


def test_a_clarify_on_the_standards_path_gets_no_note_either():
    from orchestrator.state import Intent, State, Understanding
    s = State(messages=[{"role": "user", "content": "Show a pie chart of 8.EE.C.8"}], status=Status.CLARIFY,
              reply="Which set?", understanding=Understanding(intent=Intent.PREREQUISITES))
    assert charts.attach(s, 9) is s


def test_a_named_earlier_code_standard_is_drawn():
    s = run(PIE_Q, {**SUMMARY_U, "code": "A.REI.3"})
    titles = [sp.get("title", {}).get("text") for sp in specs(s.reply)]
    codes = [r.title.split(" — ")[0] for r in s.analytics.rows if r.kind == "standard"]
    if "A.REI.3 (earlier code)" in codes:
        assert titles == ["A.REI.3 (earlier code)"]
    else:
        assert titles == ["A.REI.3"]


def test_the_cap_counts_pies_that_can_be_drawn():
    s = run(PIE_Q, answer=THREE_CITED)
    assert s.status is Status.ANSWERED, s.verify_reason
    a = s.analytics
    broken = a.model_copy(update={"rows": [r.model_copy(update={"facts": ["x"]}) if r.ref == 2 else r for r in a.rows]})
    base = s.model_copy(update={"analytics": broken})
    parts = s.reply_parts.model_copy(update={"chart": None})
    two = charts.attach(base.model_copy(update={"reply_parts": parts}), 2).reply_parts.chart
    assert len(specs(two)[0]["facet"]["sort"]) == 2 and "first" not in two      # 2 drawable, cap 2: nothing left out
    one = charts.attach(base.model_copy(update={"reply_parts": parts}), 1).reply_parts.chart
    assert messages.CHART_CAPPED.format(n=1) in one


def test_two_adjacent_blocks_are_both_removed():
    assert charts.strip_blocks(f"a\n\n{fenced()}\n{fenced('{1}')}\n\nb") == "a\n\nb"
