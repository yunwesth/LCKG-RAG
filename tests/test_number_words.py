"""number_words.as_digits: counts of students written as words, on the check copy only."""
import pytest

from orchestrator.student.number_words import as_digits


@pytest.mark.parametrize(("text", "expected"), [
    ("Seven students mastered it.", "7 students mastered it."),
    ("On S.ID.B.6, five students are not yet.", "On S.ID.B.6, 5 students are not yet."),
    ("No students mastered S.ID.B.6.", "0 students mastered S.ID.B.6."),
    ("None of the students mastered it.", "0 students mastered it."),
    ("Only one learner is near.", "Only 1 learner is near."),
])
def test_counts_of_students_become_digits(text, expected):
    assert as_digits(text) == expected


@pytest.mark.parametrize("text", [
    "She missed three questions.",                   # counts of questions or standards stay words
    "Two standards need attention.",
    "S.ID.B.6 is one of the weakest standards.",
    "These three students need help.",               # after a determiner: a reference, not a claimed count
    "There is no student data on HS-PS2-4.",         # "no student data" is not a count of students
    "She has no mastered standards in this list.",
    "A.REI.B.3 has one near-miss question.",
    "Eighteen students mastered it.",                # eleven and up are refused by verify_student itself
])
def test_other_number_words_are_left_alone(text):
    assert as_digits(text) == text
