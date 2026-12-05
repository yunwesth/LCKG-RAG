"""POC A1: the app_reader role can read the synthetic nv-live DB but cannot change it.

The password comes from PGPASSWORD (libpq reads it), never from this file.
"""
import os
import sys

import psycopg

DSN = os.environ.get(
    "POC_DSN",
    "host=127.0.0.1 port=5433 dbname=nv_live_synthetic user=app_reader",
)

READS = {
    "students": "SELECT count(*) FROM canvas_sync.students",
    "staff": "SELECT count(*) FROM canvas_sync.staff",
    "sections": "SELECT count(*) FROM canvas_sync.sections",
    "assessments": "SELECT count(*) FROM mastery.assessments",
    "standard_mastery": "SELECT count(*) FROM mastery.standard_mastery",
}

# Each should be refused. (label, sql)
WRITES = [
    ("INSERT", "INSERT INTO mastery.standard_areas SELECT * FROM mastery.standard_areas LIMIT 1"),
    ("UPDATE", "UPDATE canvas_sync.students SET last_name = last_name WHERE false"),
    ("DELETE", "DELETE FROM mastery.student_results WHERE false"),
    ("TRUNCATE", "TRUNCATE mastery.student_results"),
    ("CREATE TABLE in mastery", "CREATE TABLE mastery.poc_a1_probe (x int)"),
    ("CREATE TABLE in public", "CREATE TABLE public.poc_a1_probe (x int)"),
    ("CREATE SCHEMA", "CREATE SCHEMA poc_a1_probe"),
]


def main() -> int:
    ok = True
    with psycopg.connect(DSN) as conn:
        cur = conn.cursor()
        # Show the role's attributes: it must not be a superuser or able to create DBs/roles.
        cur.execute(
            "SELECT current_user, rolsuper, rolcreatedb, rolcreaterole FROM pg_roles WHERE rolname = current_user"
        )
        print("role:", cur.fetchone())
        # Reads: one count per key table must succeed.
        for name, sql in READS.items():
            cur.execute(sql)
            print(f"SELECT {name}: {cur.fetchone()[0]}")
        conn.rollback()

        # Writes: each must fail; roll back after each so one error doesn't abort the rest.
        for label, sql in WRITES:
            try:
                cur.execute(sql)
                print(f"FAIL {label}: was allowed (rolled back)")
                ok = False
            except psycopg.Error as e:
                print(f"ok   {label}: refused ({e.sqlstate} {type(e).__name__})")
            finally:
                conn.rollback()

    print("A1 PASS" if ok else "A1 FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
