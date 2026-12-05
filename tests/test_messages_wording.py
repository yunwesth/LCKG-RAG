"""Wording rules for the fixed replies changed by the branding review (branding/fixed-texts-review.md A1, B1-B8;
plan section 5). Only those replies are covered: section C of the review keeps a few older texts on purpose.
These replies are written by code, so the rules are checked here rather than by the eval gate."""
from __future__ import annotations

import re

import pytest

from kg_tools.tools import NodeSummary
from orchestrator import messages
from orchestrator.state import Evidence, State, Status
from orchestrator.student import messages as student_messages
from orchestrator.verify import verify

FIXED = {
    "unsupported": messages.unsupported(),
    "not_found": messages.not_found(),
    "refused": messages.refused(),
    "clarify": messages.clarify_jurisdiction(["California", "Multi-State", "Texas"]),
    "no_prerequisites": messages.no_prerequisites(1, "Fraction Multiplication"),
    "further_back_header": messages.further_back_header(),
    "no_detail": messages.no_detail("8.EE.C.8", 2),
    "student_refused": student_messages.refused(),
    "unavailable": messages.unavailable(),
}


@pytest.mark.parametrize("name", sorted(FIXED))
def test_no_internal_words(name):
    # teachers do not know the system's parts: no "graph", "database", "model", "jurisdiction"
    text = FIXED[name].lower()
    for word in ("graph", "database", "model", "jurisdiction"):
        assert word not in text, f"{name}: {word!r} in {FIXED[name]!r}"


@pytest.mark.parametrize("name", sorted(FIXED))
def test_no_please_or_exclamation(name):
    assert "please" not in FIXED[name].lower() and "!" not in FIXED[name]


def test_unsupported_names_what_nvai_does():
    # A1: the old text said "prerequisite questions only", wrong since the student path exists
    text = messages.unsupported()
    assert "prerequisite questions only" not in text
    for word in ("class", "student", "reteach", "standard"):
        assert word in text


def test_clarify_lists_multi_state_first_when_it_is_a_choice():
    text = messages.clarify_jurisdiction(["California", "Multi-State", "Texas"])
    assert "Which set do you mean?" in text and "Options:" in text
    assert text.index("Multi-State") < text.index("California") < text.index("Texas")


def test_clarify_does_not_suggest_multi_state_when_absent():
    assert "Multi-State" not in messages.clarify_jurisdiction(["California", "Texas"])


def test_clarify_still_caps_the_list():
    options = [f"State{i:02d}" for i in range(20)]
    text = messages.clarify_jurisdiction(options)
    assert "State11" in text and "State12" not in text and text.endswith("...")


def test_replies_that_go_through_verify_keep_their_citation():
    # no_prerequisites and no_detail become the draft, and Verify needs the [n] to exist
    assert "[1]" in messages.no_prerequisites(1, "Fraction Multiplication")
    assert "[1]" in messages.no_prerequisites(1)
    assert "[2]" in messages.no_detail("8.EE.C.8", 2)


def test_clarify_never_says_code_because_topics_get_it_too():
    assert "code" not in messages.clarify_jurisdiction(["Arkansas", "Indiana"]).lower()


def test_clarify_cap_keeps_a_late_multi_state_and_loses_nothing_else():
    options = [f"State{i:02d}" for i in range(20)]
    options.insert(15, "Multi-State")
    shown = messages.clarify_jurisdiction(options).split("Options: ", 1)[1].removesuffix(" ...").split(", ")
    assert shown[0] == "Multi-State" and len(shown) == 12 and len(set(shown)) == 12
    assert shown[1:] == [f"State{i:02d}" for i in range(11)]


def test_not_found_suggests_no_example_code():
    # also the reply for a code missing from the named state ("8.EE.C.8 in Texas"), so naming a code would mislead
    assert not re.search(r"\b\d+\.[A-Z]", messages.not_found())


@pytest.mark.parametrize("draft", [messages.no_prerequisites(1, "Fraction Multiplication"), messages.no_prerequisites(1),
                                   messages.no_detail("Fraction Multiplication", 1)])
def test_code_written_drafts_pass_verify(draft):
    node = NodeSummary(id="n1", label="LessonGrouping", code=None, name="Fraction Multiplication")
    out = verify(State(messages=[{"role": "user", "content": "q"}], draft=draft, evidence=[Evidence(ref=1, node=node)]))
    assert out["status"] is Status.ANSWERED, out
