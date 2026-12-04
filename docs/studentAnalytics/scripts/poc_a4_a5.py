"""POC A4 + A5: find a student by name or id, then trace their mastery across marking periods.

Scratch POC script, not repo code. Read-only (connects as app_reader; password from PGPASSWORD).
Run from this folder: it reuses the raw-answer recomputation from poc_a2_a3.py as an independent check.
"""
import os
import re
import sys
from decimal import Decimal

import psycopg

from poc_a2_a3 import recompute

DSN = os.environ.get("POC_DSN", "host=127.0.0.1 port=5433 dbname=nv_live_synthetic user=app_reader")
CAP = 5  # most students listed in a "which one?" answer

# --- A4 -------------------------------------------------------------------------------------------
# Lookup order: an id (database id or SIS id in source_id), then an exact full name (any case), then
# a part of a name. A part matches only whole words of the name ("Doe0003") or the start of a word
# ("Jane000"); it is never corrected, so a misspelling gives "not found", never a guessed student.
BY_ID = """
SELECT id, first_name, last_name, grade_level FROM canvas_sync.students
WHERE id = %(n)s OR source_id = 'gen:' || %(t)s
ORDER BY id
"""
BY_FULL_NAME = """
SELECT id, first_name, last_name, grade_level FROM canvas_sync.students
WHERE lower(first_name || ' ' || last_name) = lower(%(t)s)
ORDER BY id
"""
# Every word typed must be the start of the first or last name. LIKE wildcards in the input are escaped.
BY_PART = """
SELECT id, first_name, last_name, grade_level, count(*) OVER () AS total FROM canvas_sync.students s
WHERE (SELECT bool_and(lower(s.first_name) LIKE w || '%%' OR lower(s.last_name) LIKE w || '%%')
       FROM unnest(%(words)s::text[]) AS w)
ORDER BY last_name, first_name, id
LIMIT %(cap)s
"""


def find_student(cur, text):
    """Return ('one' | 'which' | 'none', rows, total)."""
    t = " ".join(text.split())
    # Step 1: a number is an id (database id or SIS id); never a name.
    if t.isdigit():
        rows = cur.execute(BY_ID, {"n": int(t) if len(t) < 9 else -1, "t": t}).fetchall()
        return ("one" if len(rows) == 1 else "which" if rows else "none"), rows, len(rows)
    # Step 2: exact full name.
    rows = cur.execute(BY_FULL_NAME, {"t": t}).fetchall()
    if rows:
        return ("one" if len(rows) == 1 else "which"), rows, len(rows)
    # Step 3: part of a name, word by word, capped.
    words = [re.sub(r"([\\%_])", r"\\\1", w.lower()) for w in t.split()]
    rows = cur.execute(BY_PART, {"words": words, "cap": CAP}).fetchall()
    total = rows[0][4] if rows else 0
    rows = [r[:4] for r in rows]
    return ("one" if total == 1 else "which" if total else "none"), rows, total


# --- A5 -------------------------------------------------------------------------------------------
# One student's mastery per standard and class across every snapshot, in date order. Snapshots are
# cumulative from the first school day, so each point is "so far", not one marking period alone.
TREND = """
SELECT st.code, sec.id AS section_id, sec.name AS section, sn.description AS snapshot, sn.snapshot_date,
       m.mastery_score
FROM mastery.standard_mastery m
JOIN mastery.standards st ON st.id = m.standard_id
JOIN mastery.snapshots sn ON sn.id = m.run_id
JOIN canvas_sync.sections sec ON sec.id = m.section_id
WHERE m.student_id = %(sid)s AND (%(code)s::text IS NULL OR st.code = %(code)s)
ORDER BY st.code, sec.name, sn.snapshot_date
"""
SNAPSHOTS = "SELECT description, snapshot_date FROM mastery.snapshots ORDER BY snapshot_date"


def main() -> int:
    ok = True
    with psycopg.connect(DSN) as conn:
        cur = conn.cursor()

        # A4: each case is (what the teacher typed, expected outcome, expected student id if one).
        print("A4 student lookup:")
        cases = [
            ("Jane0003 Doe0003", "one", 3),     # full name
            ("jane0003   DOE0003", "one", 3),   # any case, extra spaces
            ("Doe0003", "one", 3),              # last name only
            ("3", "one", 3),                    # database id
            ("20300003", "one", 3),             # SIS id (source_id gen:20300003)
            ("Jane000", "which", None),         # start of a name, 9 matches -> capped list
            ("Jane", "which", None),            # very common start -> capped list with a total
            ("Jane0003 Deo0003", "none", None), # misspelled -> not found, no guess
            ("Jane0003 D%", "none", None),      # a wildcard is taken literally
            ("99999999", "none", None),         # unknown id
        ]
        # Run each case: outcome must match, and a single hit must be the expected student.
        for text, want, want_id in cases:
            outcome, rows, total = find_student(cur, text)
            good = outcome == want and (want_id is None or rows[0][0] == want_id)
            ok &= good
            shown = ", ".join(f"{r[1]} {r[2]} (id {r[0]}, grade {r[3]})" for r in rows)
            more = f" ... {total - len(rows)} more" if total > len(rows) else ""
            print(f"  {'ok  ' if good else 'FAIL'} {text!r}: {outcome} [{total}] {shown}{more}")

        # A5: snapshot dates, then one student's trend for one standard and the full trend for another.
        snaps = cur.execute(SNAPSHOTS).fetchall()
        print("\nA5 snapshots (cumulative from the first school day): "
              + ", ".join(f"{d} ({dt})" for d, dt in snaps))
        for sid, code in ((3, "A.CED.A.1"), (241, "HS-ETS1-2")):
            rows = cur.execute(TREND, {"sid": sid, "code": code}).fetchall()
            print(f"  student {sid}, {code}:")
            # Group the rows per class so a standard taught in two classes is shown once per class.
            by_class = {}
            for c, sec_id, sec, snap, dt, score in rows:
                by_class.setdefault((sec_id, sec), []).append((dt, snap, score))
            # Each class's points must be in date order with no repeated snapshot.
            for (sec_id, sec), pts in by_class.items():
                dates = [p[0] for p in pts]
                ordered = dates == sorted(dates) and len(set(dates)) == len(dates)
                ok &= ordered
                print(f"    {sec} (section {sec_id}): "
                      + " -> ".join(f"{snap} {dt} {score:.3f}" for dt, snap, score in pts)
                      + ("" if ordered else "  FAIL: not in date order"))
            if sid == 241:
                ok &= len(by_class) == 2  # the standard is in two classes: shown once per class

        # Independent check: every snapshot's stored mastery for section 25 vs a recomputation from raw
        # answers, so the trend points (not only Current) are right.
        print("\nA5 check, section 25 (Algebra 1 (3)), every snapshot vs raw answers:")
        for snap, _dt in snaps:
            stored = {(s, c): v for s, c, v in cur.execute(
                "SELECT m.student_id, st.code, m.mastery_score FROM mastery.standard_mastery m "
                "JOIN mastery.standards st ON st.id = m.standard_id JOIN mastery.snapshots sn ON sn.id = m.run_id "
                "WHERE m.section_id = 25 AND sn.description = %s", (snap,))}
            # Recompute from raw answers and compare every (student, standard) value.
            mine, unsplit = recompute(cur, 25, snap)
            diffs = [k for k in stored.keys() | mine.keys()
                     if k not in stored or k not in mine or abs(stored[k] - mine[k]) > Decimal("0.00001")]
            ok &= not diffs and not unsplit
            print(f"  {'ok  ' if not diffs else 'FAIL'} {snap}: {len(stored)} stored, {len(mine)} recomputed, "
                  f"{len(diffs)} differ")

    print("\nA4+A5 PASS" if ok else "\nA4+A5 FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
