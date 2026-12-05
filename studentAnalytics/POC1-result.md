# POC 1 (A1) result: read-only access to student data

[English](#english) · [한국어](#한국어)

Checklist: [student-analytics-poc.md](student-analytics-poc.md) (A1)

---

## English

**Result: PASS** (2026-12-04)

**Rechecked against the updated plan (2026-12-04): still valid.** A1's test and pass criteria did not change, and the
script was rerun (PASS). The new "one super account sees all data" decision is about what the *tool* shows; the
database connection stays the read-only `app_reader` role, so this result is unaffected. The plan's driver decision
(psycopg 3, fixed read-only SQL, no ORM) matches what this POC used.

### Question
Can the agent read the student database through a role that cannot change it?

### Pass criteria (from the checklist)
Connect from Python as `app_reader`; SELECT works, INSERT is refused.

### Setup
| Item | Value |
|---|---|
| Database | Docker `nvsyn-postgres` (postgres:16), `127.0.0.1:5433`, db `nv_live_synthetic` (synthetic data) |
| Role | `app_reader`, created with `demo-synthetic-database/stack/roles.sql` (the same file and default password that `run.sh` uses; see `SYN_APP_READER_PASSWORD` there). It did not exist before: only the schema and data had been loaded. |
| Grants | `CONNECT` on the database, `USAGE` on schemas `canvas_sync` and `mastery`, `SELECT` on all their tables (also future tables) |
| Client | Python, `psycopg` 3.3.9 in a scratch venv (not added to the project) |
| Script | [scripts/poc_a1.py](scripts/poc_a1.py), also shown at the end of the English section |

### What was tested
1. Role attributes: superuser, create database, create role.
2. Reads: a row count from five key tables.
3. Writes: seven change attempts, each in its own transaction and rolled back, so even an unexpected success would change nothing.

### Results
Role attributes: not superuser, cannot create databases, cannot create roles.

| Read | Rows |
|---|---|
| `canvas_sync.students` | 960 |
| `canvas_sync.staff` | 94 |
| `canvas_sync.sections` | 248 |
| `mastery.assessments` | 1,840 |
| `mastery.standard_mastery` | 89,822 |

| Write attempt | Result |
|---|---|
| INSERT into `mastery.standard_areas` | refused (42501 insufficient privilege) |
| UPDATE `canvas_sync.students` | refused (42501) |
| DELETE from `mastery.student_results` | refused (42501) |
| TRUNCATE `mastery.student_results` | refused (42501) |
| CREATE TABLE in `mastery` | refused (42501) |
| CREATE TABLE in `public` | refused (42501) |
| CREATE SCHEMA | refused (42501) |

Checked afterwards as admin: no `poc_a1_probe` table or schema exists.

### What this means for the tool
- The student tool can connect as `app_reader`. The database itself enforces read-only access, so unlike Neo4j (Community has no read-only users) no code guard is needed to stop writes. A guard can still limit query time and size.
- The counts match the synthetic data description (960 students, 94 staff, 1,840 assessments).

### Open points
- The real tool needs a Postgres driver in the project: decided, `psycopg` 3 (plan review, 2026-12-04).
- The tool must read the `app_reader` password from `.env`, never from code.
- Undo the role, if ever needed (as admin): `DROP OWNED BY app_reader; DROP ROLE app_reader;`

### Next
A2 + A3: find a teacher's sections, then summarise one section.

### How to rerun
```bash
python3 -m venv /tmp/pocvenv && /tmp/pocvenv/bin/pip install "psycopg[binary]"
PGPASSWORD='<app_reader password>' /tmp/pocvenv/bin/python poc_a1.py
```

```python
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
```

---

## 한국어

**결과: 통과** (2026-12-04)

**바뀐 계획으로 다시 확인 (2026-12-04): 여전히 유효.** A1의 확인 방법과 통과 기준은 바뀌지 않았고, 스크립트를 다시
실행했습니다 (통과). 새 결정 "슈퍼 계정 하나가 모든 데이터를 봄"은 *도구*가 보여주는 범위에 관한 것이고, 데이터베이스
접속은 계속 읽기 전용 `app_reader` 역할이므로 이 결과에 영향이 없습니다. 계획의 드라이버 결정(psycopg 3, 고정된 읽기
전용 SQL, ORM 없음)도 이 POC에서 쓴 방식과 같습니다.

### 질문
에이전트가 데이터를 바꿀 수 없는 역할로 학생 데이터베이스를 읽을 수 있는가?

### 통과 기준 (체크리스트)
Python에서 `app_reader`로 접속; SELECT는 되고 INSERT는 거부됨.

### 준비
| 항목 | 값 |
|---|---|
| 데이터베이스 | Docker `nvsyn-postgres` (postgres:16), `127.0.0.1:5433`, db `nv_live_synthetic` (합성 데이터) |
| 역할 | `app_reader`, `demo-synthetic-database/stack/roles.sql`로 생성 (`run.sh`와 같은 파일, 같은 기본 비밀번호; `SYN_APP_READER_PASSWORD` 참고). 이전에는 없었음: 스키마와 데이터만 적재되어 있었음. |
| 권한 | 데이터베이스 `CONNECT`, 스키마 `canvas_sync`·`mastery` `USAGE`, 모든 테이블 `SELECT` (앞으로 생길 테이블 포함) |
| 클라이언트 | Python, 임시 venv의 `psycopg` 3.3.9 (프로젝트에는 추가하지 않음) |
| 스크립트 | 일회용 스크립트, 영어 섹션 끝에 있음 |

### 확인한 것
1. 역할 속성: 슈퍼유저, 데이터베이스 생성, 역할 생성 권한.
2. 읽기: 주요 테이블 5개의 행 수.
3. 쓰기: 변경 시도 7개, 각각 별도 트랜잭션에서 실행 후 롤백 (예상과 달리 성공해도 아무것도 바뀌지 않음).

### 결과
역할 속성: 슈퍼유저 아님, 데이터베이스 생성 불가, 역할 생성 불가.

| 읽기 | 행 수 |
|---|---|
| `canvas_sync.students` | 960 |
| `canvas_sync.staff` | 94 |
| `canvas_sync.sections` | 248 |
| `mastery.assessments` | 1,840 |
| `mastery.standard_mastery` | 89,822 |

| 쓰기 시도 | 결과 |
|---|---|
| `mastery.standard_areas`에 INSERT | 거부 (42501 권한 부족) |
| `canvas_sync.students` UPDATE | 거부 (42501) |
| `mastery.student_results` DELETE | 거부 (42501) |
| `mastery.student_results` TRUNCATE | 거부 (42501) |
| `mastery`에 CREATE TABLE | 거부 (42501) |
| `public`에 CREATE TABLE | 거부 (42501) |
| CREATE SCHEMA | 거부 (42501) |

이후 관리자로 확인: `poc_a1_probe` 테이블이나 스키마는 남아 있지 않음.

### 도구에 주는 의미
- 학생 도구는 `app_reader`로 접속하면 됩니다. 읽기 전용은 데이터베이스가 직접 강제하므로, Neo4j(Community에는 읽기 전용 사용자가 없음)와 달리 쓰기를 막는 코드 가드가 필요 없습니다. 쿼리 시간과 크기를 제한하는 가드는 여전히 둘 수 있습니다.
- 행 수가 합성 데이터 설명과 일치합니다 (학생 960, 교직원 94, 평가 1,840).

### 남은 점
- 실제 도구에는 프로젝트에 Postgres 드라이버가 필요합니다: `psycopg` 3로 결정됨 (계획 검토, 2026-12-04).
- 도구는 `app_reader` 비밀번호를 코드가 아니라 `.env`에서 읽어야 합니다.
- 필요하면 역할 되돌리기 (관리자로): `DROP OWNED BY app_reader; DROP ROLE app_reader;`

### 다음
A2 + A3: 교사의 반을 찾고, 그중 한 반을 요약.
