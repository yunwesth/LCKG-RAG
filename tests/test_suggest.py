"""Nearby suggestions shown when Resolve asks: pure functions, plain text only (the reply skips Verify)."""
from kg_tools.tools import NodeSummary
from orchestrator import messages
from orchestrator.suggest import MAX_SUGGESTIONS, build, grade_band, pick, plain_line
from orchestrator.topic_match import concept_tokens

WORDS = concept_tokens("Pre Calculus")


def n(i, name, grades=None, code=None, label="LessonGrouping", jurisdiction=None):
    return NodeSummary(id=i, label=label, name=name, code=code, grade_level=grades, jurisdiction=jurisdiction)


def test_band_is_the_grades_of_dropped_hits_that_match_the_topic():
    dropped = [n("a", "Pre-Calculus", ["9", "10"], jurisdiction="Indiana"), n("b", "Geometry", ["5"], jurisdiction="Utah")]
    assert grade_band(WORDS, dropped) == frozenset({"9", "10"})
    assert grade_band(WORDS, []) == frozenset()


def test_a_grade_6_to_8_lesson_is_not_suggested_for_a_high_school_topic():
    kept = [n("1", "Equations and Expressions", ["6", "7", "8"]), n("2", "Trigonometric Functions", ["9", "10"])]
    assert [x.id for x in pick(kept, WORDS, frozenset({"9", "10"}))] == ["2"]


def test_word_match_ranks_first_then_grade_overlap_then_search_order():
    kept = [n("1", "Linear Equations", ["9"]), n("2", "Pre-Calculus Readiness", ["6"]), n("3", "Rational Functions", ["9"])]
    assert [x.id for x in pick(kept, WORDS, frozenset({"9"}))] == ["2", "1", "3"]


def test_nothing_qualifies_gives_an_empty_list_and_empty_band_needs_a_word():
    assert pick([n("1", "Equations", ["6"])], WORDS, frozenset({"9"})) == []
    assert pick([n("1", "Linear Equations", ["9"])], WORDS, frozenset()) == []


def test_capped_and_deduplicated():
    kept = [n(str(i), "Trigonometric Functions", ["9"]) for i in range(3)] + [n(f"x{i}", f"Topic {i}", ["9"]) for i in range(9)]
    out = pick(kept, WORDS, frozenset({"9"}))
    assert len(out) == MAX_SUGGESTIONS and len({x.name for x in out}) == len(out)


def test_plain_line_removes_markup_and_rejects_links():
    line = plain_line(n("1", "**Bold** `code` <script>x</script> [1]", ["9"]))
    assert line.startswith("Bold code") and not any(c in line for c in "*`<>[]")
    assert plain_line(n("1", "[x](http://evil.example)", ["9"])) is None
    assert plain_line(n("1", "see www.evil.example", None)) is None


def test_plain_line_keeps_a_safe_code_and_drops_an_unsafe_one():
    assert plain_line(n("1", "Graph functions", ["9"], code="F.IF.C.7", label="StandardsFrameworkItem")).startswith("F.IF.C.7 — Graph")
    assert "[" not in (plain_line(n("1", "Graph functions", None, code="F[1]")) or "")


def test_reply_is_unchanged_without_suggestions_and_has_no_citation_brackets_with_them():
    plain = messages.not_in_jurisdiction("Pre Calculus", "New Jersey", ["Utah"])
    assert messages.not_in_jurisdiction("Pre Calculus", "New Jersey", ["Utah"], suggestions=[]) == plain
    reply = messages.not_in_jurisdiction("Pre Calculus", "New Jersey", ["Utah"], suggestions=["Trigonometric Functions (grade 9)"])
    assert reply.startswith(plain) and "1. Trigonometric Functions (grade 9)" in reply and "[" not in reply
    assert "full title" in reply


def test_one_outlier_with_extra_grades_does_not_widen_the_band():
    dropped = [n(str(i), "Pre-Calculus", ["9", "10", "11", "12"], jurisdiction="Utah") for i in range(5)]
    dropped.append(n("o", "Precalculus", ["7", "8", "9", "10", "11", "12"], jurisdiction="Oklahoma"))
    assert grade_band(WORDS, dropped) == frozenset({"9", "10", "11", "12"})


def test_build_filters_rejected_lines_before_the_cap_and_keeps_ids_safe():
    kept = [n("bad1", "[x](http://evil.example)", ["9"]), n("bad id\n# x", "Trig", ["9"])]
    kept += [n(f"ok{i}", f"Topic {i}", ["9"]) for i in range(MAX_SUGGESTIONS)]
    out = build(kept, WORDS, frozenset({"9"}))
    assert [x.id for x, _ in out] == [f"ok{i}" for i in range(MAX_SUGGESTIONS)]
    assert build([n("1", "[x](http://evil.example)", ["9"])], WORDS, frozenset({"9"})) == []


def test_state_standards_come_first_without_needing_a_word_match_and_are_capped():
    from orchestrator.suggest import MAX_STATE_SUGGESTIONS, build_with_state

    state = [n(f"s{i}", f"Similarity {i}", ["9", "10"], code=f"G.SRT.{i}", label="StandardsFrameworkItem", jurisdiction="New Jersey")
             for i in range(6)]
    kept = [n("L", "Trigonometric Functions", ["9", "10"])]
    out = build_with_state(state, kept, WORDS, frozenset({"9", "10"}))
    assert [x.id for x, _ in out][:MAX_STATE_SUGGESTIONS] == ["s0", "s1", "s2"] and out[-1][0].id == "L"
    assert len(out) <= MAX_SUGGESTIONS


def test_state_standards_are_ranked_by_word_then_band_then_code_and_dedupe_with_kept():
    from orchestrator.suggest import build_with_state

    a = n("a", "Algebra", ["9"], jurisdiction="New Jersey")
    b = n("b", "Trig identities", ["9"], code="F.TF.C", jurisdiction="New Jersey")
    c = n("c", "Algebra", ["3"], code="3.OA", jurisdiction="New Jersey")
    out = build_with_state([a, c, b], [], WORDS, frozenset({"9"}))
    assert [x.id for x, _ in out] == ["b", "a", "c"]  # in band and coded first, wrong grade last
    assert build_with_state([], [n("L", "Trigonometric Functions", ["9"])], WORDS, frozenset({"9"})) == \
        build([n("L", "Trigonometric Functions", ["9"])], WORDS, frozenset({"9"}))


def test_bare_domains_are_rejected_like_links():
    assert plain_line(n("1", "Visit evil.com/x for answers", ["9"])) is None
    assert plain_line(n("1", "Graph functions of 1.5 units", ["9"])) is not None
