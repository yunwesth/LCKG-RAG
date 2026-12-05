"""Visible table of the rows a student answer cites (owner decision 2026-12-05, branding/answer-fold-plan.md):
written by code from the same fact strings as the folded table, so it cannot say anything the data does not."""
from __future__ import annotations

import re

from test_student_claims import GOOD, build
from test_student_claims import verify as student_verify

from orchestrator import layout
from orchestrator.state import State, Status
from orchestrator.student.table import cited_table

NUM = re.compile(r"\d+(?:\.\d+)?")
Q = [{"role": "user", "content": "q"}]


def _rows(table: str) -> list[list[str]]:
    lines = [x for x in table.split("\n") if x.startswith("|")]
    return [[c.strip() for c in x.strip("|").split("|")] for x in lines]


def test_class_summary_shows_only_the_cited_standard_rows():
    a = build("class summary")
    t = cited_table(a, [1, 2])
    rows = _rows(t)
    assert rows[0] == ["[n]", "Standard", "Class avg", "Mastered", "Notes"]
    assert set(rows[1]) <= {"---"}
    assert rows[2][:4] == ["[2]", "S.ID.B.6", "78.3% (near)", "18 of 23"]
    assert "little evidence" in rows[2][4] and "nothing new since 2027-01-29" in rows[2][4]
    assert len(rows) == 3


def test_subject_row_alone_gives_no_table():
    assert cited_table(build("class summary"), [1]) is None
    assert cited_table(build("class summary"), [1, 99]) is None


def test_class_reteach_gives_one_table_per_kind():
    a = build("class reteach")
    t = cited_table(a, [1, 2, 3])
    assert t.count("| [n] |") == 2
    q = _rows(t.split("\n\n")[1])
    assert q[0] == ["[n]", "Question", "Standard", "Fully right", "Answers"]
    assert q[2][:4] == ["[3]", "Algebra 1 Test 3 (Unit 3), question 1", "S.ID.B.6", "78.3%"]


def test_student_progress_has_snapshot_columns_in_order_and_the_change():
    a = build("student progress")
    rows = _rows(cited_table(a, [1, 2, 4]))
    assert rows[0] == ["[n]", "Standard", "2026-27 MP1", "2026-27 MP2", "Current", "Change", "Notes"]
    assert rows[2][:6] == ["[2]", "F.IF.C.7.B", "25.0%", "33.3%", "33.3%", "up 8.3 points"]
    assert rows[3][:6] == ["[4]", "F.BF.B.3", "100.0%", "42.9%", "42.9%", "down 57.1 points"]


def test_student_reteach_questions_show_the_answer_and_the_key():
    rows = _rows(cited_table(build("student reteach"), [1, 2, 5]).split("\n\n")[1])
    assert rows[0] == ["[n]", "Question", "Standard", "Their answer", "Key"]
    assert rows[2] == ["[5]", "Algebra 2 Quiz 2 (Unit 2), question 1", "F.IF.C.7.B", "D", "B"]


def test_earlier_code_note_lands_on_its_row():
    a = build("class summary")
    ref = next(r.ref for r in a.rows if r.title.startswith("A.REI.B.3 "))
    row = _rows(cited_table(a, [1, ref]))[2]
    assert "earlier code A.REI.3" in row[-1]


def test_every_number_in_the_table_comes_from_the_cited_rows():
    for label in ("class summary", "class reteach", "student progress", "student reteach"):
        a = build(label)
        refs = [r.ref for r in a.rows][:6]
        by_ref = {r.ref: r for r in a.rows}
        allowed = set()
        for n in refs:
            r = by_ref[n]
            allowed |= set(NUM.findall(" ".join([r.title, *r.facts, *r.notes, *(p.score for p in r.points)])))
        allowed |= set(NUM.findall(" ".join(a.notes)))
        t = cited_table(a, refs) or ""
        body = "\n".join(x for x in t.split("\n") if not x.startswith("| [n]"))  # headers hold snapshot names
        assert set(NUM.findall(re.sub(r"\[\d+\]", "", body))) <= allowed, label  # [n] refs are not data


def test_hostile_text_cannot_break_the_table_or_the_fold():
    a = build("class summary")
    row = a.rows[1]
    bad = row.model_copy(update={"notes": ["a | b\nc <details> `x`"]})
    a = a.model_copy(update={"rows": [a.rows[0], bad, *a.rows[2:]]})
    t = cited_table(a, [1, 2])
    rows = _rows(t)
    assert all(len(r) == 5 for r in rows)
    assert "<" not in t and ">" not in t and "`" not in t and t.count("\n") == 2


def test_fold_puts_the_table_between_the_summary_and_the_next_question():
    label, draft = GOOD[0]
    out = student_verify(label, draft)
    s = layout.fold(State(messages=Q, status=Status.ANSWERED, reply=out["reply"], reply_parts=out["reply_parts"],
                          analytics=build(label)))
    visible = s.reply.split("\n\n<details>")[0]
    table = out["reply_parts"].table
    assert table and visible.index(draft) < visible.index(table) < visible.index("You could ask:")
    assert "| [n] |" not in out["reply"]  # flag off: the reply is unchanged


# --- python review (2026-12-05) -----------------------------------------------------------------------------------
def _poison(a, ref, **upd):
    return a.model_copy(update={"rows": [r.model_copy(update=upd) if r.ref == ref else r for r in a.rows]})


def test_database_text_cannot_render_a_link_or_image():
    a = build("student reteach")
    q = next(r for r in a.rows if r.ref == 5)
    a = _poison(a, 5, title="![x](https://e.co/p.png) **Quiz**",
                facts=["answered [click](javascript:alert(1))", "answer key ![k](http://e.co/k.png)", "tagged _F_#"])
    t = cited_table(a, [1, 5])
    for bad in ("![", "](", "[click", "http", "javascript:", "**", "_F_", "#"):
        assert bad not in t, bad
    assert q.title  # the poisoned copy, not the fixture, was used


def test_class_questions_show_full_partial_wrong_counts_not_a_bare_share():
    rows = _rows(cited_table(build("class reteach"), [1, 3]))
    assert rows[0] == ["[n]", "Question", "Standard", "Fully right", "Answers"]
    assert rows[2][3:] == ["78.3%", "18 full, 0 partial, 5 wrong, 0 no response of 23"]


def test_point_scored_question_shows_that_instead_of_a_dash():
    a = build("student reteach")
    a = _poison(a, 5, facts=["partial credit", "point-scored question", "tagged F.IF.C.7.B"])
    assert _rows(cited_table(a, [1, 5]))[2][-1] == "point-scored question"


def test_same_code_in_two_classes_gets_a_class_column():
    a = build("student progress")
    two = a.rows[2].model_copy(update={"title": a.rows[1].title})   # ref 3 now repeats ref 2's code, other class
    a = a.model_copy(update={"rows": [a.rows[0], a.rows[1], two, *a.rows[3:]]})
    rows = _rows(cited_table(a, [1, 2, 3]))
    assert rows[0][2] == "Class" and rows[2][2] == "Algebra 2 (2)" and rows[3][2] == "U.S. History II (3)"
    assert _rows(cited_table(build("student progress"), [1, 2, 3]))[0][2] != "Class"


def test_duplicate_refs_and_long_cells():
    a = build("class summary")
    assert cited_table(a, [1, 2, 2, 2]).count("| [2] |") == 1
    long = _poison(a, 2, notes=["x" * 300])
    assert "…" in cited_table(long, [1, 2]) and "x" * 120 not in cited_table(long, [1, 2])


def test_long_question_titles_keep_their_question_number():
    a = build("class reteach")
    a = _poison(a, 3, title="A" * 90 + " Test 3 (Unit 3), question 12")
    cell = _rows(cited_table(a, [1, 3]))[2][1]
    assert cell.endswith(", question 12") and "…" in cell and len(cell) <= 60


# --- owner decisions 2026-12-05: caveats visible, caption over the table -----------------------------------------
def _visible(label, draft):
    out = student_verify(label, draft)
    s = layout.fold(State(messages=Q, status=Status.ANSWERED, reply=out["reply"], reply_parts=out["reply_parts"],
                          analytics=build(label)))
    return s.reply.split("\n\n<details>")[0], out


def test_cumulative_note_is_visible_and_not_repeated_in_the_fold():
    from orchestrator.student import evidence as ev
    assert ev.is_visible_note("Scores are cumulative since the first school day, up to Current (2027-02-12).")
    assert ev.is_visible_note("The data was cut at the row limit, so some results may be missing.")
    assert not ev.is_visible_note("Bands: mastered 80.0% or more, near 60.0% up to 80.0%, not yet below 60.0%.")
    visible, out = _visible(*GOOD[0])
    folded = layout.fold(State(messages=Q, status=Status.ANSWERED, reply=out["reply"],
                               reply_parts=out["reply_parts"], analytics=build(GOOD[0][0]))).reply
    assert "Scores are cumulative" in visible and folded.count("Scores are cumulative") == 1


def test_table_has_a_caption_pointing_to_the_full_list():
    from orchestrator.student.table import CAPTION
    visible, _ = _visible(*GOOD[0])
    assert CAPTION in visible and visible.index(CAPTION) < visible.index("| [n] |")
    assert "<" not in CAPTION and "[" not in CAPTION
