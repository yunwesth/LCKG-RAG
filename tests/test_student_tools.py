"""StudentTools on a fake reader: class grouping, student lookup, tallies, answer reading (POC A2-A6 rules)."""
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

import pytest

from student_tools.answers import answer_kind
from student_tools.queries import load_sql
from student_tools.tools import StudentTools


@dataclass
class Result:
    rows: list
    truncated: bool = False


@dataclass
class FakeReader:
    """Answers each fixed SQL file with a function of its parameters; records every call."""
    handlers: dict
    calls: list = field(default_factory=list)

    def read(self, query, params=None):
        name = next(n for n in self.handlers if load_sql(n) == query)
        self.calls.append((name, params))
        out = self.handlers[name](params or {})
        return out if isinstance(out, Result) else Result(out)


def row(i, name, source_id, last, has):
    return {"id": i, "name": name, "source_id": source_id, "teacher_first": "John", "teacher_last": last, "has_mastery": has}


# --- classes (A2) ---------------------------------------------------------------------------------
SECTIONS = [
    row(22, "Algebra 1 (1)", "gen:HS1-ALG1:1:T0001", "Smith0001", True),    # co-taught: data on 22
    row(23, "Algebra 1 (1)", "gen:HS1-ALG1:1:T0010", "Smith0010", False),
    row(25, "Algebra 1 (3)", "gen:HS1-ALG1:3:T0010", "Smith0010", True),
    row(149, "Algebra 1 (3)", "gen:HS2-ALG1:3:T0057", "Smith0057", True),
    row(300, "Studio Art", "gen:HS1-ART:1:T0090", "Smith0090", False),     # no assessments at all
    row(400, "Homeroom", "sis-plain-400", "Smith0100", True),              # no :T suffix (3.4 fallback)
]


def tools_for_sections():
    def by_name(p):
        return [r for r in SECTIONS if r["name"].lower() == p["name"].lower()]
    return StudentTools(FakeReader({"section_rows_by_name": by_name}))


def test_same_name_gives_one_match_per_class_with_its_teachers():
    found = tools_for_sections().find_sections("algebra 1 (3)")
    assert [(m.data_section_id, m.teachers) for m in found] == [(25, ["John Smith0010"]), (149, ["John Smith0057"])]


def test_co_taught_class_is_one_match_that_reads_the_data_row_from_either_teacher():
    for teacher in (None, "Smith0010", "john smith0010", "Smith0001"):
        found = tools_for_sections().find_sections("Algebra 1 (1)", teacher=teacher)
        assert len(found) == 1
        assert found[0].data_section_id == 22
        assert found[0].teachers == ["John Smith0001", "John Smith0010"]
        assert found[0].class_key == "gen:HS1-ALG1:1"


def test_teacher_filter_narrows_to_one_class_and_unknown_teacher_finds_none():
    assert [m.data_section_id for m in tools_for_sections().find_sections("Algebra 1 (3)", teacher="Smith0057")] == [149]
    assert tools_for_sections().find_sections("Algebra 1 (3)", teacher="Nobody") == []


def test_class_without_mastery_has_no_data_row_and_missing_suffix_is_its_own_class():
    assert tools_for_sections().find_sections("Studio Art")[0].data_section_id is None
    homeroom = tools_for_sections().find_sections("Homeroom")[0]
    assert (homeroom.class_key, homeroom.data_section_id) == ("row:400", 400)


def test_unknown_class_finds_nothing():
    assert tools_for_sections().find_sections("Algebra 9 (9)") == []


# --- students (A4) --------------------------------------------------------------------------------
STUDENTS = [{"id": i, "first_name": f"Jane{i:04d}", "last_name": f"Doe{i:04d}", "grade_level": 9} for i in range(1, 13)]
TWINS = [{"id": 50, "first_name": "Sam", "last_name": "Lee", "grade_level": 10},
         {"id": 51, "first_name": "Sam", "last_name": "Lee", "grade_level": 11}]


def tools_for_students(people=STUDENTS):
    def by_id(p):
        return [s for s in people if s["id"] == p["n"] or f"2030{s['id']:04d}" == p["t"]]

    def by_full(p):
        return [s for s in people if f"{s['first_name']} {s['last_name']}".lower() == p["t"].lower()]

    def by_part(p):
        def ok(s):
            return all(s["first_name"].lower().startswith(w) or s["last_name"].lower().startswith(w) for w in p["words"])
        hits = [s for s in people if ok(s)]
        return [{**s, "total": len(hits)} for s in hits[: p["cap"]]]

    reader = FakeReader({"students_by_id": by_id, "students_by_full_name": by_full, "students_by_part": by_part})
    return StudentTools(reader), reader


@pytest.mark.parametrize("text", ["Jane0003 Doe0003", "jane0003   DOE0003", "Doe0003", "3", "20300003"])
def test_one_student(text):
    out = tools_for_students()[0].find_students(text, cap=5)
    assert out.outcome == "one" and out.matches[0].id == 3 and out.total == 1


def test_two_to_five_matches_list_them_all():
    out = tools_for_students()[0].find_students("Jane001", cap=5)  # Jane0010, 0011, 0012
    assert out.outcome == "several" and [m.id for m in out.matches] == [10, 11, 12] and out.total == 3


def test_more_than_the_cap_asks_for_a_fuller_name_and_lists_nobody():
    out = tools_for_students()[0].find_students("Jane", cap=5)
    assert out.outcome == "too_many" and out.matches == [] and out.total == 12


def test_duplicate_full_name_is_several_never_a_pick():
    out = tools_for_students(STUDENTS + TWINS)[0].find_students("Sam Lee", cap=5)
    assert out.outcome == "several" and [m.id for m in out.matches] == [50, 51]


@pytest.mark.parametrize("text", ["Jane0003 Deo0003", "99999999", "   "])
def test_not_found(text):
    assert tools_for_students()[0].find_students(text, cap=5).outcome == "none"


def test_like_wildcards_are_escaped_before_the_query():
    tools, reader = tools_for_students()
    assert tools.find_students("Jane0003 D%_", cap=5).outcome == "none"
    words = next(p["words"] for name, p in reader.calls if name == "students_by_part")
    assert words == ["jane0003", "d\\%\\_"]


def test_long_number_is_only_an_sis_id():
    _, reader = tools_for_students()
    StudentTools(reader).find_students("12345678901", cap=5)
    assert reader.calls[-1][1]["n"] == -1 and reader.calls[-1][1]["t"] == "12345678901"


# --- answers (A6) ---------------------------------------------------------------------------------
@pytest.mark.parametrize("value,key,kind", [
    ("C", "C", "full"), ("Full credit", "Full credit", "full"), ("B", "C", "wrong"),
    ("Partial (partial credit)", "Full credit", "partial"), ("Zero (no credit)", "Full credit", "no_credit"),
    ("No response", "C", "no_response"), (None, "C", "no_response"), ("", "C", "no_response"),
    ("Something odd", "Full credit", "wrong"),
])
def test_answer_kind(value, key, kind):
    assert answer_kind(value, key) == kind


# --- summaries and trends (A3, A5) ------------------------------------------------------------------
def test_section_summary_groups_scores_per_standard_in_decimal():
    rows = [
        {"code": "S.ID.B.6", "description": "Represent data", "student_id": s, "score": Decimal(v),
         "questions": 1, "last_assessed": date(2026, 11, 2)}
        for s, v in ((1, "0.5"), (2, "1"), (3, "0.75"))
    ] + [{"code": "A.CED.A.1", "description": "Create equations", "student_id": 1, "score": Decimal("0.9"),
          "questions": 8, "last_assessed": date(2027, 1, 20)}]
    reader = FakeReader({"section_scores": lambda p: Result(rows)})
    out = StudentTools(reader).section_summary(25, snapshot="Current")
    assert reader.calls == [("section_scores", {"section_id": 25, "snapshot": "Current"})]
    by_code = {s.code: s for s in out.standards}
    assert by_code["S.ID.B.6"].scores == [Decimal("0.5"), Decimal(1), Decimal("0.75")]
    assert by_code["S.ID.B.6"].questions == 1 and by_code["A.CED.A.1"].last_assessed == date(2027, 1, 20)
    assert out.truncated is False


def test_a_row_cap_cut_drops_the_standard_it_cut_through():
    """Review M4: rows come ordered by code; the last code may have lost students, so its average would be wrong."""
    rows = [{"code": c, "description": "d", "student_id": s, "score": Decimal("0.5"), "questions": 4,
             "last_assessed": None} for c, s in (("A.CED.A.1", 1), ("A.CED.A.1", 2), ("S.ID.B.6", 1))]
    out = StudentTools(FakeReader({"section_scores": lambda p: Result(rows, truncated=True)})).section_summary(
        25, snapshot="Current")
    assert [s.code for s in out.standards] == ["A.CED.A.1"] and out.truncated is True


def test_a_row_cap_cut_drops_the_last_trend():
    rows = [{"code": c, "description": "d", "section_id": 25, "section_name": "Algebra 1 (3)", "teacher_last": "S",
             "snapshot": n, "snapshot_date": d, "score": Decimal("0.5"), "questions": 4, "last_assessed": None}
            for c, n, d in (("A.CED.A.1", "MP1", date(2026, 11, 13)), ("A.CED.A.1", "MP2", date(2027, 1, 29)),
                            ("S.ID.B.6", "MP1", date(2026, 11, 13)))]
    out = StudentTools(FakeReader({"student_trend": lambda p: Result(rows, truncated=True)})).student_trend(3)
    assert [t.code for t in out.standards] == ["A.CED.A.1"] and out.truncated is True


def test_class_label_uses_the_row_whose_name_matched():
    rows = [{"id": 22, "name": "Algebra 1 (2)", "source_id": "S:22:T1", "teacher_first": "A", "teacher_last": "One",
             "has_mastery": True},
            {"id": 23, "name": "Algebra I (2)", "source_id": "S:22:T2", "teacher_first": "B", "teacher_last": "Two",
             "has_mastery": False}]
    found = StudentTools(FakeReader({"section_rows_by_name": lambda p: rows})).find_sections("Algebra I (2)")
    assert found[0].name == "Algebra I (2)" and found[0].data_section_id == 22


def test_student_trend_groups_points_per_standard_and_class_in_date_order():
    def pt(code, sec, name, snap, d, v):
        return {"code": code, "description": "d", "section_id": sec, "section_name": name, "teacher_last": "Smith0010",
                "snapshot": snap, "snapshot_date": d, "score": Decimal(v), "questions": 4, "last_assessed": date(2026, 12, 1)}
    rows = [pt("HS-ETS1-2", 111, "Engineering Design (4)", "MP1", date(2026, 11, 13), "0.6"),
            pt("HS-ETS1-2", 111, "Engineering Design (4)", "MP2", date(2027, 1, 29), "0.846"),
            pt("HS-ETS1-2", 57, "Physics (5)", "MP1", date(2026, 11, 13), "0.857"),
            pt("HS-ETS1-2", 57, "Physics (5)", "MP2", date(2027, 1, 29), "0.667")]
    out = StudentTools(FakeReader({"student_trend": lambda p: rows})).student_trend(241)
    assert [(t.section_id, [p.score for p in t.points]) for t in out.standards] == [
        (111, [Decimal("0.6"), Decimal("0.846")]), (57, [Decimal("0.857"), Decimal("0.667")])]
    assert out.standards[0].points[1].snapshot.name == "MP2" and out.standards[0].teacher == "Smith0010"


# --- most-missed questions (A6) ---------------------------------------------------------------------
def ans(assessment, d, q, key, value, n):
    return {"assessment": assessment, "assessment_date": d, "question_index": q, "correct_answer": key, "answer": value, "n": n}


QUIZ = date(2026, 10, 14)
MISSED_ROWS = [
    ans("Quiz 2", QUIZ, 8, "C", "C", 19), ans("Quiz 2", QUIZ, 8, "C", "A", 4), ans("Quiz 2", QUIZ, 8, "C", "B", 1),
    ans("Quiz 2", QUIZ, 12, "A", "A", 24),                       # nobody missed it: not listed
    ans("Quiz 2", QUIZ, 13, "Full credit", "Full credit", 16), ans("Quiz 2", QUIZ, 13, "Full credit", "Partial (partial credit)", 8),
    ans("Quiz 2", QUIZ, 5, "A", "A", 21), ans("Quiz 2", QUIZ, 5, "A", "No response", 1), ans("Quiz 2", QUIZ, 5, "A", "C", 2),
]


def test_missed_questions_are_ranked_by_share_fully_right_with_full_and_partial_side_by_side():
    reader = FakeReader({"missed_answers": lambda p: MISSED_ROWS})
    out = StudentTools(reader).missed_questions(25, "A.REI.B.3", snapshot="Current", limit=2)
    assert [i.question for i in out.items] == [13, 8]          # 66.7% then 79.2%; Q5 (87.5%) cut by the limit
    q13, q8 = out.items
    assert (q13.full, q13.partial, q13.wrong, q13.no_response, q13.students, q13.top_wrong) == (16, 8, 0, 0, 24, None)
    assert (q8.full, q8.wrong, q8.top_wrong, q8.key) == (19, 5, "A", "C")
    assert out.truncated is True and out.questions == 4


def test_one_students_missed_questions_use_the_same_tally():
    rows = [ans("Quiz 2", QUIZ, 13, "Full credit", "Partial (partial credit)", 1), ans("Quiz 2", QUIZ, 8, "C", "C", 1)]
    reader = FakeReader({"student_missed_answers": lambda p: rows})
    out = StudentTools(reader).student_missed_questions(3, 25, "A.REI.B.3", snapshot="Current", limit=3)
    assert reader.calls[0][1] == {"student_id": 3, "section_id": 25, "code": "A.REI.B.3", "snapshot": "Current"}
    assert [(i.question, i.partial, i.students) for i in out.items] == [(13, 1, 1)]
    assert out.questions == 2 and out.truncated is False


def test_snapshots():
    rows = [{"name": "MP1", "date": date(2026, 11, 13)}, {"name": "Current", "date": date(2027, 2, 12)}]
    out = StudentTools(FakeReader({"snapshots": lambda p: rows})).snapshots()
    assert [(s.name, s.date) for s in out] == [("MP1", date(2026, 11, 13)), ("Current", date(2027, 2, 12))]


@pytest.mark.parametrize("text", ["²", "①②", "٣"])
def test_non_ascii_digits_are_never_an_id_and_never_crash(text):
    tools, reader = tools_for_students()
    assert tools.find_students(text, cap=5).outcome == "none"
    assert not any(name == "students_by_id" for name, _ in reader.calls)
