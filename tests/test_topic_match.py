"""Word matching between a teacher's topic and a node's title (pure functions, no model, no graph)."""
from kg_tools.tools import NodeSummary
from orchestrator.topic_match import (
    MAX_ELSEWHERE,
    concept_tokens,
    elsewhere,
    node_tokens,
    shares_word,
)


def node(name, jurisdiction=None, description=None):
    return NodeSummary(id=name, label="LessonGrouping", name=name, description=description, jurisdiction=jurisdiction)


def matches(concept, title):
    return shares_word(concept_tokens(concept), node(title))


def test_pre_calc_matches_the_ways_it_is_written():
    assert matches("Pre Calc", "Precalculus")
    assert matches("Pre Calc", "Pre-Calculus")
    assert matches("Pre Calculus", "PC — Pre-Calculus")


def test_unrelated_titles_do_not_match():
    assert not matches("Pre Calculus", "Equations and Expressions")
    assert not matches("Pre Calculus", "Linear Equations and Systems")


def test_plurals_and_prefixes_match():
    assert matches("fractions", "Fraction Multiplication")
    assert matches("trig", "Trigonometric Functions")


def test_generic_domain_words_do_not_cause_a_match():
    assert not matches("Pre Calc math", "Grade 6 Math")


def test_a_concept_with_no_meaningful_word_has_no_tokens():
    assert concept_tokens("math") == frozenset()
    assert concept_tokens("pi") == frozenset()
    assert concept_tokens(None) == frozenset()


def test_description_counts_for_standards_that_have_no_name():
    n = NodeSummary(id="s", label="StandardsFrameworkItem", description="Understand precalculus concepts")
    assert shares_word(concept_tokens("Pre Calc"), n)
    assert "precalculus" in node_tokens(n)


def test_elsewhere_is_sorted_unique_capped_and_only_matching_hits():
    dropped = [node("Pre-Calculus", j) for j in ("Utah", "Indiana", "Utah", "Iowa", "Arizona", "Texas")]
    dropped.append(node("Geometry", "Maine"))
    found = elsewhere(concept_tokens("Pre Calculus"), dropped)
    assert found == ["Arizona", "Indiana", "Iowa", "Texas"] and len(found) == MAX_ELSEWHERE
    assert elsewhere(concept_tokens("Pre Calculus"), [node("Pre-Calculus", None)]) == []


def test_a_short_prefix_is_not_enough_unless_it_is_a_known_abbreviation():
    assert not matches("line", "Linear Equations")
    assert not matches("mean", "Meaning of Operations")
    assert matches("trig", "Trigonometric Functions")
    assert matches("calc", "Calculus Readiness")


def test_generic_problem_words_do_not_make_a_match():
    assert not matches("solving problems with numbers", "Write and solve problems using numbers")
    assert concept_tokens("solving problems") == frozenset()


def test_look_alike_words_are_not_the_same_word():
    assert not matches("ratios", "Rational Numbers")
    assert not matches("line", "Linear Equations")
    assert matches("ratios", "Ratio and Proportion")
