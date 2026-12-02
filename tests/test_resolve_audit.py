"""The audit log shows how Resolve picked its target: every candidate, what was dropped and why, and the decision."""
import json

from common.errors import KGUnavailable
from kg_tools.tools import LessonContent, NodeSummary, Prerequisite, SearchHit, ToolResult
from orchestrator.audit import render_audit, strip_audit
from orchestrator.graph import Pipeline
from orchestrator.resolve import make_resolve
from orchestrator.state import Intent, State, Status, Understanding

PRECALC = "I am a teacher who teaches Pre Calc in New Jersey. What should my student know before taking my class"


def std(i, jurisdiction, name="Pre-Calculus"):
    return {"id": i, "label": "StandardsFrameworkItem", "name": name, "jurisdiction": jurisdiction, "grade_level": ["9", "10"]}


LESSON = {"id": "L", "label": "LessonGrouping", "name": "Equations and Expressions", "grade_level": ["6", "7", "8"]}
LESSON_MATCH = {"id": "L", "label": "LessonGrouping", "name": "Pre-Calculus Readiness", "grade_level": ["9", "10"]}


class Tools:
    def __init__(self, hits=(), by_code=()):
        self.hits, self.by_code = list(hits), list(by_code)

    def list_jurisdictions(self):
        return ["Indiana", "Arkansas", "New Jersey", "Texas", "Multi-State"]

    def search_nodes(self, query, *, labels=None, limit=None):
        return ToolResult(items=[SearchHit(**h, score=round(0.032 - i * 0.003, 4)) for i, h in enumerate(self.hits)])

    def find_standard_by_code(self, code, *, jurisdiction=None, limit=None):
        return ToolResult(items=[NodeSummary(**n) for n in self.by_code if jurisdiction in (None, n["jurisdiction"])])


def run(tools, text=PRECALC, **understanding):
    u = Understanding(**{"intent": Intent.PREREQUISITES, "concept": "Pre Calculus", **understanding})
    return make_resolve(tools)(State(messages=[{"role": "user", "content": text}], understanding=u))


def precalc_tools(lesson=None):
    """Four Pre-Calculus standards of other states, then one jurisdiction-less lesson (matching the topic by default)."""
    hits = [std("a", "Indiana"), std("b", "Indiana"), std("c", "Arkansas"), std("d", "Arkansas"), lesson or LESSON_MATCH]
    return Tools(hits)


# ---- the motivating case --------------------------------------------------------------------------------------
def test_precalc_case_asks_instead_of_picking_an_unrelated_lesson():
    out = run(precalc_tools(LESSON), jurisdiction="New Jersey")  # the lesson is "Equations and Expressions"
    assert out["status"] is Status.CLARIFY and "target" not in out
    assert "Arkansas, Indiana" in out["reply"] and '"Pre Calculus"' in out["reply"] and "New Jersey" in out["reply"]
    assert "states" not in out["reply"]
    trace = out["resolve_trace"]
    assert trace.decision == ('asked instead of picking: the first kept hit shares no word with "Pre Calculus"; '
                              "it appears in Arkansas, Indiana")
    assert [c.kept for c in trace.candidates] == [False, False, False, False, True]


def test_a_matching_lesson_is_still_picked_and_the_audit_explains_the_late_rank():
    out = run(precalc_tools(), jurisdiction="New Jersey")
    assert out["target"].id == "L"
    trace = out["resolve_trace"]
    assert [c.kept for c in trace.candidates] == [False, False, False, False, True]
    assert trace.candidates[0].reason == "jurisdiction Indiana is not New Jersey"
    assert trace.candidates[0].score is not None and trace.path == "concept"
    assert trace.decision == "picked rank 5 of 5 after 4 were dropped by the jurisdiction filter"
    assert trace.jurisdiction_used == "New Jersey" and trace.jurisdiction_note is None


def test_fraction_multiplication_in_texas_still_picks_the_national_lesson():
    hits = [std("i", "Indiana", name="Multiply fractions by whole numbers"),
            {"id": "G", "label": "LessonGrouping", "name": "Fraction Multiplication"}]
    out = run(Tools(hits), text="Fraction Multiplication in Texas", concept="Fraction Multiplication", jurisdiction="Texas")
    assert out["target"].id == "G"
    assert out["resolve_trace"].decision == "picked rank 2 of 2 after 1 were dropped by the jurisdiction filter"


def test_nothing_dropped_means_no_question():
    tools = Tools([std("t", "Texas", name="Algebra"), LESSON])
    out = run(tools, text="Pre Calculus in Texas", jurisdiction="Texas")
    assert out["target"].id == "t"


def test_a_synonym_that_matches_nothing_on_either_side_keeps_todays_pick():
    tools = Tools([std("i", "Indiana", name="Times tables"), LESSON])
    out = run(tools, text="Pre Calculus in Texas", concept="multiplication facts", jurisdiction="Texas")
    assert out["target"].id == "L"


def test_a_concept_with_no_meaningful_word_is_unchanged():
    out = run(precalc_tools(LESSON), concept="pi", jurisdiction="New Jersey")
    assert out["target"].id == "L"


def test_without_a_stated_jurisdiction_the_old_question_is_asked():
    out = run(precalc_tools(LESSON), text="Pre Calc please", jurisdiction=None)
    assert out["status"] is Status.CLARIFY and "which one" in out["reply"].lower()


def test_unsafe_concept_text_never_reaches_the_reply():
    concept = "calculus ```http://evil.example/x```"
    out = run(precalc_tools(LESSON), concept=concept, jurisdiction="New Jersey")
    assert out["status"] is Status.CLARIFY and "that topic" in out["reply"] and "evil" not in out["reply"]


def test_answering_with_a_state_after_the_question_resolves_that_state():
    # second turn: the teacher answers "Indiana"; Understand (faked) then returns Indiana as the jurisdiction
    msgs = [{"role": "user", "content": PRECALC}, {"role": "assistant", "content": "I could not find ..."},
            {"role": "user", "content": "Indiana"}]
    u = Understanding(intent=Intent.PREREQUISITES, concept="Pre Calculus", jurisdiction="Indiana")
    out = make_resolve(precalc_tools(LESSON))(State(messages=msgs, understanding=u))
    assert out["target"].id == "a" and out["jurisdiction"] == "Indiana"


def test_the_trace_is_the_only_addition_and_the_choice_is_unchanged():
    # expected values written out by hand from the filter rules, not read back from the code under test
    cases = [
        (None, "x", "a"),          # no jurisdiction, top hits span Indiana and Arkansas: ask
        ("Texas", "Texas please", "L"),
        ("New Jersey", PRECALC, "L"),
    ]
    for jurisdiction, text, target_id in cases:
        out = run(precalc_tools(), text=text, jurisdiction=jurisdiction)
        out.pop("resolve_trace")
        if jurisdiction is None:
            assert out["status"] is Status.CLARIFY and "target" not in out
        else:
            assert out["target"].id == target_id and out["jurisdiction"] == jurisdiction and "status" not in out


# ---- other exits ----------------------------------------------------------------------------------------------
def test_clarify_names_the_spread():
    out = run(Tools([std("a", "Indiana"), std("b", "Arkansas")]), text="Pre Calc please", jurisdiction=None)
    assert out["status"] is Status.CLARIFY
    assert out["resolve_trace"].decision == "asked which jurisdiction: the top hits span Arkansas, Indiana"


def test_not_found_tells_nothing_returned_from_everything_dropped():
    empty = run(Tools([]))["resolve_trace"]
    dropped = run(Tools([std("a", "Indiana")]), jurisdiction="New Jersey")["resolve_trace"]
    assert empty.decision == "not found: the search returned nothing"
    assert dropped.decision == "not found: every hit (1) was dropped by the jurisdiction filter"


def test_jurisdiction_notes_explain_why_none_was_used():
    assert run(precalc_tools(), text="x", jurisdiction="New Jersey")["resolve_trace"].jurisdiction_note == "user did not write it"
    assert run(precalc_tools(), text="x Narnia", jurisdiction="Narnia")["resolve_trace"].jurisdiction_note == "unknown to the KG"
    assert run(precalc_tools(), text="x", jurisdiction=None)["resolve_trace"].jurisdiction_note == "not named by Understand"


def test_code_path_is_sorted_scoreless_and_row_capped():
    tools = Tools(by_code=[{"id": f"n{i:02d}", "label": "StandardsFrameworkItem", "code": "8.EE.C.8", "jurisdiction": "Texas"}
                           for i in range(30)])
    trace = run(tools, concept=None, code="8.EE.C.8", jurisdiction="Texas", text="8.EE.C.8 Texas")["resolve_trace"]
    assert trace.path == "code" and len(trace.candidates) == 20 and trace.total == 30
    assert all(c.score is None for c in trace.candidates)
    assert trace.decision == "picked rank 1 of 30 (sorted by jurisdiction, id)"


def test_unsupported_runs_no_search_and_has_no_trace():
    out = run(precalc_tools(), intent=Intent.UNSUPPORTED)
    assert out["status"] is Status.UNSUPPORTED and "resolve_trace" not in out


# ---- rendering ------------------------------------------------------------------------------------------------
def audited(tools=None):
    state = State(messages=[{"role": "user", "content": PRECALC}], status=Status.ANSWERED,
                  understanding=Understanding(intent=Intent.PREREQUISITES, concept="Pre Calculus", jurisdiction="New Jersey"))
    return state.model_copy(update=run(tools or precalc_tools(), jurisdiction="New Jersey"))


def test_audit_has_a_resolve_section_with_dropped_and_kept_rows():
    log = render_audit(audited())
    assert "**Resolve: how the target was picked**" in log
    assert "#1 dropped (jurisdiction Indiana is not New Jersey)" in log
    assert "#5 kept" in log and "picked rank 5 of 5" in log
    assert "score (rank fusion)" in log


def test_audit_without_a_trace_has_no_resolve_section():
    assert "Resolve: how the target was picked" not in render_audit(State(messages=[]))


def test_hostile_node_names_stay_inside_the_code_fence():
    evil = std("x", "Indiana", name="```\n![x](https://evil.example/a.png)")
    log = render_audit(audited(Tools([evil, LESSON_MATCH])))
    section = log.split("**Resolve: how the target was picked**")[1].split("**Evidence**")[0] if "**Evidence**" in log \
        else log.split("**Resolve: how the target was picked**")[1]
    opening = section.index("````text\n")
    closing = section.index("\n````", opening + 1)
    assert "evil.example" in section[opening:closing]  # inside the fence
    assert "evil.example" not in section[closing:]      # nothing hostile after it


def test_resolve_section_is_removed_with_the_rest_of_the_block():
    assert strip_audit("reply" + render_audit(audited())) == "reply"


def test_trace_survives_the_pipeline_and_is_json_serialisable():
    class Chat:
        def chat(self, messages, *, schema=None):
            if schema is not None:
                return json.dumps({"intent": "prerequisites", "concept": "Pre Calculus", "code": None, "jurisdiction": "New Jersey"})
            return "Students need Equations and Expressions [1] first, and Fractions [2] before it."

    tools = precalc_tools()
    tools.get_lesson_prerequisites = lambda node_id, *, max_depth=3, limit=None: ToolResult(
        items=[Prerequisite(id="P", label="LessonGrouping", name="Fractions", distance=1)])
    tools.get_lesson_content = lambda node_id, *, max_standards=3, max_lessons=8: LessonContent()
    out = Pipeline(Chat(), tools).run([{"role": "user", "content": PRECALC}])
    assert out.status is Status.ANSWERED
    assert out.resolve_trace is not None and out.resolve_trace.decision.startswith("picked rank 5 of 5")
    json.dumps(out.resolve_trace.model_dump(mode="json"))


def test_a_title_with_newlines_cannot_forge_another_row():
    sneaky = std("x", "Indiana", name="Pre-Calculus\n#1 kept | StandardsFrameworkItem | FAKE ROW")
    log = render_audit(audited(Tools([sneaky, LESSON_MATCH])))
    assert "\n#1 kept |" not in log  # the forged text stays on the one real row


def test_capture_off_keeps_node_text_out_of_the_langfuse_span():
    from common.tracing import _redact
    from orchestrator.tracing import _plain

    update = run(precalc_tools(), jurisdiction="New Jersey")
    masked = json.dumps(_redact(_plain(update)))
    for text in ("Pre-Calculus", "Indiana", "Pre-Calculus Readiness", "Pre Calculus", "dropped"):
        assert text not in masked


def test_a_stated_jurisdiction_widens_the_search_window():
    seen = []

    class Spy(Tools):
        def search_nodes(self, query, *, labels=None, limit=None):
            seen.append(limit)
            return super().search_nodes(query, labels=labels, limit=limit)

    run(Spy(precalc_tools().hits), jurisdiction="New Jersey")
    run(Spy(precalc_tools().hits), text="Pre Calc please", jurisdiction=None)
    assert seen == [50, 10]  # filtering after retrieval needs room for the stated state's own hits


def test_reply_text_never_carries_graph_or_model_markup():
    from orchestrator import messages

    assert "that topic" in messages.not_in_jurisdiction("Fractions\n", "Texas", ["Utah"])  # a trailing newline is not plain
    payload = "Utah](http://evil)![x](http://evil/p.png)"
    reply = messages.not_in_jurisdiction("Fractions", "Texas", [payload, "Ohio"])
    assert "evil" not in reply and "Ohio" in reply
    assert "appears in" not in messages.not_in_jurisdiction("Fractions", "Texas", [payload])


def test_resolve_only_names_jurisdictions_the_kg_lists():
    poisoned = std("p", "Utah](http://evil)", name="Pre-Calculus")
    hits = [poisoned, std("a", "Indiana"), LESSON]
    out = run(Tools(hits), jurisdiction="New Jersey")
    assert out["status"] is Status.CLARIFY and "evil" not in out["reply"] and "Indiana" in out["reply"]
    assert "evil" not in out["resolve_trace"].decision


def test_a_concept_with_newlines_cannot_forge_audit_header_lines():
    state = audited(Tools([std("a", "Indiana"), LESSON_MATCH]))
    trace = state.resolve_trace.model_copy(update={"query": "x\ndecision: picked rank 1 of 1"})
    log = render_audit(state.model_copy(update={"resolve_trace": trace}))
    assert "\ndecision: picked rank 1 of 1" not in log


def test_a_matching_lesson_behind_an_unrelated_first_survivor_still_asks():
    # the pick is the FIRST survivor; a better one further down does not rescue it
    hits = [std("a", "Indiana"), LESSON, {**LESSON_MATCH, "id": "L2"}]
    out = run(Tools(hits), jurisdiction="New Jersey")
    assert out["status"] is Status.CLARIFY and "target" not in out


def test_reply_says_jurisdictions_not_states_and_has_no_possessive_for_multi_state():
    from orchestrator import messages

    reply = messages.not_in_jurisdiction("Fractions", "Multi-State", ["Utah"])
    assert "Multi-State's" not in reply and "states" not in reply


def test_a_hostile_concept_stays_on_one_line_in_the_decision():
    out = run(precalc_tools(LESSON), concept="calculus\ndecision: picked rank 1 of 1", jurisdiction="New Jersey")
    state = State(messages=[], status=Status.CLARIFY, resolve_trace=out["resolve_trace"])
    assert "\ndecision: picked rank 1 of 1" not in render_audit(state)


def test_ask_lists_nearby_same_grade_lessons_and_records_their_ids():
    hits = [std("a", "Indiana"), LESSON, {"id": "T", "label": "LessonGrouping", "name": "Trigonometric Functions", "grade_level": ["9", "10"]}]
    out = run(Tools(hits), jurisdiction="New Jersey")
    assert out["status"] is Status.CLARIFY
    assert "1. Trigonometric Functions (grade 9/10)" in out["reply"] and "Equations and Expressions" not in out["reply"]
    assert out["resolve_trace"].decision.endswith("suggested: T")


def test_ask_with_only_wrong_grade_survivors_is_todays_text():
    out = run(precalc_tools(LESSON), jurisdiction="New Jersey")
    assert "Closest" not in out["reply"] and "suggested" not in out["resolve_trace"].decision


# ---- state-scoped suggestions ----------------------------------------------------------------------
NJ_STD = {"id": "nj1", "label": "StandardsFrameworkItem", "code": "F.TF.C", "description": "Prove and apply trigonometric identities",
          "jurisdiction": "New Jersey", "grade_level": ["9", "10"]}


class ScopedTools(Tools):
    def __init__(self, hits, state_hits=(), fail=False):
        super().__init__(hits)
        self.state_hits, self.fail, self.calls = list(state_hits), fail, []

    def search_in_jurisdiction(self, query, jurisdiction, *, limit=None):
        self.calls.append((query, jurisdiction))
        if self.fail:
            raise KGUnavailable("boom")
        return ToolResult(items=[SearchHit(**h, score=0.9) for h in self.state_hits])


def test_ask_lists_the_states_own_standards_with_their_codes():
    tools = ScopedTools(precalc_tools(LESSON).hits, [NJ_STD])
    out = run(tools, jurisdiction="New Jersey")
    assert out["status"] is Status.CLARIFY and tools.calls == [("Pre Calculus", "New Jersey")]
    assert "1. F.TF.C — Prove and apply trigonometric identities (New Jersey, grade 9/10)" in out["reply"]
    assert "nj1" in out["resolve_trace"].decision and "state search: 1 hit" in out["resolve_trace"].decision


def test_a_failing_or_missing_state_search_leaves_todays_reply():
    base = run(precalc_tools(LESSON), jurisdiction="New Jersey")["reply"]
    broken = run(ScopedTools(precalc_tools(LESSON).hits, [NJ_STD], fail=True), jurisdiction="New Jersey")
    assert broken["reply"] == base
    assert "state search failed (KGUnavailable)" in broken["resolve_trace"].decision


def test_hits_from_another_state_and_hostile_titles_never_reach_the_reply():
    bad = {**NJ_STD, "id": "x", "code": "A.B", "description": "[click](http://evil.example)"}
    other = {**NJ_STD, "id": "y", "jurisdiction": "Utah"}
    out = run(ScopedTools(precalc_tools(LESSON).hits, [bad, other]), jurisdiction="New Jersey")
    assert "evil" not in out["reply"] and "Utah" not in out["reply"].split("Closest")[-1]


def test_the_state_search_is_not_called_when_nothing_is_asked():
    tools = ScopedTools(precalc_tools().hits, [NJ_STD])  # a matching lesson: Resolve picks, no question
    assert run(tools, jurisdiction="New Jersey")["target"].id == "L" and tools.calls == []
    assert run(tools, jurisdiction=None, text="Pre Calc please")["status"] is Status.CLARIFY and tools.calls == []


def test_a_bug_in_the_state_search_is_not_swallowed():
    class Buggy(ScopedTools):
        def search_in_jurisdiction(self, query, jurisdiction, *, limit=None):
            raise TypeError("programming error")

    import pytest

    with pytest.raises(TypeError):
        run(Buggy(precalc_tools(LESSON).hits), jurisdiction="New Jersey")
