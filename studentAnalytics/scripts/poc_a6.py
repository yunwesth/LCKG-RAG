"""POC A6: question analysis for one assessment, and the most-missed questions for one standard.

Scratch POC script, not repo code. Read-only (connects as app_reader; password from PGPASSWORD).
The SQL below is what the tool would run; each result is checked against an independent tally in Python
from the raw `responses` JSON, and every result's score is checked against how its answers were read.
"""
import os
import sys
from collections import Counter, defaultdict

import psycopg

DSN = os.environ.get("POC_DSN", "host=127.0.0.1 port=5433 dbname=nv_live_synthetic user=app_reader")


def kind(value, key):
    """Classify one answer: full | partial | no_credit | no_response | wrong (DATA_SHAPE.md rules)."""
    if value == "No response":
        return "no_response"
    if value.endswith(" (partial credit)"):
        return "partial"
    if value.endswith(" (no credit)"):
        return "no_credit"
    if value == key:  # the key letter, or 'Full credit' on a point-scored question
        return "full"
    return "wrong"


# Per question of one assessment (Current snapshot): share of each answer kind, and the most common
# wrong letter. Kinds follow the same rules as kind() above.
QUESTION_STATS = """
-- ans: one row per student and question, with the answer classified into a kind.
WITH ans AS (
  SELECT q.question_index, q.standard_code, q.correct_answer, e.v,
         CASE WHEN e.v = 'No response' THEN 'no_response'
              WHEN e.v LIKE '%% (partial credit)' THEN 'partial'
              WHEN e.v LIKE '%% (no credit)' THEN 'no_credit'
              WHEN e.v = q.correct_answer THEN 'full'
              ELSE 'wrong' END AS kind
  FROM mastery.student_results r
  JOIN mastery.snapshots sn ON sn.id = r.run_id AND sn.description = 'Current'
  JOIN mastery.assessment_questions q ON q.assessment_id = r.assessment_id
  CROSS JOIN LATERAL (SELECT r.responses ->> q.question_index::text AS v) e
  WHERE r.assessment_id = %(aid)s
)
-- Count each kind per question; top_wrong is the most frequent wrong answer (ties by letter).
SELECT question_index, standard_code, correct_answer, count(*) AS n,
       count(*) FILTER (WHERE kind = 'full') AS full,
       count(*) FILTER (WHERE kind = 'partial') AS partial,
       count(*) FILTER (WHERE kind IN ('wrong', 'no_credit')) AS wrong,
       count(*) FILTER (WHERE kind = 'no_response') AS no_response,
       (SELECT v FROM ans a2 WHERE a2.question_index = ans.question_index AND a2.kind = 'wrong'
        GROUP BY v ORDER BY count(*) DESC, v LIMIT 1) AS top_wrong
FROM ans GROUP BY question_index, standard_code, correct_answer ORDER BY question_index
"""

# Most-missed questions for one standard in one section (Current): every tagged question of every
# assessment of that section, ranked by the share of students who got it fully right.
MISSED_FOR_STANDARD = """
-- pct_full: share of students whose answer equals the key ('Full credit' included).
SELECT a.name, q.question_index, q.correct_answer, count(*) AS n,
       round(100.0 * count(*) FILTER (WHERE r.responses ->> q.question_index::text = q.correct_answer)
             / count(*), 1) AS pct_full
FROM mastery.assessments a
JOIN mastery.assessment_questions q ON q.assessment_id = a.id
JOIN mastery.student_results r ON r.assessment_id = a.id
JOIN mastery.snapshots sn ON sn.id = r.run_id AND sn.description = 'Current'
WHERE a.section_id = %(sec)s AND q.standard_code = %(code)s
GROUP BY a.name, a.assessment_date, q.question_index, q.correct_answer
ORDER BY pct_full, a.assessment_date, q.question_index
"""

# Raw Current results (all, or one assessment) and every question's standard and key, for the checks.
RAW = """
SELECT r.assessment_id, a.max_score, r.score, r.responses FROM mastery.student_results r
JOIN mastery.assessments a ON a.id = r.assessment_id
JOIN mastery.snapshots sn ON sn.id = r.run_id AND sn.description = 'Current'
WHERE %(aid)s::int IS NULL OR r.assessment_id = %(aid)s
"""
QUESTIONS = "SELECT assessment_id, question_index, standard_code, correct_answer FROM mastery.assessment_questions"


def main() -> int:
    ok = True
    with psycopg.connect(DSN) as conn:
        cur = conn.cursor()
        qs = defaultdict(dict)
        for aid, idx, code, key in cur.execute(QUESTIONS):
            qs[aid][str(idx)] = (code, key)

        # Check 1 (all Current results): reading the answers must explain each score. Letter questions
        # give 1 point when full; the point-scored question must then hold the remaining points:
        # all of them for 'Full credit', none for 'No response', strictly between for partial.
        bad, seen, kinds = 0, 0, Counter()
        for aid, max_score, score, resp in cur.execute(RAW, {"aid": None}):
            seen += 1
            # Split the questions into letter ones and the point-scored one, and count letter points.
            letters = [i for i, (_, k) in qs[aid].items() if k != "Full credit"]
            point_q = [i for i in qs[aid] if i not in letters]
            letter_pts = sum(kind(resp[i], qs[aid][i][1]) == "full" for i in letters)
            for i, (_, k) in qs[aid].items():
                kinds[kind(resp[i], k)] += 1
            # Points left for the point-scored question, and what it is worth.
            rest, worth = score - letter_pts, max_score - len(letters)
            if len(point_q) != 1:
                bad += rest != 0
                continue
            pk = kind(resp[point_q[0]], "Full credit")
            fits = {"full": rest == worth, "no_response": rest == 0, "partial": 0 < rest < worth,
                    "no_credit": rest == 0}.get(pk, False)
            bad += not fits
        ok &= bad == 0
        print(f"Check 1: {seen} Current results; answer kinds {dict(kinds)}; "
              f"{bad} results whose score does not fit how the answers were read")

        # A6 part 1: one assessment, per question (Quiz 2 of Algebra 1 (3): partial and no-response present).
        aid = 178
        rows = cur.execute(QUESTION_STATS, {"aid": aid}).fetchall()
        print(f"\nA6 assessment {aid} (Algebra 1 Quiz 2, section 25), Current:")
        print("  q  standard    key          n  full partial wrong noresp  %full  top wrong")
        # Independent tally in Python from the raw JSON, to compare with the SQL rows.
        tally = defaultdict(Counter)
        wrongs = defaultdict(Counter)
        for _aid, _max, _score, resp in cur.execute(RAW, {"aid": aid}):
            for i, (_, k) in qs[aid].items():
                kd = kind(resp[i], k)
                tally[i][kd] += 1
                if kd == "wrong":
                    wrongs[i][resp[i]] += 1
        # Compare each SQL row with the Python tally; ties for the top wrong answer break by letter.
        for idx, code, key, n, full, partial, wrong, noresp, top in rows:
            t = tally[str(idx)]
            py_top = min(wrongs[str(idx)].items(), key=lambda kv: (-kv[1], kv[0]))[0] if wrongs[str(idx)] else None
            same = (full, partial, wrong, noresp, top) == (t["full"], t["partial"], t["wrong"] + t["no_credit"],
                                                          t["no_response"], py_top)
            ok &= same
            print(f"  {idx:>2} {code or '-':<11} {key:<11} {n:>3} {full:>5} {partial:>7} {wrong:>5} {noresp:>6}"
                  f"  {100 * full / n:5.1f}  {top or '-'}{'' if same else '  FAIL: differs from tally'}")

        # A6 part 2: most-missed questions for the two weakest standards of section 25 (POC 2).
        for code in ("S.ID.B.6", "A.REI.B.3"):
            print(f"\nA6 most-missed questions for {code} in section 25 (Current), lowest % fully right first:")
            for name, idx, key, n, pct in cur.execute(MISSED_FOR_STANDARD, {"sec": 25, "code": code}):
                print(f"  {pct:>5}%  {name}, question {idx} (key {key}, {n} students)")

    print("\nA6 PASS" if ok else "\nA6 FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
