"""Answer layout "summary + one fold" (branding/answer-fold-plan.md): visible summary and next-question line, every
code-written note, table, further-back list and source inside one collapsed <details> block. Verify is unchanged."""
from __future__ import annotations

import re

from test_student_claims import BAD, GOOD, build
from test_student_claims import verify as student_verify

from kg_tools.tools import NodeSummary
from orchestrator import layout, messages
from orchestrator.audit import strip_audit
from orchestrator.progress import strip_reasoning
from orchestrator.state import Evidence, ReplyParts, State, Status
from orchestrator.verify import verify

Q = [{"role": "user", "content": "q"}]


def kg_state(preamble=None, appendix=None, draft="Fraction Multiplication needs equal groups first [1][2].", truncated=False):
    nodes = [NodeSummary(id="a", label="StandardsFrameworkItem", code="5.NF.B.4", name="Multiply fractions <by> whole"),
             NodeSummary(id="b", label="StandardsFrameworkItem", code="4.NF.B.3", name="Equal groups")]
    ev = [Evidence(ref=1, node=nodes[0]), Evidence(ref=2, node=nodes[1], distance=1)]
    s = State(messages=Q, draft=draft, evidence=ev, preamble=preamble, appendix=appendix, truncated=truncated)
    return s.model_copy(update=verify(s))


FOLD = re.compile(r"\n\n<details>\n<summary>Details and sources \((\d+)\)</summary>\n\n(.*)\n\n</details>\Z", re.DOTALL)


# --- Verify hands over the pieces; the reply it builds is unchanged -------------------------------------------
def test_kg_verify_returns_pieces_of_the_same_reply():
    s = kg_state(preamble=messages.aligned_note(1, 2), appendix="Further back:\n- x [2]", truncated=True)
    p = s.reply_parts
    assert p is not None and p.n_sources == 2 and p.summary == s.draft
    assert p.lead[0] == messages.aligned_note(1, 2) and "Results were truncated" in p.lead[1]  # both stay visible
    for piece in [*p.lead, p.summary, *p.details, p.sources]:
        assert piece in s.reply
    assert s.reply.endswith(p.sources)


def test_student_verify_returns_pieces_for_a_pass_and_for_a_fallback():
    for label, draft in [GOOD[0], BAD[0][:2]]:
        out = student_verify(label, draft)
        p = out["reply_parts"]
        assert p.n_sources == len(out["citations"])
        for piece in [*p.lead, p.summary, *p.details, p.sources]:
            assert piece in out["reply"]


def test_refusals_carry_no_pieces():
    s = State(messages=Q, draft="no citation here at all, none", evidence=[])
    assert verify(s).get("reply_parts") is None


# --- the fold -------------------------------------------------------------------------------------------------
def test_flag_off_or_no_pieces_leaves_the_state_alone():
    s = kg_state()
    assert layout.fold(s.model_copy(update={"reply_parts": None})).reply == s.reply
    refused = State(messages=Q, status=Status.REFUSED, reply="x", reply_parts=s.reply_parts)
    assert layout.fold(refused).reply == "x"


def test_kg_answer_shows_note_summary_and_next_line_then_one_fold():
    ask = messages.go_further("4.NF.B.3", lesson=False)
    s = layout.fold(kg_state(preamble=messages.aligned_note(1, 2), appendix=f"Further back:\n- x [2]\n{ask}"))
    visible, m = s.reply.split("\n\n<details>")[0], FOLD.search(s.reply)
    assert m and m.group(1) == "2"
    assert visible == f"{messages.aligned_note(1, 2)}\n\n{s.draft}\n\n{ask}"
    assert "Further back:\n- x [2]" in m.group(2) and "Sources:" in m.group(2) and ask not in m.group(2)


def test_data_text_inside_the_fold_cannot_close_it():
    s = layout.fold(kg_state())
    inside = FOLD.search(s.reply).group(2)
    assert "<by>" not in inside and "&lt;by&gt;" in inside
    assert s.reply.count("</details>") == 1


def test_student_answer_folds_notes_and_table_and_keeps_privacy_notes_visible():
    out = student_verify(*GOOD[0])
    a = build(GOOD[0][0])
    privacy = "2 standards with fewer than 5 scored students are not shown."
    p = out["reply_parts"].model_copy(update={"lead": [f"Note: {privacy}"]})
    s = layout.fold(State(messages=Q, status=Status.ANSWERED, reply=out["reply"], reply_parts=p, analytics=a))
    visible, inside = s.reply.split("\n\n<details>")[0], FOLD.search(s.reply).group(2)
    assert visible.startswith(f"Note: {privacy}") and GOOD[0][1] in visible
    assert visible.endswith("You could ask: What should I reteach in Algebra 1 (3) with Smith0010?")
    assert "Details from the student data:" in inside and "Bands:" in inside
    assert "Details from the student data:" not in visible


def test_privacy_notes_are_led_by_verify_and_others_folded():
    from orchestrator.student import evidence as ev
    assert ev.is_privacy_note("2 standards with fewer than 5 scored students are not shown.")
    assert ev.is_privacy_note("Questions answered by fewer than 5 students are not shown.")
    assert not ev.is_privacy_note("18 more standards not shown.")
    assert not ev.is_privacy_note("little evidence: fewer than 3 questions")


def test_history_cleaners_leave_the_fold_whole():
    s = layout.fold(kg_state())
    audit = "\n\n<details>\n<summary>Audit log</summary>\n\nx\n\n</details>"
    assert strip_audit(s.reply + audit) == s.reply
    assert strip_reasoning(s.reply) == s.reply


def test_reply_parts_field_exists_on_state():
    assert "reply_parts" in State.model_fields and ReplyParts.model_fields["n_sources"]


# --- Pipeline: the fold is applied before turn memory stores the reply -------------------------------------------
def _pipe(fold: bool):
    from test_followup import CFG, Chat, Tools

    from common.memory import InMemoryTurnMemory
    from orchestrator.graph import Pipeline
    return Pipeline(Chat(followup={"action": "explain", "ref": 2}), Tools(), fold_details=fold,
                    memory=InMemoryTurnMemory(max_entries=50, ttl_s=600), memory_settings=CFG)


def test_a_folded_answer_still_finds_its_memory_for_a_followup():
    from test_followup import Q1
    pipe = _pipe(fold=True)
    s1 = pipe.run([{"role": "user", "content": Q1}])
    assert s1.status is Status.ANSWERED and FOLD.search(s1.reply), s1.reply
    out = pipe.run([{"role": "user", "content": Q1}, {"role": "assistant", "content": s1.reply},
                    {"role": "user", "content": "What is [2]?"}])
    assert out.status is Status.ANSWERED and out.steps[0]["node"] == "followup_understand"


def test_pipeline_without_the_flag_answers_exactly_as_before():
    from test_followup import Q1
    s = _pipe(fold=False).run([{"role": "user", "content": Q1}])
    assert "<details>" not in s.reply and "Sources:" in s.reply


def test_next_line_is_found_even_when_the_truncation_note_follows_the_appendix():
    ask = messages.go_further("4.NF.B.3", lesson=False)
    s = layout.fold(kg_state(appendix=f"Further back:\n- x [2]\n\n{ask}", truncated=True))
    visible, inside = s.reply.split("\n\n<details>")[0], FOLD.search(s.reply).group(2)
    assert visible.endswith(ask) and ask not in inside
    assert "Further back:\n- x [2]\n\n" in inside and "Results were truncated" in visible


# --- review fixes (rag-pipeline-reviewer, 2026-12-05) ---------------------------------------------------------------
def test_memory_key_ignores_what_the_client_does_to_the_fold():
    from orchestrator.turn_memory import read_key, write_key
    s = layout.fold(kg_state())
    q = [{"role": "user", "content": "q"}]
    key = write_key(q, s.reply)
    visible = s.reply.split("\n\n<details>")[0]
    for echoed in (s.reply, visible, s.reply.replace("&lt;", "<").replace("&gt;", ">"),
                   visible + "\n\n<details><summary>Details and sources (2)</summary>changed</details>"):
        assert read_key([*q, {"role": "assistant", "content": echoed}, {"role": "user", "content": "What is [2]?"}]) == key
    assert read_key([*q, {"role": "assistant", "content": "something else"}, {"role": "user", "content": "x"}]) != key


def test_a_failing_fold_falls_back_to_the_unfolded_answer(monkeypatch):
    pipe = _pipe(fold=True)

    def boom(state):
        raise RuntimeError("layout bug")
    monkeypatch.setattr(layout, "fold", boom)
    from test_followup import Q1
    s = pipe.run([{"role": "user", "content": Q1}])
    assert s.status is Status.ANSWERED and "Sources:" in s.reply and "<details>" not in s.reply


# --- python review fixes (2026-12-05) ----------------------------------------------------------------------------
def _unfold(reply: str) -> list[str]:
    return [x for x in reply.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&").split("\n") if x.strip()]


def _lines_once(before: str, after: str) -> None:
    shown = _unfold(after)
    for line in _unfold(before):
        assert shown.count(line) == before.split("\n").count(line), line


def test_every_line_of_the_unfolded_answer_is_shown_exactly_once():
    ask = messages.go_further("4.NF.B.3", lesson=False)
    kg = kg_state(preamble=messages.aligned_note(1, 2), appendix=f"Further back:\n- x [2]\n\n{ask}", truncated=True)
    _lines_once(kg.reply, layout.fold(kg).reply)
    for label, draft in [GOOD[0], GOOD[4], BAD[0][:2]]:
        out = student_verify(label, draft)
        s = State(messages=Q, status=Status.ANSWERED, reply=out["reply"], reply_parts=out["reply_parts"],
                  analytics=build(label))
        _lines_once(out["reply"], layout.fold(s).reply)


def test_real_privacy_notes_stay_visible_and_out_of_the_fold():
    from orchestrator.student import evidence as ev
    from orchestrator.student.models import StudentRules
    from orchestrator.student.verify import verify_student
    rules = StudentRules()
    privacy = [ev._small_standards_note(1, rules), ev._small_standards_note(2, rules),
               f"Questions answered by fewer than {rules.min_class_size} students are not shown."]
    a = build(GOOD[0][0])
    a = a.model_copy(update={"notes": [*a.notes, *privacy]})
    out = verify_student(State(messages=Q, analytics=a, draft=GOOD[0][1], preamble=ev.render_notes(a),
                               appendix=ev.render_table(a)))
    s = layout.fold(State(messages=Q, status=Status.ANSWERED, reply=out["reply"], reply_parts=out["reply_parts"],
                          analytics=a))
    visible, inside = s.reply.split("\n\n<details>")[0], FOLD.search(s.reply).group(2)
    for note in privacy:
        assert f"Note: {note}" in visible and note not in inside


def test_followup_replies_are_not_folded():
    from orchestrator.state import Followup, FollowupAction
    s = kg_state(appendix="Further back:\n- x [2]")
    s = s.model_copy(update={"followup": Followup(action=FollowupAction.FURTHER_BACK)})
    assert layout.fold(s).reply == s.reply


def test_model_markup_in_the_summary_cannot_break_the_fold():
    s = layout.fold(kg_state(draft="Equal groups come first <details> [1][2]."))
    assert s.reply.count("<details>") == 1 and "&lt;details&gt;" in s.reply


def test_kg_truncation_note_is_visible():
    s = layout.fold(kg_state(truncated=True))
    visible, inside = s.reply.split("\n\n<details>")[0], FOLD.search(s.reply).group(2)
    assert "Results were truncated" in visible and "Results were truncated" not in inside


def test_chart_sits_between_the_summary_and_the_table_and_is_not_escaped():
    parts = ReplyParts(summary="Summary <b>.", sources="Sources:\n[1] x", n_sources=1, table="| a |\n|---|\n| b |",
                       chart='Students by mastery band:\n\n```vega-lite\n{"a":"b"}\n```')
    s = State(messages=Q, status=Status.ANSWERED, reply="x", reply_parts=parts)
    out = layout.fold(s).reply
    assert out.index("Summary &lt;b&gt;.") < out.index("```vega-lite") < out.index("Lines cited above")
    assert '{"a":"b"}' in out


def test_no_chart_means_the_same_fold_as_before():
    parts = ReplyParts(summary="S.", sources="Sources:\n[1] x", n_sources=1)
    s = State(messages=Q, status=Status.ANSWERED, reply="x", reply_parts=parts)
    assert layout.fold(s).reply == layout.fold(s.model_copy(update={"reply_parts": parts.model_copy(update={"chart": None})})).reply
    assert "vega-lite" not in layout.fold(s).reply
