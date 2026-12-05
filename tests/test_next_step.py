"""The code-written next-question line under a folded answer (branding/answer-fold-plan.md section 4)."""
from __future__ import annotations

import pytest

from orchestrator import messages, next_step
from orchestrator.state import Intent
from orchestrator.student.models import Analytics
from student_tools.models import SectionMatch, StudentMatch

CLS = SectionMatch(class_key="k", name="Algebra 1 (3)", teachers=["John0010 Smith0010"], data_section_id=25)
JANE = StudentMatch(id=241, first_name="Jane0241", last_name="Doe0241", grade_level=11)


@pytest.mark.parametrize(("intent", "subject", "line"), [
    (Intent.SECTION_SUMMARY, {"section": CLS}, "You could ask: What should I reteach in Algebra 1 (3) with Smith0010?"),
    (Intent.STUDENT_PROGRESS, {"student": JANE}, "You could ask: What should Jane0241 Doe0241 review?"),
    (Intent.RETEACH, {"section": CLS}, "You could ask: How is Algebra 1 (3) with Smith0010 doing?"),
    (Intent.RETEACH, {"student": JANE}, "You could ask: How is Jane0241 Doe0241 doing?"),
])
def test_one_line_per_student_question(intent, subject, line):
    assert next_step.for_student(Analytics(intent=intent.value, **subject)) == line


def test_co_taught_class_names_the_first_teacher():
    cls = CLS.model_copy(update={"teachers": ["John0010 Smith0010", "Ann0002 Lee0002"]})
    line = next_step.for_student(Analytics(intent=Intent.SECTION_SUMMARY.value, section=cls))
    assert line is not None and line.endswith("with Smith0010?")


@pytest.mark.parametrize("subject", [
    {"section": CLS.model_copy(update={"name": "Algebra <b>1</b>"})},
    {"section": CLS.model_copy(update={"teachers": ["evil.com"]})},
    {"student": JANE.model_copy(update={"first_name": "[1]"})},
])
def test_unsafe_names_give_no_line(subject):
    intent = Intent.SECTION_SUMMARY if "section" in subject else Intent.STUDENT_PROGRESS
    assert next_step.for_student(Analytics(intent=intent.value, **subject)) is None


def test_no_subject_gives_no_line():
    assert next_step.for_student(Analytics(intent=Intent.SECTION_SUMMARY.value)) is None


def test_lines_never_cite():
    line = next_step.for_student(Analytics(intent=Intent.SECTION_SUMMARY.value, section=CLS)) or ""
    assert "[" not in line


def test_go_further_sentence_is_split_off_the_kg_appendix():
    ask = messages.go_further("8.EE.C.7", lesson=False)
    rest, line = next_step.split_go_further(f"Further back (indirect):\n- 6.EE.B.5 [5]\n{ask}")
    assert line == ask and rest == "Further back (indirect):\n- 6.EE.B.5 [5]"


def test_appendix_without_the_sentence_is_unchanged():
    assert next_step.split_go_further("Further back (indirect):\n- 6.EE.B.5 [5]") == (
        "Further back (indirect):\n- 6.EE.B.5 [5]", None)


@pytest.mark.parametrize("teacher", ["", "   "])
def test_a_class_without_a_teacher_name_gives_no_line(teacher):
    cls = CLS.model_copy(update={"teachers": [teacher]})
    assert next_step.for_student(Analytics(intent=Intent.SECTION_SUMMARY.value, section=cls)) is None
