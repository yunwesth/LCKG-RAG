"""POC A2 + A3: a teacher's sections (co-taught handled) and a section's mastery summary.

Scratch script, not repo code. Read-only (connects as app_reader; password from PGPASSWORD).
A3 is checked against an independent recomputation from raw answers (student_results.responses).
"""
import os
import sys
from collections import defaultdict
from decimal import Decimal

import psycopg

DSN = os.environ.get("POC_DSN", "host=127.0.0.1 port=5433 dbname=nv_live_synthetic user=app_reader")

# --- A2 -------------------------------------------------------------------------------------------
# A co-taught SIS section is one row per teacher; rows share source_id up to ':T<teacher>'.
# Only one row of a pair holds assessments and mastery, so each section is mapped to its "data row".
TEACHER_SECTIONS = """
-- s: every section row plus its SIS key (source_id without the teacher suffix).
-- data_rows: section rows that actually hold mastery. Output: one row per section of the teacher,
-- with school (most common among enrolled students), co-teachers, and the row to read data from.
WITH s AS (
  SELECT sec.*, regexp_replace(sec.source_id, ':T[0-9]+$', '') AS sis
  FROM canvas_sync.sections sec
),
data_rows AS (
  SELECT DISTINCT section_id FROM mastery.standard_mastery
)
SELECT s.id, s.name, c.name AS course, c.subject, sch.name AS school,
       (SELECT count(*) FROM canvas_sync.enrollments e WHERE e.section_id = s.id) AS enrolled,
       ARRAY(SELECT st.first_name || ' ' || st.last_name FROM s s2
             JOIN canvas_sync.staff st ON st.id = s2.teacher_id
             WHERE s2.sis = s.sis AND s2.id <> s.id ORDER BY st.id) AS co_teachers,
       (SELECT s3.id FROM s s3 JOIN data_rows d ON d.section_id = s3.id
        WHERE s3.sis = s.sis ORDER BY (s3.id = s.id) DESC, s3.id LIMIT 1) AS data_section_id
FROM s
JOIN canvas_sync.courses c ON c.id = s.course_id
LEFT JOIN LATERAL (
  SELECT sc.name FROM canvas_sync.enrollments e
  JOIN canvas_sync.students stu ON stu.id = e.student_id
  JOIN canvas_sync.schools sc ON sc.id = stu.school_id
  WHERE e.section_id = s.id GROUP BY sc.name ORDER BY count(*) DESC LIMIT 1
) sch ON true
WHERE s.teacher_id = %s
ORDER BY s.name
"""

# Section by name (optionally + teacher). One result row per class: a co-taught pair is one class
# listing both teachers. Several rows -> the tool asks "which one?"; none -> "not found". Exact,
# case-insensitive match only: a name is never completed or guessed.
SECTION_BY_NAME = """
WITH s AS (
  SELECT sec.*, regexp_replace(sec.source_id, ':T[0-9]+$', '') AS sis
  FROM canvas_sync.sections sec
),
data_rows AS (SELECT DISTINCT section_id FROM mastery.standard_mastery),
-- hit: classes with this exact name (any case), narrowed to the named teacher if one is given.
-- Final select: one row per class with all its teachers and the row that holds its data.
hit AS (
  SELECT DISTINCT s.sis FROM s JOIN canvas_sync.staff st ON st.id = s.teacher_id
  WHERE lower(s.name) = lower(%(name)s)
    AND (%(teacher)s::text IS NULL
         OR lower(st.last_name) = lower(%(teacher)s)
         OR lower(st.first_name || ' ' || st.last_name) = lower(%(teacher)s))
)
SELECT h.sis, min(s.name) AS name,
       array_agg(st.first_name || ' ' || st.last_name ORDER BY st.id) AS teachers,
       (SELECT s3.id FROM s s3 JOIN data_rows d ON d.section_id = s3.id
        WHERE s3.sis = h.sis ORDER BY s3.id LIMIT 1) AS data_section_id
FROM hit h JOIN s ON s.sis = h.sis JOIN canvas_sync.staff st ON st.id = s.teacher_id
GROUP BY h.sis ORDER BY h.sis
"""

# How many section rows share their name with another row (the plan review counted 122 of 248).
REPEATED_NAMES = """
SELECT count(*) FILTER (WHERE n > 1), count(*)
FROM (SELECT count(*) OVER (PARTITION BY name) AS n FROM canvas_sync.sections) x
"""

# Map any section row (e.g. a co-teacher's) to the row of its class that holds the mastery data.
DATA_ROW = """
WITH s AS (SELECT id, regexp_replace(source_id, ':T[0-9]+$', '') AS sis FROM canvas_sync.sections)
SELECT s2.id FROM s s1 JOIN s s2 ON s2.sis = s1.sis
WHERE s1.id = %s AND EXISTS (SELECT 1 FROM mastery.standard_mastery m WHERE m.section_id = s2.id)
ORDER BY (s2.id = s1.id) DESC, s2.id LIMIT 1
"""

# --- A3 -------------------------------------------------------------------------------------------
# Per standard: students, average, lowest score, and how many are under the cut-off; weakest first.
SUMMARY = """
SELECT st.code, st.description, count(*) AS students,
       round(avg(m.mastery_score), 4) AS avg,
       min(m.mastery_score) AS min,
       count(*) FILTER (WHERE m.mastery_score < %(cut)s) AS below
FROM mastery.standard_mastery m
JOIN mastery.standards st ON st.id = m.standard_id
JOIN mastery.snapshots sn ON sn.id = m.run_id
WHERE m.section_id = %(sec)s AND sn.description = %(snap)s
GROUP BY st.code, st.description
ORDER BY avg, st.code
"""

# The stored per-student mastery rows, for the independent check.
STORED = """
SELECT m.student_id, st.code, m.mastery_score
FROM mastery.standard_mastery m
JOIN mastery.standards st ON st.id = m.standard_id
JOIN mastery.snapshots sn ON sn.id = m.run_id
WHERE m.section_id = %(sec)s AND sn.description = %(snap)s
"""

# Raw per-student results with answers, and each question's standard and key.
RAW = """
SELECT r.student_id, a.id, a.max_score, r.score, r.responses
FROM mastery.student_results r
JOIN mastery.assessments a ON a.id = r.assessment_id
JOIN mastery.snapshots sn ON sn.id = r.run_id
WHERE a.section_id = %(sec)s AND sn.description = %(snap)s
"""

QUESTIONS = """
SELECT q.assessment_id, q.question_index, q.standard_code, q.correct_answer
FROM mastery.assessment_questions q
JOIN mastery.assessments a ON a.id = q.assessment_id
WHERE a.section_id = %(sec)s
"""


def recompute(cur, sec, snap):
    """Mastery per (student, code) from raw answers: points earned / points possible.

    Letter questions are worth 1 point (earned only if the answer equals the key). The point-scored
    question ('Full credit' key) is worth max_score - letter questions, and earns score - letter points.
    Returns (result dict, number of results that could not be split this way).
    """
    # Load each assessment's questions: index -> (standard code, answer key).
    qs = defaultdict(dict)
    for aid, idx, code, key in cur.execute(QUESTIONS, {"sec": sec}):
        qs[aid][str(idx)] = (code, key)
    earned, possible = defaultdict(Decimal), defaultdict(Decimal)
    unsplit = 0
    # Walk every student's result and credit points to the standard each question is tagged with.
    for sid, aid, max_score, score, resp in cur.execute(RAW, {"sec": sec, "snap": snap}):
        letters = {i: v for i, v in qs[aid].items() if v[1] != "Full credit"}
        points = [i for i in qs[aid] if i not in letters]
        if len(points) > 1:
            unsplit += 1
            continue
        # Letter questions: 1 point each, earned only for the exact key.
        letter_pts = 0
        for i, (code, key) in letters.items():
            got = 1 if resp.get(i) == key else 0
            letter_pts += got
            if code:
                earned[(sid, code)] += got
                possible[(sid, code)] += 1
        # The one point-scored question gets whatever the total score leaves over.
        for i in points:
            code = qs[aid][i][0]
            if code:
                earned[(sid, code)] += score - letter_pts
                possible[(sid, code)] += max_score - len(letters)
    return {k: earned[k] / possible[k] for k in possible if possible[k]}, unsplit


def main() -> int:
    ok = True
    with psycopg.connect(DSN) as conn:
        cur = conn.cursor()

        # A2: teacher 10 has 3 Algebra 1 sections, one co-taught with teacher 1 (who holds no data rows).
        for tid in (10, 1):
            name = cur.execute("SELECT first_name || ' ' || last_name FROM canvas_sync.staff WHERE id = %s",
                               (tid,)).fetchone()[0]
            print(f"\nA2 teacher {tid} ({name}):")
            for row in cur.execute(TEACHER_SECTIONS, (tid,)).fetchall():
                sid, sname, course, subj, school, enrolled, co, data_sid = row
                note = "" if data_sid == sid else f"  -> data on section {data_sid}"
                print(f"  section {sid:>3} {sname:<15} {school:<12} {enrolled} students"
                      f"  co-teachers={co or '-'}{note}")
                if data_sid is None:
                    ok = False
                    print("    FAIL: no row of this section holds mastery data")

        # A2: section lookup by name, alone and with a teacher. (name, teacher, expected number of classes)
        rep, total = cur.execute(REPEATED_NAMES).fetchone()
        print(f"\nA2 section names: {rep} of {total} rows share a name with another row")
        cases = [
            ("Algebra 1 (3)", None, 2),        # two schools -> "which one?" with teacher names
            ("algebra 1 (3)", "Smith0010", 1),  # name + teacher (last name, any case) -> one class
            ("Algebra 1 (1)", None, 2),        # co-taught in both schools -> each pair is one class
            ("Algebra 1 (1)", "Smith0001", 1),  # the co-teacher's name finds the shared class
            ("Algebra 1", None, 0),            # partial name: not completed -> not found
            ("Algebra 9 (9)", None, 0),        # no such section -> not found
        ]
        # Run each case; the number of classes found decides: 0 not found, 1 answer, 2+ ask which one.
        for name, teacher, want in cases:
            rows = cur.execute(SECTION_BY_NAME, {"name": name, "teacher": teacher}).fetchall()
            verdict = "ok  " if len(rows) == want else "FAIL"
            ok &= len(rows) == want
            what = {0: "not found", 1: "one class"}.get(len(rows), "which one?")
            print(f"  {verdict} {name!r} + {teacher!r}: {len(rows)} -> {what}")
            for sis, sname, teachers, data_sid in rows:
                print(f"         {sname} | teachers: {', '.join(teachers)} | data section {data_sid}")

        # A3 for a co-taught class from both sides: each teacher's row must give the same, non-empty summary.
        print("\nA3 co-taught classes, Current, seen from each teacher's row:")
        for a, b in ((22, 23), (1, 2)):
            res = []
            for sec_row in (a, b):
                data = cur.execute(DATA_ROW, (sec_row,)).fetchone()[0]
                res.append(cur.execute(SUMMARY, {"sec": data, "snap": "Current", "cut": Decimal("0.8")}).fetchall())
            same = res[0] == res[1] and len(res[0]) > 0
            ok &= same
            print(f"  {'ok  ' if same else 'FAIL'} sections {a} and {b}: {len(res[0])} and {len(res[1])} standards, "
                  f"{'identical' if res[0] == res[1] else 'DIFFERENT'}")

        # A3: section 25 = Algebra 1 (3) of teacher 10, Current snapshot.
        # Cut-off 0.8 is a POC assumption, not an owner decision.
        sec, snap, cut = 25, "Current", Decimal("0.8")
        print(f"\nA3 section {sec}, snapshot {snap} (weakest first; below = students under {cut}):")
        for code, _desc, n, avg, mn, below in cur.execute(SUMMARY, {"sec": sec, "snap": snap, "cut": cut}):
            print(f"  {code:<10} avg {avg:.4f}  min {mn:.3f}  students {n}  below {below}")

        # Independent check: every stored row vs the recomputation from raw answers.
        stored = {(s, c): v for s, c, v in cur.execute(STORED, {"sec": sec, "snap": snap})}
        mine, unsplit = recompute(cur, sec, snap)
        diffs = [(k, stored.get(k), mine.get(k)) for k in stored.keys() | mine.keys()
                 if k not in stored or k not in mine or abs(stored[k] - mine[k]) > Decimal("0.00001")]
        print(f"  check: {len(stored)} stored rows, {len(mine)} recomputed, {len(diffs)} differ, "
              f"{unsplit} results not splittable")
        for k, a, b in sorted(diffs)[:10]:
            print(f"    differ {k}: stored={a} recomputed={b}")
        if diffs or unsplit:
            ok = False

        # Show 3 students worked out in full, as the 'hand calculation' the checklist asks for.
        for sid in sorted({s for s, _ in stored})[:3]:
            row = {c: (stored[(sid, c)], mine.get((sid, c))) for s, c in stored if s == sid}
            print(f"  student {sid}: " + ", ".join(f"{c} {a:.4f}/{b:.4f}" for c, (a, b) in sorted(row.items())))

    print("\nA2+A3 PASS" if ok else "\nA2+A3 FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
