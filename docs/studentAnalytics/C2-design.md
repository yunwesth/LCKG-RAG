# POC C2 design draft: the student path in the orchestrator

[English](#english) · [한국어 요약](#한국어-요약)

Checklist: [student-analytics-poc.md](student-analytics-poc.md) (C2) · Concerns and fixes: [POC-A-concerns-plan.md](POC-A-concerns-plan.md)
Status: **approved by the owner** (2026-12-04): design accepted and open questions 1-5 decided as recommended. No code has been written yet.
Drafted with the `ecc:planner` agent from the POC reports, the POC scripts and the current code; the main claims about
the code were rechecked by hand.

---

## English

### Overview
Student questions get their own branch after Understand:
`resolve_subject -> fetch_analytics -> synthesize_student -> verify_student`.
Code builds every number, note and table row. The model writes only a short summary that cites `[n]`. A separate
verify function checks the summary: citations, links, codes, and that every number appears in the evidence.

KG Resolve, Retrieve, Synthesize, Verify, the Cypher guard and `kg_tools` do not change. Existing files that change get
small additions only: 3 intents and 3 fields, one routing edge, one memory guard, one progress line, wiring, settings,
and the boundary test.

### 1. Packages and Protocols

#### 1.1 New package `student_tools/` (data layer, next to `kg_tools/`)
It may import only `common`. It never imports `kg_tools`; the KG link for B happens in the orchestrator.

| File | Contents |
|---|---|
| `student_tools/pg_reader.py` | `PgReader(settings)`: the only file that imports `psycopg`. `read(query, params)`. One short connection per call with `read_only = True`, options `default_transaction_read_only=on` and `statement_timeout`, plus `connect_timeout`. `fetchmany(row_limit + 1)` sets `truncated`. Any `psycopg.Error` becomes `StudentDataUnavailable` (type logged only). `ping()` for readiness. |
| `student_tools/queries.py` | `load_sql(name)`, same pattern as `kg_tools/queries.py`. |
| `student_tools/sql/*.sql` | Fixed, parameterised SELECT/WITH files (table 1.3). |
| `student_tools/answers.py` | `answer_kind(value, key)` -> full / partial / no_credit / no_response / wrong (`poc_a6.kind()` moved into Python so it is testable). |
| `student_tools/models.py` | Pydantic result models with raw numbers only (`Decimal`, `date`), never formatted text. |
| `student_tools/tools.py` | `StudentTools(reader, settings)` implements `StudentData`: co-taught class key, lookup outcome, tallies. Unit-testable with a fake reader. |

#### 1.2 Models (`student_tools/models.py`)
```python
class Snapshot(BaseModel): name: str; date: date                      # "2026-27 MP1", 2026-11-13
class SectionMatch(BaseModel):
    class_key: str                     # source_id without ":T<id>", or "row:<id>" when there is no suffix (3.4 fallback)
    name: str; teachers: list[str]; data_section_id: int | None   # None = no row of the class holds mastery
class StudentMatch(BaseModel): id: int; first_name: str; last_name: str; grade_level: str | None
class StudentLookup(BaseModel):
    outcome: Literal["one", "several", "too_many", "none"]; matches: list[StudentMatch]; total: int
class StandardScores(BaseModel):
    code: str; description: str | None
    scores: list[Decimal]              # one per student; average, lowest and bands are computed from these
    questions: int                     # tagged questions up to the snapshot date ("based on N questions")
    last_assessed: date | None         # latest assessment on this code in this class ("nothing new since MP2")
class SectionSummary(BaseModel):
    section: SectionMatch; snapshot: Snapshot; standards: list[StandardScores]; truncated: bool
class TrendPoint(BaseModel): snapshot: Snapshot; score: Decimal
class StandardTrend(BaseModel):
    code: str; description: str | None; section_id: int; section_name: str
    points: list[TrendPoint]; questions: int; last_assessed: date | None
class StudentTrend(BaseModel): student: StudentMatch; standards: list[StandardTrend]; truncated: bool
class QuestionStat(BaseModel):
    assessment: str; assessment_date: date; question: int; students: int
    full: int; partial: int; wrong: int; no_response: int; top_wrong: str | None
class MissedQuestions(BaseModel): code: str; items: list[QuestionStat]; truncated: bool
```

#### 1.3 SQL files and the proven POC queries
| SQL file | Based on | Change from the POC |
|---|---|---|
| `section_rows_by_name.sql` | `poc_a2_a3.SECTION_BY_NAME` | Returns raw rows (id, name, source_id, teacher names, has_mastery); exact name, any case. Class grouping, teacher filter and data-row choice move to `StudentTools.find_sections`, so 3.4 and its fallback are tested on fakes. |
| `snapshots.sql` | `poc_a4_a5.SNAPSHOTS` | Unchanged. |
| `students_by_id.sql`, `students_by_full_name.sql`, `students_by_part.sql` | `poc_a4_a5` | Unchanged; LIKE escaping stays in Python. The `gen:` SIS prefix is a demo assumption, like 3.4. |
| `section_scores.sql` | `poc_a2_a3.STORED` + `mastery.standards.description` | Per (student, code) rows for one data section and snapshot, plus per-code `questions` and `last_assessed`. Averages computed in Python with Decimal; must still match POC 2 (0.7826 / 0.8769 / 0.8770). |
| `student_trend.sql` | `poc_a4_a5.TREND` | Adds description, questions and last_assessed per (code, section). |
| `missed_answers.sql` | `poc_a6` | Raw answer counts for one section, code and snapshot; Python tallies with `answer_kind`, so full, partial, wrong and no response sit side by side. |
| `student_missed_answers.sql` | new, not proven | The same for one student's own answers (decision 1); check live first. |

Every `.sql` file gets a static test: starts with SELECT/WITH, one statement, no write keywords. The read-only DB role
stays the real guard.

#### 1.4 Protocols
- `common/protocols.py` (addition): `SqlReader.read(query, params) -> ReadResult` (reuses the existing `ReadResult`).
- `orchestrator/student/ports.py` (new; same precedent as `orchestrator/ports.py::KnowledgeTools`, because it returns
  `student_tools` models that `common` may not import):
  ```python
  class StudentData(Protocol):
      def snapshots(self) -> list[Snapshot]: ...
      def find_sections(self, name: str, *, teacher: str | None = None) -> list[SectionMatch]: ...
      def find_students(self, text: str, *, cap: int) -> StudentLookup: ...
      def section_summary(self, data_section_id: int, *, snapshot: str) -> SectionSummary: ...
      def student_trend(self, student_id: int) -> StudentTrend: ...
      def missed_questions(self, data_section_id: int, code: str, *, snapshot: str, limit: int) -> MissedQuestions: ...

  class KgLinker(Protocol):   # slot for B; no implementation in the demo
      def link(self, codes: Sequence[str]) -> dict[str, list[KgLink]]: ...
  ```
- Access control later: a wrapper that implements `StudentData` with a viewer scope. Nodes and graph do not change.

### 2. Understand and routing

#### 2.1 `orchestrator/state.py` (additions only)
- `Intent`: `SECTION_SUMMARY`, `STUDENT_PROGRESS`, `RETEACH`.
- `Understanding`: `section`, `student`, `teacher` (all `str | None`).
- `State`: one field `analytics: Analytics | None` (type in `orchestrator/student/models.py`).

#### 2.2 `orchestrator/understand.py`
- `SCHEMA`: add `section`, `student`, `teacher` as string-or-null, all required.
- `SYSTEM`: the `prerequisites` bullet today includes "where a student is weak in relation to a topic". That phrase
  must move, or student questions go down the KG path. Proposed intent text:
  ```
  - intent: "prerequisites" if they ask what must be learned before a standard, topic or lesson; "lookup" if they only
    ask what a standard or lesson is; "section_summary" if they ask how a class or section is doing; "student_progress"
    if they ask how one named student is doing or how that student changed over time; "reteach" if they ask what to
    reteach or review for a class or a student; "chat" for small talk only (...unchanged...); anything else is "unsupported".
  - section: the class name exactly as written, e.g. "Algebra 1 (3)", or null. Copy it; never complete or correct it.
  - student: the student's name or id exactly as written, or null. Copy it; never complete or correct it.
  - teacher: a teacher name written with the class, e.g. "Smith0010", or null.
  ```
  The rest of `SYSTEM` stays. Because the curriculum prompt changes, the 51-case gate must be rerun.
- `understand()`: the blank-to-null loop also covers the three new fields.

#### 2.3 `orchestrator/graph.py`
- `build_graph(..., student=None, linker=None)`. Student data is wrapped in `TracedTools`; the student nodes go
  through the same `_timed(traced_node(...))` loop, so timing, Langfuse spans and audit steps work unchanged.
- The student nodes are always added; with `student=None`, `resolve_subject` replies "Student data is not connected".
- The `understand` edge becomes: chat if small talk, else `resolve_subject` if a student intent, else `resolve`.
  Curriculum and small-talk branches are unchanged.
- `wire_student_edges(g)` (in `orchestrator/student/path.py`) adds the student edges, so later student changes stay
  out of `graph.py`.
- `Pipeline.__init__` gets `student=None, linker=None`. `Pipeline.run` skips the memory write for student runs (5.4).

#### 2.4 Node sequence and where a run ends
```
START -> understand -> (student intent) -> resolve_subject -> fetch_analytics -> [link_kg: B, later] -> synthesize_student -> verify_student -> END
```
| Node | Ends the run when | Status | Fixed reply (code-written) |
|---|---|---|---|
| `resolve_subject` | student data not configured | UNSUPPORTED | "Student data is not connected." |
| | student intent but no class or student given, or the name is not in the conversation text | CLARIFY | "Which class (with its teacher) or which student do you mean?" |
| | class: 0 found | NOT_FOUND | "I could not find a class named X." |
| | class: 2 or more | CLARIFY | "Which one? 1. Algebra 1 (3), Smith0010 2. Algebra 1 (3), Smith0057. Ask again with the teacher's name." |
| | student: none | NOT_FOUND | "No student matches X." (no guess) |
| | student: 2-5 (incl. duplicate full names) | CLARIFY | numbered "Name (id N, grade G)" plus "ask again with the id" |
| | student: more than 5 | CLARIFY | "N students match; please give the full name or id." (D2) |
| | database unavailable | REFUSED | existing `messages.unavailable()` |
| `fetch_analytics` | class has no data, or no standards in the snapshot | NOT_FOUND | "No assessments are recorded for Algebra 1 (3) (Smith0010)." (2.7) |
| | class (summary or reteach) has fewer students with mastery data than `STUDENT_MIN_CLASS_SIZE` (5) | REFUSED | "... has fewer than 5 students with mastery data, so I do not show a class summary for it, to protect student privacy. You can ask about one student in it by name instead." (owner, 2026-12-04) |
| `verify_student` | a check fails | REFUSED | existing `messages.refused()` |

- Fixed replies skip Verify, so every database name in them passes an allowlist (letters, digits, space, `()'.-`);
  anything else becomes "that class" / "that student" (same idea as `messages.not_in_jurisdiction`).
- Database errors are caught inside the student nodes; `Pipeline.run` does not change for that.
- The names must appear in the conversation text Understand saw, so they are copied, never invented.
- Choosing by number ("the second one") is not supported, as on the KG path; demo questions name the teacher.

### 3. Evidence and code-written notes

#### 3.1 `orchestrator/student/models.py`
```python
class StudentRow(BaseModel):
    ref: int                                  # the [n] the answer may cite; [1] = the class or student
    kind: Literal["subject", "standard", "trend", "question"]
    cite_id: str                              # e.g. "section:25", "section:25/std:S.ID.B.6"
    title: str                                # e.g. "S.ID.B.6 — Represent data on two quantitative variables..."
    facts: list[str]                          # pre-formatted, e.g. "average 78.3%", "23 students"
    notes: list[str] = []                     # per-row fixed notes
    kg: list[KgLink] = []                     # slot for B; always empty in the demo
class Analytics(BaseModel):
    intent: Intent
    subject: SectionMatch | StudentMatch | None = None
    snapshot: Snapshot | None = None
    snapshots: list[Snapshot] = []
    rows: list[StudentRow] = []
    notes: list[str] = []                     # global fixed notes, shown verbatim
    truncated: bool = False
```

#### 3.2 Who writes what (`orchestrator/student/evidence.py`, pure functions)
| Concern | Function | Text written by code |
|---|---|---|
| 2.8 numbers | `pct()` | Half-up, 1 decimal: 0.7826 -> "78.3%". Counts are integers, dates ISO. |
| D1 bands | `band()` | Uses the rounded value, so "80.0%" is never "near". Order: lowest average first, then code. |
| 2.1 cumulative | `cumulative_note()` | "Scores are cumulative since the first school day, up to Current (2027-02-12)." Trend: "MP1 (2026-11-13) 85.7% -> MP2 (2027-01-29) 66.7% -> Current (2027-02-12) 66.7%". |
| 2.2 nothing new | `nothing_new()` | Last assessment on or before the MP2 date -> "nothing new assessed since 2027-01-29" (date read from the data). |
| 2.3 / D4 | `evidence_note()` | "based on N questions"; fewer than 3 adds "little evidence". |
| 2.4 | `question_facts()` | "16 full, 8 partial, 0 wrong, 0 no response of 24"; "most common wrong answer B". |
| 2.5 | reteach builder | Questions named only "Algebra 1 Quiz 2, question 4"; content only from the standard description. |
| 2.6 / D3 | `earlier_code_notes()` | "(earlier code)" description with a twin whose description matches -> "A.REI.3 is the earlier code of A.REI.B.3"; no twin -> "A.REI.3 is marked as an earlier code". Both rows kept. Twin rule to be checked live. |
| 2.7 | `fetch_analytics` | The NOT_FOUND reply above, never an empty table. |
| truncation | `fetch_analytics` | "N more standards not shown." |

- Section summaries are aggregates only: no student names (decision 4).
- One builder per intent in a registry (`BUILDERS`); a fourth question type is a new builder, intent and eval cases.
- Reteach for a class: the weakest 3 standards, each with up to 3 most-missed questions (both from settings).

#### 3.3 Why the model cannot drop a note
Same pattern as `State.preamble` / `appendix` (the aligned-standard note in `synthesize.make_synthesize`):
- `preamble`: global notes, verbatim.
- `draft`: the model text only; `verify_student` judges this alone.
- `appendix`: a code-written table, one line per row with `[n]`, title, facts and notes. Every number and note reaches
  the screen whatever the model writes.

`synthesize_student` has its own system prompt: use only the numbered evidence; copy numbers exactly, including `%`;
never compute, round or combine numbers; cite `[n]` after each claim, first sentence names `[1]`; no teaching
activities beyond the standard description; no links; English. It reuses `synthesize.clean_draft` (not edited).

### 4. Verify for student answers
`orchestrator/student/verify.py::verify_student` is a new node; `orchestrator/verify.py` is not edited. Checks in
order (any failure -> REFUSED with `verify_reason`):
1. At least one citation and enough prose (`MIN_PROSE`).
2. Every cited `[n]` is a row in `analytics.rows`.
3. No leftover `<think` and no link.
4. **Numbers:** with citations removed, every number token (`78.3%`, `24`, `3`) must be in the evidence text (titles,
   facts, notes, snapshot names and dates). Codes such as `A.REI.B.3` and names such as `Jane0003` are not read as
   numbers. `78%` against `78.3%` fails, as intended. Not caught: numbers written as words, and a right number in the
   wrong place (C3 measures this).
5. **Codes:** every code-like token (`A.REI.B.3`, `HS-ETS1-2`) must be in the evidence.
6. Reply = preamble + draft + appendix + "Sources:" (one line per cited row) + "Student data: synthetic nv-live,
   snapshot Current (2027-02-12)".

It imports `_cited`, `_REF`, `_URL`, `MIN_PROSE` from `orchestrator.verify`. If importing private names is not
wanted, the alternative is a rename in `verify.py` with no behaviour change.

### 5. Settings, tracing, audit, memory

#### 5.1 Settings (`common/settings.py`: `StudentDbSettings`)
| `.env` name | Default | Note |
|---|---|---|
| `STUDENT_DB_ENABLED` | `false` | Off: student questions get "not connected". |
| `STUDENT_PG_HOST` / `_PORT` / `_DATABASE` / `_USER` | `127.0.0.1` / `5433` / `nv_live_synthetic` / `app_reader` | |
| `STUDENT_PG_PASSWORD` | empty | `.env` only; `.env.example` lists the name. |
| `STUDENT_PG_STATEMENT_TIMEOUT_MS` | `5000` | |
| `STUDENT_PG_CONNECT_TIMEOUT_S` | `5` | |
| `STUDENT_PG_ROW_LIMIT` | `2000` | A class is about 24 students x 11 standards. |
| `STUDENT_SNAPSHOT_CURRENT` | `Current` | Data vocabulary, not code. |
| `STUDENT_BAND_MASTERED` / `STUDENT_BAND_NEAR` | `0.8` / `0.6` | D1 |
| `STUDENT_LITTLE_EVIDENCE_MIN` | `3` | D4 |
| `STUDENT_MAX_CANDIDATES` | `5` | D2 |
| `STUDENT_MAX_ROWS` / `STUDENT_RETEACH_STANDARDS` / `STUDENT_MISSED_PER_STANDARD` | `15` / `3` / `3` | |
| `STUDENT_MIN_CLASS_SIZE` | `5` | Owner 2026-12-04: smaller classes get only a fixed note. |

`default_transaction_read_only=on` is always set in code, never a setting.

#### 5.2 Tracing
New nodes and `StudentTools` are traced like the KG ones (`node.resolve_subject`, `tool.find_students`). With
`LANGFUSE_CAPTURE_CONTENT=false` (demo decision) inputs and outputs are masked by the existing redaction; sizes and
timings stay. No tracing code changes.

#### 5.3 Audit log (`ORCH_SHOW_AUDIT`, separate from Langfuse)
No code change: it already shows Understand (with the new fields), steps, the verify reason and the prompt with
the student evidence. Optional later: a short `analytics` section. Decided (owner, 2026-12-04): **off for the demo**
(`ORCH_SHOW_AUDIT=false` in `.env`).

#### 5.4 Turn memory
Student answers are **not stored** in the demo. Today a turn without a KG target carries the earlier KG chain forward
under the new reply (`turn_memory.remember`), so a later "What is [2]?" would explain an old KG item, not the student
row on screen. Fix: `Pipeline.run` skips `remember` for student runs; the next turn takes the normal path.

### 6. Slot for B (KG prerequisites, after the demo)
- The student node order is one list in `path.py`; B inserts `link_kg` after `fetch_analytics` only when a linker is set.
- `orchestrator/student/kg_link.py`: `KgToolsLinker(tools)` does B1 code normalisation -> `find_standard_by_code` (New
  Jersey) -> aligned standard -> `get_prerequisites`, filling `StudentRow.kg`. It lives in `orchestrator` (which may
  import `kg_tools`); `student_tools` stays KG-free.
- The table and `verify_student` already handle `kg` lines. No KG module changes.

### 7. Test plan
| File | Covers |
|---|---|
| `tests/test_student_tools.py` | Fake reader. Co-taught grouping and data-row mapping (22/23 shape); fallback without `:T`; class with no data; teacher filter. Student lookup: id, SIS id, full name, **duplicate full name -> several** (5.1), 2-5 -> several, **>5 -> too_many**, wildcard escaped, misspelling -> none. `answer_kind` incl. **(no credit)** and unknown values (5.2). Tallies, Decimal averages equal the POC values. |
| `tests/test_student_sql.py` | Every `.sql` is SELECT/WITH only, one statement, named parameters only. |
| `tests/test_pg_reader.py` | psycopg patched: read-only and timeout options sent; row cap -> truncated; errors -> `StudentDataUnavailable`; password never in logs. |
| `tests/test_student_evidence.py` | `pct` rounding, band edges, little evidence 2 vs 3, nothing new since MP2, earlier-code pair and lone mark, full + partial, description instead of question text, cumulative note, truncation note. |
| `tests/test_student_path.py` | Fake data + fake chat: every end case in 2.4; notes in preamble, table in appendix; `verify_student` passes copied numbers and **refuses a planted wrong number**, a rounded number, an unknown code or `[n]`, a link, `<think>`; routing (student vs curriculum vs small talk); no memory write after a student run. |
| `tests/test_understand.py` (extend) | New fields in `SCHEMA`; blank -> None; old JSON without the fields still parses. |
| `tests/test_module_boundaries.py` | Add `student_tools: {common}`; orchestrator and scripts may import it. Required: today a package missing from `ALLOWED` is not checked at all. Admin-credential scan covers it; only `student_tools` may import psycopg. |
| `tests/test_student_tools_live.py` (`-m live`) | "Algebra 1 (3)" -> 2 classes; + Smith0010 -> 1; sections 22/23 identical; section 25 averages match POC 2; "Jane" -> too_many; INSERT refused; earlier-code twin rule finds A.REI.3 / A.REI.B.3. |

Evals: add the 3 kinds to `evals/cases.py`; new `reviewed=false` candidates for owner review ("Algebra 1 (3),
Smith0010" -> answered; "Algebra 1 (3)" -> clarify; unknown class -> not_found; Studio Art class -> not_found;
"Jane0003 Doe0003" -> answered; "Jane" -> clarify; misspelled -> not_found; reteach -> answered; two curriculum guard
cases). Rerun the **51-case gate** (`OLLAMA_THINK=false`) because the Understand prompt changed.

### 8. Build order, changed files, open questions

#### Build order (tests first in each step)
1. Live check of the two unproven items: the earlier-code twin rule, and `student_missed_answers.sql` (decision 1).
2. `common`: `SqlReader`, `StudentDataUnavailable`, `StudentDbSettings`; `.env.example`; `psycopg[binary]` in `pyproject.toml`; boundary test.
3. `student_tools/` with unit tests, then the live smoke test.
4. `orchestrator/student/evidence.py` and `messages.py` with tests.
5. `state.py` and `understand.py` edits with tests, then **C1** (about 15 student + 10 curriculum questions).
6. `orchestrator/student/{ports,models,resolve,fetch,synthesize,verify,path,progress_lines}.py` with tests.
7. `graph.py`, `progress.py`, `wiring.py` edits; full suite and ruff; reviewers.
8. **C3** (10 runs, planted number), eval candidates, 51-case gate; then C4, D1, D2.

#### Existing files that change
| File | Place | Why |
|---|---|---|
| `orchestrator/state.py` | `Intent`, `Understanding`, `State` | 3 intents, 3 fields, `analytics` |
| `orchestrator/understand.py` | `SCHEMA`, `SYSTEM`, blank-to-null loop | New fields; move "student weak" out of `prerequisites` |
| `orchestrator/graph.py` | `build_graph`, `Pipeline.__init__`, `Pipeline.run` | Route to the student branch; never store student turns |
| `orchestrator/progress.py` | `_after_understand` | A student question must not show "Searching the knowledge graph" |
| `orchestrator/wiring.py` | `build_pipeline` | Build `PgReader` / `StudentTools` when enabled |
| `common/protocols.py` | new `SqlReader` | Data-layer Protocol |
| `common/settings.py` | new `StudentDbSettings` | Config from `.env` |
| `common/errors.py` | new `StudentDataUnavailable` | Typed failure |
| `tests/test_module_boundaries.py` | `ALLOWED`, scans | New package is checked |
| `evals/cases.py` | `Kind` | 3 new eval kinds |
| `pyproject.toml`, `.env.example`, `docs/masterplan.md` (section 11) | | Dependency, settings names, module map |

Not changed: `resolve.py`, `retrieve.py`, `synthesize.py`, `verify.py`, `messages.py`, `api.py`, `audit.py`,
`tracing.py`, `turn_memory.py`, `followup.py`, `chat.py`, all of `kg_tools/`, the Cypher guard.

#### Owner decisions (2026-12-04, all as recommended)
1. **Reteach for one student:** use that student's own missed questions. Decided. `student_missed_answers.sql` must be checked live first (build step 1).
2. **Code-written facts table in every answer** (every number and note is on screen; the model writes only the summary). Decided: yes.
3. **Number check strictness:** strict for the demo: refuse when any number in the model text is not in the evidence, even small counts like "3 standards". Relax only if C3 shows many refusals. Decided.
4. **Class summaries never name individual students** (aggregates only). Decided: yes.
5. **Understand prompt edit:** remove "where a student is weak in relation to a topic" from the `prerequisites` bullet; the 51-case gate rerun is the check. Decided: yes.

#### Owner decisions for the demo (2026-12-04, built after C3 and the gate)
6. **Access:** local only; `ORCH_API_KEY` set (401 without it); Open WebUI sends it; sign-up off.
7. **Small classes:** fewer than 5 students with mastery data -> no class summary or reteach, a fixed note instead (table above; `fetch.py` `_class_summary`). After review: standards scored for fewer than 5 students and questions answered by fewer than 5 are left out with a note (`evidence.reportable`), and "lowest student score" is no longer shown (one student's own score).
8. **Audit log:** off for the demo (5.3).
9. **"Nothing new assessed since ..."** is now also on class summary and class reteach rows (`_summary_row`, using the snapshot dates).

Built and checked: C1 and C3 pass, the 51-case gate passes after one Understand fix (a lesson title must be copied as written): [POC5-result.md](POC5-result.md). After the demo: access control before real data, `/readyz` per part, slot filling POC, an eval metric for fallbacks ([checklist](student-analytics-poc.md)).

---

## 한국어 요약

전체 설계는 위 영어 본문에 있습니다. 여기에는 핵심과 결정 사항만 적습니다.

상태: **오너 승인** (2026-12-04). 설계를 승인했고 질문 1-5는 모두 추천대로 결정했습니다. 코드는 아직 쓰지 않았습니다.

### 핵심
- **새 경로:** 학생 질문은 Understand 다음에 별도 경로로 갑니다: 대상 찾기(`resolve_subject`) -> 분석 조회(`fetch_analytics`) -> 요약 작성(`synthesize_student`) -> 확인(`verify_student`).
- **기존 KG 경로는 그대로:** KG의 Resolve, Retrieve, Synthesize, Verify, Cypher 가드, `kg_tools`는 바꾸지 않습니다. 바뀌는 기존 파일은 작은 추가만 합니다 (의도 3개와 필드 3개, 분기 하나, 메모리 예외 하나, 진행 상황 줄 하나, 연결, 설정, 경계 테스트).
- **새 패키지 `student_tools/`:** `kg_tools/` 옆에 두고 `common`만 import합니다. psycopg는 `pg_reader.py` 한 파일만 씁니다. 읽기 전용 트랜잭션, 쿼리 시간 제한, 행 수 제한을 항상 겁니다. SQL은 POC에서 검증한 쿼리를 고정 파일로 옮깁니다.
- **숫자와 안내는 코드가 씁니다:** 누적과 날짜, MP2 이후 새 평가 없음, 근거 문항 수와 "근거 적음", 완전 정답과 부분 점수, 성취기준 설명, 예전 코드 안내, 빈 반 답변, `78.3%` 형식. 전체 안내는 답변 앞(preamble)에, 행별 숫자 표는 답변 뒤(appendix)에 코드가 붙이므로, 모델이 빼먹어도 화면에 나옵니다. 모델은 `[n]`을 인용하는 짧은 요약만 씁니다.
- **학생용 Verify:** 기존 `verify.py`는 건드리지 않고 새 함수로 만듭니다. 인용, 링크, 코드에 더해 **모델 글의 모든 숫자가 근거에 있는지** 확인합니다 (`78%`처럼 반올림한 숫자도 거부).
- **Understand 수정:** 같은 `understand.py`에 의도 3개(section_summary, student_progress, reteach)와 필드 3개(section, student, teacher)를 추가합니다. 지금 `prerequisites` 설명에 있는 "학생이 어디서 약한지" 문구를 빼야 학생 질문이 KG로 가지 않습니다. 그래서 51개 사례 게이트를 다시 돌립니다.
- **턴 메모리:** 데모에서는 학생 답변을 저장하지 않습니다. 저장하면 다음 "What is [2]?"가 화면의 학생 행이 아니라 예전 KG 항목을 설명하게 되기 때문입니다 (코드로 확인).
- **Langfuse / 감사 로그:** 새 노드도 똑같이 추적되고, 내용 기록을 끄면 기존 가리기 기능으로 가려집니다. 감사 로그는 별개이며 데모용 변경은 없습니다.
- **B 자리:** 나중에 `link_kg` 노드를 `fetch_analytics` 뒤에 끼워 넣으면 됩니다. KG 모듈은 바뀌지 않습니다.
- **테스트:** 가짜 객체로 단위 테스트 (동명이인, `(no credit)`, 5명 초과, 빈 반, 공동 수업 연결 대체 규칙, 일부러 넣은 틀린 숫자), 경계 테스트 수정 (지금은 `ALLOWED`에 없는 패키지는 아예 검사되지 않음), 실제 DB 스모크 테스트, 새 평가 사례 (reviewed=false), 51개 사례 게이트 재실행.

### 오너 결정 사항 (2026-12-04, 모두 추천대로)
1. **학생 한 명의 재지도:** 그 학생이 틀린 문항까지 보여 줌. 새 쿼리는 구현 1단계에서 먼저 실제 데이터로 확인.
2. **모든 답변에 코드가 쓴 숫자 표:** 예. 모든 숫자와 안내가 화면에 나오고 모델은 요약만 씀.
3. **숫자 확인의 엄격함:** 데모에서는 엄격하게. "3개 성취기준" 같은 작은 숫자도 근거에 없으면 거부. C3에서 거부가 많으면 완화.
4. **반 요약에 개별 학생 이름을 넣지 않음** (집계만): 예.
5. **Understand 프롬프트 수정:** `prerequisites` 설명에서 "학생이 어디서 약한지" 문구 제거: 예. 51개 사례 게이트로 확인.

### 데모용 오너 결정 사항 (2026-12-04, C3와 게이트 후 구현)
6. **접근:** 로컬에서만, `ORCH_API_KEY` 설정(없으면 401), Open WebUI가 키를 보냄, 가입 꺼짐.
7. **작은 반:** 숙달 데이터가 있는 학생이 5명 미만이면 반 요약과 재교육 대신 고정 안내(`fetch.py` `_class_summary`). 리뷰 뒤: 5명 미만이 점수를 받은 표준과 5명 미만이 답한 문항도 안내와 함께 빠지고(`evidence.reportable`), "lowest student score"는 더 이상 보이지 않음.
8. **감사 로그:** 데모에서는 끔.
9. **"Nothing new assessed since ...":** 반 요약과 반 재교육 행에도 붙음.

구현과 확인: C1과 C3 통과, Understand 수정 한 줄(레슨 제목은 쓰인 그대로) 뒤에 51개 게이트 통과: [POC5-result.md](POC5-result.md#한국어). 데모 후: 실제 데이터 전 접근 제어, `/readyz` 부분별 보고, 슬롯 채우기 POC, 대체 횟수 평가 지표([체크리스트](student-analytics-poc.md#한국어)).
