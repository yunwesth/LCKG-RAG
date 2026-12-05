"""Live checks against the synthetic nv-live Postgres (`-m live`). Numbers are the POC A2-A6 results.

    STUDENT_PG_PASSWORD=... .venv/bin/python -m pytest -m live tests/test_student_tools_live.py
"""
from decimal import Decimal

import pytest

from common.errors import StudentDataUnavailable
from common.settings import StudentDbSettings
from student_tools.pg_reader import PgReader
from student_tools.tools import StudentTools

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def reader():
    s = StudentDbSettings()
    if not s.password.get_secret_value():
        pytest.skip("STUDENT_PG_PASSWORD not set")
    r = PgReader(s)
    if not r.ping():
        pytest.skip("student database not reachable")
    return r


@pytest.fixture(scope="module")
def tools(reader):
    return StudentTools(reader)


def test_repeated_class_name_and_teacher_filter(tools):
    found = tools.find_sections("Algebra 1 (3)")
    assert {m.data_section_id for m in found} == {25, 149}
    assert [m.data_section_id for m in tools.find_sections("Algebra 1 (3)", teacher="Smith0010")] == [25]


def test_co_taught_class_reaches_the_data_row(tools):
    found = tools.find_sections("Algebra 1 (1)", teacher="Smith0001")
    assert len(found) == 1 and found[0].data_section_id == 22 and len(found[0].teachers) == 2


def test_section_25_averages_match_poc_2(tools):
    summary = tools.section_summary(25, snapshot="Current")
    by = {s.code: s for s in summary.standards}
    avg = {c: (sum(s.scores) / len(s.scores)).quantize(Decimal("0.0001")) for c, s in by.items()}
    assert avg["S.ID.B.6"] == Decimal("0.7826") and len(by["S.ID.B.6"].scores) == 23
    assert avg["A.REI.B.3"] == Decimal("0.8769") and avg["A.REI.3"] == Decimal("0.8770")
    assert by["S.ID.B.6"].questions == 1 and by["A.REI.B.3"].questions == 11


def test_student_lookup_and_trend(tools):
    assert tools.find_students("Jane0003 Doe0003", cap=5).matches[0].id == 3
    assert tools.find_students("Jane", cap=5).outcome == "too_many"
    trend = tools.student_trend(241)
    physics = next(t for t in trend.standards if t.code == "HS-ETS1-2" and t.section_id == 57)
    assert [str(p.score.quantize(Decimal("0.001"))) for p in physics.points] == ["0.857", "0.667", "0.667"]


def test_most_missed_questions_match_poc_4(tools):
    out = tools.missed_questions(25, "A.REI.B.3", snapshot="Current", limit=2)
    q13 = out.items[0]
    assert (q13.assessment, q13.question, q13.full, q13.partial, q13.students) == ("Algebra 1 Quiz 2 (Unit 2)", 13, 16, 8, 24)
    assert out.questions == 11
    mine = tools.student_missed_questions(3, 25, "A.REI.B.3", snapshot="Current", limit=3)
    assert [(i.question, i.partial) for i in mine.items] == [(13, 1)]


def test_earlier_code_twin_is_in_the_descriptions(tools):
    by = {s.code: s.description for s in tools.section_summary(25, snapshot="Current").standards}
    assert by["A.REI.3"].endswith("(earlier code)")
    assert by["A.REI.3"].removesuffix("(earlier code)").strip() == by["A.REI.B.3"]


def test_writes_are_refused(reader):
    with pytest.raises(StudentDataUnavailable):
        reader.read("CREATE TABLE mastery.x (i int)")
