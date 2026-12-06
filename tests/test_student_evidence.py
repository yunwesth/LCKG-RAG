"""Code-written evidence for student answers: number format, bands and every fixed note (concerns 2.1-2.8)."""
from datetime import date
from decimal import Decimal as D

import pytest

from orchestrator.student import evidence as ev
from orchestrator.student.models import StudentRules
from student_tools.models import (
    MissedQuestions,
    QuestionStat,
    SectionMatch,
    SectionSummary,
    Snapshot,
    StandardScores,
    StandardTrend,
    StudentMatch,
    StudentTrend,
    TrendPoint,
)

MP1, MP2, CUR = Snapshot(name="2026-27 MP1", date=date(2026, 11, 13)), Snapshot(name="2026-27 MP2", date=date(2027, 1, 29)), \
    Snapshot(name="Current", date=date(2027, 2, 12))
SNAPS = [MP1, MP2, CUR]
RULES = StudentRules(min_class_size=1)   # the fake classes have 1-3 students; the size rules have their own tests
CLASS = SectionMatch(class_key="gen:HS1-ALG1:3", name="Algebra 1 (3)", teachers=["John Smith0010"], data_section_id=25)
JANE = StudentMatch(id=3, first_name="Jane0003", last_name="Doe0003", grade_level=9)


@pytest.mark.parametrize("value,text", [(D("0.7826"), "78.3%"), (D("0.78250"), "78.3%"), (D(1), "100.0%"),
                                        (D(0), "0.0%"), (D("0.66666"), "66.7%"), (0.5, "50.0%")])
def test_pct_rounds_half_up_to_one_decimal(value, text):
    assert ev.pct(value) == text


@pytest.mark.parametrize("value,band", [(D("0.79996"), "mastered"), (D("0.8"), "mastered"), (D("0.7994"), "near"),
                                        (D("0.6"), "near"), (D("0.5999"), "near"), (D("0.5994"), "not yet")])
def test_band_uses_the_rounded_value_so_the_label_never_contradicts_the_number(value, band):
    assert ev.band(value, RULES) == band


def test_evidence_count_and_little_evidence():
    assert ev.evidence_facts(1, RULES) == (["based on 1 question"], ["little evidence: fewer than 3 questions"])
    assert ev.evidence_facts(2, RULES)[1] == ["little evidence: fewer than 3 questions"]
    assert ev.evidence_facts(3, RULES) == (["based on 3 questions"], [])


def test_nothing_new_since_the_previous_snapshot():
    assert ev.nothing_new(date(2027, 1, 20), SNAPS, CUR) == "nothing new assessed on this standard since 2027-01-29"
    assert ev.nothing_new(date(2027, 1, 29), SNAPS, CUR) is not None
    assert ev.nothing_new(date(2027, 2, 1), SNAPS, CUR) is None
    assert ev.nothing_new(None, SNAPS, CUR) is None


def test_earlier_code_note_with_and_without_a_twin():
    a = StandardScores(code="A.REI.3", description="Solve linear equations (earlier code)", scores=[D(1)], questions=3)
    b = StandardScores(code="A.REI.B.3", description="Solve linear equations", scores=[D(1)], questions=11)
    assert ev.earlier_code_notes([a, b]) == ["A.REI.3 is the earlier code of A.REI.B.3; both are shown as recorded."]
    assert ev.earlier_code_notes([a]) == ["A.REI.3 is marked as an earlier code in the data."]
    assert ev.earlier_code_notes([b]) == []


def test_question_facts_show_full_and_partial_side_by_side_and_never_question_text():
    q = QuestionStat(assessment="Algebra 1 Quiz 2 (Unit 2)", assessment_date=date(2026, 10, 14), question=13,
                     key="Full credit", students=24, full=16, partial=8)
    assert ev.question_facts(q) == ["16 full, 8 partial, 0 wrong, 0 no response of 24", "66.7% of students fully right",
                                    "point-scored question"]
    w = q.model_copy(update={"question": 8, "key": "C", "full": 19, "partial": 0, "wrong": 5, "top_wrong": "A"})
    assert ev.question_facts(w)[-2:] == ["answer key C", "most common wrong answer A"]


def test_one_students_question_facts():
    q = QuestionStat(assessment="Quiz 2", assessment_date=date(2026, 10, 14), question=8, key="C", students=1,
                     wrong=1, top_wrong="A")
    assert ev.student_question_facts(q) == ["answered A", "answer key C"]
    assert ev.student_question_facts(q.model_copy(update={"wrong": 0, "partial": 1, "top_wrong": None}))[0] == "partial credit"
    assert ev.student_question_facts(q.model_copy(update={"wrong": 0, "no_response": 1, "top_wrong": None}))[0] == "no response"
    assert ev.student_question_facts(q.model_copy(update={"top_wrong": None}))[0] == "no credit"


def summary():
    return SectionSummary(standards=[
        StandardScores(code="A.CED.A.1", description="Create equations", scores=[D(1), D("0.9")], questions=8,
                       last_assessed=date(2027, 1, 20)),
        StandardScores(code="S.ID.B.6", description="Represent data on two quantitative variables",
                       scores=[D("0.5"), D(1), D("0.75")], questions=1, last_assessed=date(2026, 11, 2)),
    ])


def test_section_summary_rows_weakest_first_with_notes():
    a = ev.build_section_summary("section_summary", CLASS, summary(), CUR, RULES)
    assert [r.ref for r in a.rows] == [1, 2, 3]
    assert a.rows[0].kind == "subject" and a.rows[0].title == "Algebra 1 (3), teacher John Smith0010"
    assert "3 students" in a.rows[0].facts and "2 standards" in a.rows[0].facts
    weakest = a.rows[1]
    assert weakest.title.startswith("S.ID.B.6 — ") and weakest.cite_id == "section:25/std:S.ID.B.6"
    assert weakest.facts[:2] == ["class average score 75.0% (near)", "3 students"]
    assert not any("lowest" in f for r in a.rows for f in r.facts)   # owner: one student's own score is never shown
    assert "students by band: 1 mastered, 1 near, 1 not yet (of 3)" in weakest.facts and "based on 1 question" in weakest.facts
    assert weakest.notes == ["little evidence: fewer than 3 questions"]
    assert a.notes[0] == "Scores are cumulative since the first school day, up to Current (2027-02-12)."
    assert "mastered 80.0% or more" in a.notes[1]
    assert all("Jane" not in f for r in a.rows for f in r.facts)  # class summaries never name students


def test_row_cap_adds_a_not_shown_note():
    a = ev.build_section_summary("section_summary", CLASS, summary(), CUR, StudentRules(max_rows=1, min_class_size=1))
    assert len(a.rows) == 2 and "1 more standard not shown." in a.notes


def trend():
    def pts(*vals):
        return [TrendPoint(snapshot=s, score=D(v)) for s, v in zip(SNAPS, vals, strict=False)]
    return StudentTrend(standards=[
        StandardTrend(code="HS-ETS1-2", description="Design a solution", section_id=57, section_name="Physics (5)",
                      teacher="Smith0020", points=pts("0.857", "0.667", "0.667"), questions=6,
                      last_assessed=date(2027, 1, 10)),
        StandardTrend(code="A.CED.A.1", description="Create equations", section_id=25, section_name="Algebra 1 (3)",
                      teacher="Smith0010", points=pts("0.857", "0.917", "0.917"), questions=2,
                      last_assessed=date(2027, 2, 1)),
    ])


def test_student_progress_rows_are_cumulative_trends_with_dates():
    a = ev.build_student_progress("student_progress", JANE, trend(), SNAPS, CUR, RULES)
    assert a.rows[0].title == "Jane0003 Doe0003 (id 3, grade 9)"
    physics = a.rows[1]                                                      # lowest latest score first
    assert physics.title.startswith("HS-ETS1-2") and "class Physics (5), teacher Smith0020" in physics.facts
    assert ("2026-27 MP1 (2026-11-13) 85.7% -> 2026-27 MP2 (2027-01-29) 66.7% -> Current (2027-02-12) 66.7%"
            in physics.facts)
    assert "latest score 66.7% (near)" in physics.facts and "change since 2026-27 MP1: down 19.0 points" in physics.facts
    assert physics.notes == ["nothing new assessed on this standard since 2027-01-29"]
    assert a.rows[2].notes == ["little evidence: fewer than 3 questions"]   # assessed after MP2, but only 2 questions
    assert a.notes[0].startswith("Scores are cumulative since the first school day")


def test_section_reteach_names_questions_by_test_and_number_only():
    missed = {"S.ID.B.6": MissedQuestions(code="S.ID.B.6", questions=1, items=[QuestionStat(
        assessment="Algebra 1 Test 3 (Unit 3)", assessment_date=date(2026, 11, 2), question=1, key="C", students=23,
        full=18, wrong=5, top_wrong="B")]),
        "A.CED.A.1": MissedQuestions(code="A.CED.A.1", questions=8, items=[])}
    a = ev.build_section_reteach("reteach", CLASS, summary(), missed, CUR, StudentRules(reteach_standards=2, min_class_size=1))
    kinds = [(r.kind, r.title.split(" — ")[0]) for r in a.rows]
    assert kinds == [("subject", "Algebra 1 (3), teacher John Smith0010"), ("standard", "S.ID.B.6"),
                     ("question", "Algebra 1 Test 3 (Unit 3), question 1"), ("standard", "A.CED.A.1")]
    assert a.rows[2].facts[0] == "18 full, 0 partial, 5 wrong, 0 no response of 23"
    assert "no question on it was missed in this class" in a.rows[3].notes
    assert any("Question texts are not stored" in n for n in a.notes)


def test_student_reteach_uses_the_students_own_answers():
    missed = {("HS-ETS1-2", 57): MissedQuestions(code="HS-ETS1-2", questions=6, items=[QuestionStat(
        assessment="Physics Test 2", assessment_date=date(2026, 12, 1), question=4, key="B", students=1, wrong=1,
        top_wrong="D")])}
    a = ev.build_student_reteach("reteach", JANE, trend(), missed, SNAPS, CUR, StudentRules(reteach_standards=1, min_class_size=1))
    assert [r.kind for r in a.rows] == ["subject", "trend", "question"]
    assert a.rows[2].facts == ["answered D", "answer key B", "tagged HS-ETS1-2"]


def test_rendered_evidence_and_table_carry_every_number_and_note():
    a = ev.build_section_summary("section_summary", CLASS, summary(), CUR, RULES)
    text = ev.render_evidence(a)
    assert "[2] (standard) S.ID.B.6" in text and "note: little evidence" in text and "Scores are cumulative" in text
    table = ev.render_table(a)
    assert "[2] S.ID.B.6" in table and "class average score 75.0% (near)" in table and "little evidence" in table
    for f in a.rows[1].facts:
        assert f in ev.evidence_text(a)


def test_database_text_cannot_carry_links_images_or_markup():
    bad = "Quiz ![x](https://evil.example/p.png) [sign in](//evil.example) <b>now</b> `code` | # *x*"
    clean = ev.plain_data(bad, 200)
    for piece in ("![", "](", "http", "//", "<", ">", "`", "|", "#", "*", "evil.example"):
        assert piece not in clean, piece
    assert ev.plain_data("x" * 500, 40) == "x" * 40
    assert ev.plain_data("Solve f(x) + k — Algebra 1 (3)", 80) == "Solve f(x) + k — Algebra 1 (3)"


def test_question_rows_clean_the_assessment_name_and_the_wrong_answer():
    q = QuestionStat(assessment="Quiz [click](http://evil.example)", assessment_date=date(2026, 10, 14), question=8,
                     key="C", students=24, full=19, wrong=5, top_wrong="![p](//evil.example/x)" + "A" * 100)
    a = ev.build_section_reteach("reteach", CLASS, summary(), {"S.ID.B.6": MissedQuestions(code="S.ID.B.6", questions=1,
                                                                                            items=[q])}, CUR, RULES)
    text = ev.render_table(a)
    assert "http" not in text and "](" not in text and "//" not in text and "A" * 60 not in text


def test_class_size_is_the_largest_number_of_students_on_a_standard():
    assert ev.class_size(summary()) == 3
    assert ev.class_size(SectionSummary(standards=[])) == 0


def test_class_rows_get_the_nothing_new_note_when_given_the_snapshots():
    a = ev.build_section_summary("section_summary", CLASS, summary(), CUR, RULES, snapshots=SNAPS)
    weakest = next(r for r in a.rows if r.title.startswith("S.ID.B.6"))
    assert weakest.notes[0] == "nothing new assessed on this standard since 2027-01-29"   # last assessed 2026-11-02
    without = ev.build_section_summary("section_summary", CLASS, summary(), CUR, RULES)
    assert not any("nothing new" in n for r in without.rows for n in r.notes)


def test_class_reteach_rows_get_the_nothing_new_note_too():
    missed = {"S.ID.B.6": MissedQuestions(code="S.ID.B.6", questions=1, items=[])}
    a = ev.build_section_reteach("reteach", CLASS, summary(), missed, CUR, StudentRules(reteach_standards=1, min_class_size=1),
                                 snapshots=SNAPS)
    assert "nothing new assessed on this standard since 2027-01-29" in a.rows[1].notes


def test_a_recent_assessment_gets_no_nothing_new_note():
    recent = SectionSummary(standards=[StandardScores(code="A.CED.A.1", description="Create equations",
                                                      scores=[D(1)], questions=8, last_assessed=date(2027, 2, 1))])
    a = ev.build_section_summary("section_summary", CLASS, recent, CUR, RULES, snapshots=SNAPS)
    assert not any("nothing new" in n for n in a.rows[1].notes)


# --- owner decision 2026-12-04 (after review): rows with too few students are hidden too ---------------------------
def mixed():
    """A class of 6: one standard scored for all 6, one for only 2 (would identify students)."""
    return SectionSummary(standards=[
        StandardScores(code="A.CED.A.1", description="Create equations", scores=[D(1)] * 5 + [D("0.4")], questions=8,
                       last_assessed=date(2027, 2, 1)),
        StandardScores(code="S.ID.B.6", description="Represent data", scores=[D("0.2"), D(1)], questions=4,
                       last_assessed=date(2027, 2, 1)),
    ])


def test_a_standard_scored_for_too_few_students_is_not_shown_in_a_summary():
    a = ev.build_section_summary("section_summary", CLASS, mixed(), CUR, StudentRules(min_class_size=5))
    assert [r.title.split(" — ")[0] for r in a.rows[1:]] == ["A.CED.A.1"]
    assert "1 standard with fewer than 5 scored students is not shown." in a.notes
    assert "S.ID.B.6" not in ev.render_evidence(a) and "20.0%" not in ev.render_evidence(a)


def test_reteach_skips_a_small_standard_even_if_it_is_the_weakest():
    assert [s.code for s in ev.weakest_standards(ev.reportable(mixed(), StudentRules(min_class_size=5))[0], 3)] \
        == ["A.CED.A.1"]
    missed = {"A.CED.A.1": MissedQuestions(code="A.CED.A.1", questions=8, items=[
        QuestionStat(assessment="Quiz 1", assessment_date=date(2026, 10, 1), question=1, key="B", students=6, full=5,
                     top_wrong="C"),
        QuestionStat(assessment="Quiz 1", assessment_date=date(2026, 10, 1), question=2, key="B", students=3, full=2,
                     top_wrong="C")])}
    a = ev.build_section_reteach("reteach", CLASS, mixed(), missed, CUR, StudentRules(min_class_size=5))
    titles = [r.title for r in a.rows]
    assert not any(t.startswith("S.ID.B.6") for t in titles)
    assert "Quiz 1, question 1" in titles and "Quiz 1, question 2" not in titles   # answered by only 3 students
    assert "1 standard with fewer than 5 scored students is not shown." in a.notes
    assert "Questions answered by fewer than 5 students are not shown." in a.notes


# falsification S1 (R1): the bare-domain filter blanked standard codes such as G.CO.B.6 ("word.co")
@pytest.mark.parametrize("code", ["G.CO.B.6", "G.CO.A.1", "G.IO.A.1", "F.ME.C.3", "S.APP.B.1", "HSG.CO.D.12"])
def test_plain_data_keeps_standard_codes_that_look_like_domains(code):
    assert ev.plain_data(code, 40) == code
    assert ev.plain_data(f"{code} — Geometry", 80) == f"{code} — Geometry"


@pytest.mark.parametrize("bad", ["x.co", "evil.com/path", "evil.co.uk", "https://x.co", "www.x.com", "javascript:alert(1)",
                                 "see evil.io now"])
def test_plain_data_still_removes_real_links(bad):
    clean = ev.plain_data(bad, 80)
    for piece in ("x.co", "evil", "http", "www", "javascript"):
        assert piece not in clean, (bad, clean)


# owner decision 1 (2026-12-05, security review of F1): only a whole standard code written in capitals skips the
# bare-domain filter; a host with a digit label ("evil.com.9") was let through by the first F1 lookahead
@pytest.mark.parametrize("bad", ["evil.com.9", "evil.net.a1.ru", "site.org.2024", "see evil.com.9 now", "foo.org.2",
                                 "example.org.B.1", "evil.co.b6"])
def test_plain_data_removes_hosts_with_a_digit_label(bad):
    clean = ev.plain_data(bad, 80)
    for piece in ("evil", "site", "foo", "example"):
        assert piece not in clean, (bad, clean)


@pytest.mark.parametrize("text", ["G.CO.B.6,", "(G.CO.B.6)", "G.CO.B.6.", "HS-ETS1-2", "6.1.12.GEOGI.12.A", "F.IF.C.7.B"])
def test_plain_data_keeps_codes_next_to_punctuation(text):
    assert ev.plain_data(text, 40) == text


# reviews of decision 1: a code-shaped host in capitals is still a host; in a code the domain-like part is followed by
# a cluster letter and a number (G.CO.B.6; the only such codes in the data are G.CO.A.1 and G.CO.B.6)
@pytest.mark.parametrize("bad", ["EVIL.COM.9", "EVIL.CO.9", "EVIL-X.IO.9", "(EVIL.COM.9)", "G.CO.A.1.COM", "G.CO.A.1.COM.9",
                                 "A.B.IO.2"])
def test_plain_data_removes_hosts_in_capitals(bad):
    clean = ev.plain_data(bad, 80)
    assert not any(t in clean for t in ("EVIL", "COM", "IO")), (bad, clean)

