# Student analytics tool: proof-of-concept checklist

[English](#english) · [한국어](#한국어)

---

## English

### Goal
Add a second data source to the agent: a tool that reads student data (the synthetic nv-live database) and gives a
teacher analytics, linked to the Learning Commons knowledge graph (KG) where possible. Before building the demo, each
proof of concept (POC) below tests one risky assumption cheaply. If one fails, the design changes before real code is
written.

### Owner decisions (2026-12-04)
- The user is a **teacher**.
- Answers about **one named student** are allowed (by name or student id).
- Langfuse content capture stays **off** for student data; during the demo it is off for every question (see the plan review decisions).
- POC only: **access control is not needed** now. Student access stays behind one Protocol so it can be added later.
- Demo (2026-12-04): **one super account** that can see all data (every teacher, section and student). No teacher identity.
- Demo format: a **recorded screen video with a voice-over** added afterwards, not a live presentation.
- Demo version: work in the order **A -> C -> D**. **B (KG link) is skipped for now** and done after the demo.

### Data source
- Docker `nvsyn-postgres` (postgres:16), `127.0.0.1:5433`, database `nv_live_synthetic`, schemas `canvas_sync` and
  `mastery`. Read-only role `app_reader` (from `demo-synthetic-database/stack/roles.sql`).
- Synthetic data: 960 students, 94 staff, 1,840 assessments. Rules: `demo-synthetic-database/DATA_SHAPE.md`.

### What is already measured (read-only checks, 2026-12-04)
| Check | Result |
|---|---|
| Distinct standard codes in the student data | 121 |
| Found in the KG as New Jersey standards (after removing a grade-band prefix such as `9-12.`) | 63 |
| With their own `buildsTowards` prerequisites | 0 |
| With prerequisites through an aligned Multi-State standard | 20 (all high-school math, e.g. `A.CED.A.1`, `F.IF.B.4`, `G.SRT.B.5`) |
| Not found in the KG | 58 (mostly health, world languages, some social studies) |

So analytics work for every standard, but KG prerequisites exist only for about 20 math standards.

### Data facts that shape the POCs (plan review, 2026-12-04)
Checked read-only on `nvsyn-postgres` and in `demo-synthetic-database/DATA_SHAPE.md`.
| Fact | Effect on the plan |
|---|---|
| Section names repeat: there are 122 distinct names and all 248 section rows share their name with another class (corrected after POC 2) (e.g. `Algebra 1 (3)` is section 25, teacher Smith0010, and section 149, teacher Smith0057, in the other school) | A section name alone is not enough: section lookup needs its own "which one?" step (new in A2) |
| A co-taught section is one row per teacher (`source_id` such as `gen:HS1-ALG1:1:T0010`). Mastery is stored under one row only: section 22 has 168 `Current` rows, its co-teacher's section 23 has 0 | Looking up the co-teacher's row gives an empty summary; A2/A3 must map to the shared class |
| No `school_id` on sections or courses | Tell two same-name sections apart by teacher name |
| Snapshots are cumulative from the first school day: `2026-27 MP1` (2026-11-13), `2026-27 MP2` (2027-01-29), `Current` (2027-02-12) | A "trend" is three cumulative points, not per-period scores; answers must say "cumulative" and give the date |
| `mastery_score` is 0 to 1 (points earned / possible); 421 student-standard-snapshot combinations appear in more than one class | Define the average and how a standard in two classes is shown (A3, A5) |
| No two students share a full name | The duplicate-name case in A4 cannot be tested on this data; test multiple matches with a partial name |
| `assessment_questions` has `correct_answer` and `standard_code`; `responses` values look like `"B"`, `"Full credit"`, `"Partial (partial credit)"`, `"No response"` | A6 can find the most-missed questions for one standard, which is what the demo reteach answer needs |

### Proposed first release (3 questions)
1. "How is *Algebra 1 (3)* doing?" Mastery per standard, weakest first.
   The name `Algebra 1 (3)` exists twice, so the tool asks "which one?" with the teacher names, or the question names the teacher ("Algebra 1 (3), Smith0010").
2. "How is *student name* doing?" Mastery per standard and change across marking periods (cumulative snapshots).
3. "What should I reteach for *section / student*?" Weakest standards plus KG prerequisites when a link exists.
   For the demo (B skipped): weakest standards and the most-missed questions (A6) only, no KG prerequisites.

### POC list

#### A. Data: can we get the right numbers?
| # | POC | How to test | Pass if |
|---|---|---|---|
| A1 | Read-only access | Connect from Python as `app_reader`; try a SELECT and an INSERT | SELECT works, INSERT is refused |
| A2 | Find a teacher's classes and a section by name | List one teacher's sections via `sections.teacher_id`; look up a section by name (`Algebra 1 (3)`) and by name + teacher | Correct sections; a repeated name gives a "which one?" list showing the teachers; the co-teacher (Smith0001, section 23) reaches the class whose mastery is stored under section 22 |
| A3 | Section summary | Mean `mastery_score` over the section's students per standard, `Current` snapshot, weakest first; also run it for a co-taught section from both teachers | Matches a hand calculation on 2-3 students; both co-teachers get the same, non-empty result |
| A4 | Student lookup by name | Full name, part of a name, student id, a misspelled name (this data has no duplicate full names, so multiple matches are tested with a partial name) | Exactly one match, a "which one?" list (capped, e.g. 5), or "not found"; never a guessed student |
| A5 | Trend over marking periods | One student, one standard, all 3 snapshots | In date order with dates; labelled cumulative; a standard in two classes is shown once per class (class named) |
| A6 | Question analysis | One assessment: % correct per question, most common wrong answer from `responses`; then the most-missed questions for one standard in one section (`assessment_questions.standard_code`) | Full / partial / no credit / no response read correctly; the per-standard list is what the demo reteach answer uses |

#### B. Link to the KG (deferred: after the demo)
| # | POC | How to test | Pass if |
|---|---|---|---|
| B1 | Code normalisation | Function mapping student codes to KG codes (grade-band prefix, upper case, dashes, sub-letter forms such as `F.IF.C.7.B`) | More than 63 of 121 match; no wrong matches on a manual check |
| B2 | Prerequisites for a weak standard | Weak standard -> NJ node -> aligned standard -> `buildsTowards`, through the existing `KGTools` | Works end to end for the 20 known codes |

#### C. Agent: can the pipeline use it?
| # | POC | How to test | Pass if |
|---|---|---|---|
| C1 | Understand recognises the questions | Add the 3 question types and the section/student fields; run about 15 student questions plus about 10 of today's curriculum questions | Right intent and name in at least 14 of 15; no curriculum question routed to the student path; names copied, never completed |
| C2 | A new branch in the pipeline | Today Retrieve and the graph wiring (`orchestrator/graph.py`) assume a KG target. Student questions need their own path: Understand -> resolve student/section -> fetch analytics -> Synthesize -> Verify | A design the owner approves that adds this path without editing Retrieve (modular rule) |
| C3 | The model reports numbers correctly | Give `qwen3:14b` a table of numbers already formatted by code (e.g. `77.6%`, with snapshot name and date); ask for a teacher-friendly summary | No invented, rounded or changed numbers in 10 runs; a number check (every number in the answer appears in the evidence) catches a planted wrong number; every code-written note survives |
| C4 | Speed | Time a full question | Measured and reported, not a blocker: the video is recorded, so waits can be cut in editing. Aim for under about 15 s so recording is not tedious |

#### D. Demo
| # | POC | How to test | Pass if |
|---|---|---|---|
| D1 | Works in Open WebUI | Ask the demo questions at http://localhost:3000 with the super account; decide what is on screen (streamed progress lines on, audit log off or on) | Readable answers with sources; nothing on screen that should not be in the video |
| D2 | Demo script | 3-5 fixed questions with a real section and student from the synthetic data (candidate: Smith0010's `Algebra 1 (3)` and one of its students), plus one "which one?" moment | A good, correct answer on each run; temperature does not have to be 0, so wording may differ between takes |

### Order and groups (demo version: A -> C -> D, B later)
POCs in the same step can be done together in one sitting; groups inside a step do not depend on each other.

| Step | Do together | Why together | Needs first |
|---|---|---|---|
| 1 | **A1** alone | Every other POC uses the read-only connection | nothing |
| 2a | **A2 + A3** (section) | A3 summarises a section that A2 finds | A1 |
| 2b | **A4 + A5** (student) | A5 traces a student that A4 finds | A1 |
| 2c | **A6** (questions) | Any one assessment; no other A result needed | A1 |
| 2d | **C2 design** (draft) | A paper design; can be written while 2a-2c run, finalised once the A queries are known | owner approval to finish |
| 3 | **C1 + C3** | Both are scratch prompts to `qwen3:14b`, no pipeline change: C1 uses real section/student names from 2a/2b, C3 uses the number tables from 2a-2c | steps 2a-2c |
| 4 | Build the student path | Real code: extend `understand.py` (C1), add the C2 branch behind a student-data Protocol with unit tests on fakes, Verify checks every number (C3), connection settings in `.env`, new student eval cases (reviewed=false, owner reviews) | C2 approved, step 3 passed (driver decided: psycopg 3) |
| 5 | **C4 + D1 + D2** + regression | One end-to-end run gives the timing (C4), the Open WebUI check (D1) and the fixed demo questions (D2); rerun the 51-case gate so curriculum answers did not change | step 4 |

Steps 1-3 are throwaway scripts outside the repo code; nothing in the pipeline changes until C2 is approved.
B1 and B2 come back after the demo; the C2 design leaves a slot for the KG prerequisite step so adding it later needs no rewrite.

### Owner decisions from the plan review (2026-12-04)
1. **One super account sees all data (replaces the earlier "demo teacher in `.env`" choice).** There is no teacher identity, so "my" is not used in the demo questions. A repeated section name gets a "which one?" list with the teacher names, or the question names the teacher. The question about limiting the demo teacher to their own classes no longer applies.
2. **Langfuse: content capture fully off during the demo** (`LANGFUSE_CAPTURE_CONTENT=false` for every question, curriculum ones included). Timings and sizes are still recorded. Masking only the student steps is not done, because Understand sees the student's name before the route is known. This is separate from the audit log (`ORCH_SHOW_AUDIT`), which is shown in the chat, is never sent to Langfuse, and is not changed by this decision; whether it appears in the video is decided in D1.
3. **Postgres access stays simple: psycopg 3, fixed read-only SQL, no ORM, no async.** Access is limited to simple reads now and no wider use is planned. The library stays behind the student-data Protocol.

### Owner decisions after POC A (2026-12-04)
Concerns from POC 1-4 and their fixes: [POC-A-concerns-plan.md](POC-A-concerns-plan.md). Decided as recommended:
1. **Mastery bands:** mastered at or above 0.8, near 0.6 to 0.8, not yet below 0.6. Weakest-first order is unchanged; only the labels use the bands.
2. **Broad names:** more than 5 matching students -> "N students match; please give the full name or id" instead of a list.
3. **One skill, two codes** (`A.REI.3` / `A.REI.B.3`): keep both rows and add a note found from the "(earlier code)" description; merging waits for B1.
4. **Little evidence:** a standard based on fewer than 3 questions gets a fixed "little evidence" note.

These notes, plus "cumulative since the first school day" with snapshot dates, "nothing new assessed since MP2", full and partial side by side, the standard description in place of the empty question text, and "no assessments recorded" for empty classes, are written by code into the evidence (C2 design) and checked in C3.

### Owner decisions for the demo (2026-12-04, built)
1. **Access:** the demo runs locally only. `ORCH_API_KEY` is set in `.env`; every API call without it gets 401 (checked). Open WebUI sends it (`docker-compose.yml` reads it from `.env`; on the existing volume it must also be set once in Admin Settings > Connections, because Open WebUI keeps its saved connection). Sign-up is off (`ENABLE_SIGNUP=false`; the admin account exists and the volume already had sign-up off).
2. **Small classes:** a class with fewer than 5 students with mastery data (`STUDENT_MIN_CLASS_SIZE=5`) gets no class summary or reteach answer at all, only a fixed note (status refused, no numbers, the model never sees the data). A question about one student in it is still answered, but the note does not point to that. After the python review (owner, same day): the same minimum applies per row, so a standard scored for fewer than 5 students and a question answered by fewer than 5 are left out with a note, and class rows no longer show "lowest student score" (it is one student's own score). No class or row in the synthetic data is that small (smallest: 20 students), so the size rules are covered by unit tests only.
3. **Audit log off for the demo:** `ORCH_SHOW_AUDIT=false` in `.env` (checked: no audit block in the reply).
4. **"Nothing new assessed since ..." on class rows:** class summary and class reteach rows now carry the same code-written note as a student's trend rows when nothing on the standard was assessed after the previous snapshot.

### After the demo (recorded, not built)
- **Access control before any real data:** per-teacher accounts and limits on whose classes and students they may see. The demo's one super account and API key are not enough for real data.
- **`/readyz` fails when only the student database is down:** the curriculum path still works then, so readiness should report the two parts separately.
- **Slot filling POC** (`{2:average}` written by the model, number and label filled by code): from [claim-wording-plan.md](claim-wording-plan.md), owner decision 3.
- **An eval metric that counts claim-check fallbacks** (from the RAG review).

**Reviewer findings at commit time (2026-12-04; nothing blocked the commit):**
- RAG review, before the demo if possible: (1) the direction check ignores "not" ("has not improved" on an unchanged row falls back; "did not drop" on a falling row passes); (2) a true step-wise trend sentence ("rose from 60.0% at MP2 to 65.0%") falls back because only first-to-latest is compared; (3) a band word before the number ("mastered range at 65.0%") and counts written as words one to ten ("Seven students mastered") are not checked.
- RAG review, evals: the owner reviews the 12 student cases; add cases for the three items above; record a student baseline with thresholds (pass, fallback, refusal rates); make C3 a repeatable gated eval kind.
- Security review: `STUDENT_MIN_CLASS_SIZE` can be set to 1 (floor of 5 or a warning?); refuse to start when student data and the audit log are both on (the audit block is saved in Open WebUI's chat history); match names only against user turns once access control exists; a connection pool (one connection per query today). Fixed at once: a bare web address as a name is no longer echoed in fixed replies.

### Status
| # | Status |
|---|---|
| A1 | **PASS** (2026-12-04, [result](POC1-result.md)): as `app_reader` SELECT works (960 students, 94 staff, 248 sections, 1,840 assessments, 89,822 mastery rows); INSERT, UPDATE, DELETE, TRUNCATE, CREATE TABLE (mastery, public) and CREATE SCHEMA all refused (42501) |
| A2, A3 | **PASS** (2026-12-04, [result](POC2-result.md)): rechecked against the updated plan: section lookup by name gives "which one?" with teacher names, name + teacher gives one class, co-teacher Smith0001 reaches section 22's data; both co-teachers get identical summaries; Algebra 1 (3) summary matches a recomputation from raw answers (167/167). Note: all 248 rows share a name (122 is the count of distinct names); `A.REI.3` / `A.REI.B.3` listed separately |
| A4, A5 | **PASS** (2026-12-04, [result](POC3-result.md)): lookup by full name, last name, database id, SIS id gives one student; partial names give a capped "which one?" list with the total; misspelled, wildcard and unknown id give not found (never a guess). Trend: 3 cumulative snapshots in date order, a standard in two classes shown per class; section 25 recomputed from raw answers for every snapshot (0 differ). Notes: cumulative scores can drop; very broad partial names should ask for a fuller name |
| A6 | **PASS** (2026-12-04, [result](POC4-result.md)): answer kinds read correctly (all 42,481 Current scores explained by the reading, 0 exceptions; no `(no credit)` values exist in this data); per-question table for Algebra 1 Quiz 2 matches an independent tally; most-missed questions per standard work. Gap: questions have no text (placeholders), so reteach can name questions but not their content; S.ID.B.6 rests on 1 question |
| B1 | deferred until after the demo (baseline: 63/121 match) |
| B2 | deferred until after the demo (partly checked: 20 codes have prerequisites through alignment) |
| C1, C3 | **PASS** (2026-12-04, [result](POC5-result.md)): C1 14/15 student questions right, 0 curriculum misroutes; C3 run 7: model text shown 38/40, 1 code-written fallback (a real misreading), 1 refused, planted wrong number refused 40/40, notes kept 40/40 (after the claim check and a code-computed share of students who mastered). 51-case gate all 1.0 |
| C4 | not started |
| C2 | **approved** (2026-12-04): [C2-design.md](C2-design.md); open questions 1-5 decided as recommended. Next: build step 1 (live check of the earlier-code twin rule and the per-student missed-questions query) |
| D1-D2 | not started |

---

## 한국어

### 목표
에이전트에 두 번째 데이터 소스를 추가합니다. 학생 데이터(합성 nv-live 데이터베이스)를 읽어 교사에게 분석 결과를
주는 도구이며, 가능한 경우 Learning Commons 지식 그래프(KG)와 연결합니다. 데모를 만들기 전에 아래의 각 POC(개념
검증)가 위험한 가정 하나를 적은 비용으로 확인합니다. 하나라도 실패하면 실제 코드를 쓰기 전에 설계를 바꿉니다.

### 오너 결정 사항 (2026-12-04)
- 사용자는 **교사**입니다.
- **학생 한 명**에 대한 답변을 허용합니다 (이름 또는 학생 ID).
- 학생 데이터에 대해 Langfuse 내용 기록은 **끈 상태**로 둡니다. 데모 동안은 모든 질문에 대해 끕니다 (계획 검토 결정 참고).
- POC 단계이므로 지금은 **접근 제어가 필요 없습니다**. 학생 데이터 접근은 Protocol 하나 뒤에 두어 나중에 추가할 수 있게 합니다.
- 데모 (2026-12-04): 모든 데이터(모든 교사, 반, 학생)를 볼 수 있는 **슈퍼 계정 하나**로 진행합니다. 교사 신원은 없습니다.
- 데모 형식: 라이브 발표가 아니라 **화면을 녹화한 뒤 음성 해설(voice-over)을 입히는 영상**입니다.
- 데모 버전: **A -> C -> D** 순서로 진행합니다. **B(KG 연결)는 지금은 건너뛰고** 데모 후에 합니다.

### 데이터 소스
- Docker `nvsyn-postgres` (postgres:16), `127.0.0.1:5433`, 데이터베이스 `nv_live_synthetic`, 스키마 `canvas_sync`,
  `mastery`. 읽기 전용 역할 `app_reader` (`demo-synthetic-database/stack/roles.sql`).
- 합성 데이터: 학생 960명, 교직원 94명, 평가 1,840개. 규칙: `demo-synthetic-database/DATA_SHAPE.md`.

### 이미 측정한 것 (읽기 전용 확인, 2026-12-04)
| 확인 항목 | 결과 |
|---|---|
| 학생 데이터의 서로 다른 성취기준 코드 수 | 121 |
| KG에서 New Jersey 성취기준으로 찾은 수 (`9-12.` 같은 학년대 접두어 제거 후) | 63 |
| 자체 `buildsTowards` 선수 학습이 있는 수 | 0 |
| 정렬된(aligned) Multi-State 성취기준을 통해 선수 학습이 있는 수 | 20 (모두 고등학교 수학, 예: `A.CED.A.1`, `F.IF.B.4`, `G.SRT.B.5`) |
| KG에 없는 수 | 58 (주로 보건, 세계 언어, 일부 사회) |

즉 분석은 모든 성취기준에 대해 가능하지만, KG 선수 학습은 수학 성취기준 약 20개에만 있습니다.

### POC에 영향을 주는 데이터 사실 (계획 검토, 2026-12-04)
`nvsyn-postgres` 읽기 전용 조회와 `demo-synthetic-database/DATA_SHAPE.md`로 확인했습니다.
| 사실 | 계획에 주는 영향 |
|---|---|
| 반 이름이 겹침: 서로 다른 이름은 122개이고, 반 248행 모두 다른 수업과 이름이 같음 (POC 2 이후 수정) (예: `Algebra 1 (3)`는 25번 반(교사 Smith0010)과 다른 학교의 149번 반(교사 Smith0057)) | 반 이름만으로는 부족: 반 찾기에도 "어느 반인가요?" 단계가 필요 (A2에 추가) |
| 공동 수업 반은 교사마다 한 행 (`source_id` 예: `gen:HS1-ALG1:1:T0010`). 숙달도는 한 행에만 저장됨: 22번 반은 `Current` 행 168개, 공동 교사의 23번 반은 0개 | 공동 교사의 행으로 찾으면 요약이 비어 있음; A2/A3에서 같은 수업으로 연결해야 함 |
| 반과 과목에 `school_id`가 없음 | 이름이 같은 두 반은 교사 이름으로 구분 |
| 스냅샷은 학년 첫날부터 누적: `2026-27 MP1` (2026-11-13), `2026-27 MP2` (2027-01-29), `Current` (2027-02-12) | "추이"는 누적값 3개이지 구간별 점수가 아님; 답변에 "누적"과 날짜를 밝혀야 함 |
| `mastery_score`는 0-1 (획득 점수 / 가능 점수); 학생-성취기준-스냅샷 조합 421개가 두 개 이상의 수업에 나옴 | 평균의 정의와 두 수업에 있는 성취기준의 표시 방법을 정해야 함 (A3, A5) |
| 전체 이름이 같은 학생이 없음 | A4의 동명이인 경우는 이 데이터로 확인 불가; 이름 일부로 여러 명 일치를 확인 |
| `assessment_questions`에 `correct_answer`와 `standard_code`가 있음; `responses` 값은 `"B"`, `"Full credit"`, `"Partial (partial credit)"`, `"No response"` 형태 | A6에서 성취기준 하나의 가장 많이 틀린 문항을 찾을 수 있음 (데모 재지도 답변에 필요) |

### 첫 릴리스 제안 (질문 3개)
1. "*Algebra 1 (3)* 반은 어때?" 성취기준별 숙달도, 가장 약한 것부터.
   `Algebra 1 (3)`라는 이름은 두 개이므로, 도구가 교사 이름과 함께 "어느 반인가요?"로 되묻거나 질문에 교사를 넣습니다 ("Algebra 1 (3), Smith0010").
2. "*학생 이름*은 어때?" 성취기준별 숙달도와 학기 구간(marking period)별 변화 (누적 스냅샷).
3. "*반 / 학생*에게 무엇을 다시 가르쳐야 해?" 가장 약한 성취기준과, 연결이 있으면 KG 선수 학습.
   데모에서는 (B 생략): 가장 약한 성취기준과 가장 많이 틀린 문항(A6)만, KG 선수 학습 없음.

### POC 목록

#### A. 데이터: 올바른 숫자를 얻을 수 있는가?
| # | POC | 확인 방법 | 통과 기준 |
|---|---|---|---|
| A1 | 읽기 전용 접근 | Python에서 `app_reader`로 접속; SELECT와 INSERT 시도 | SELECT는 되고 INSERT는 거부됨 |
| A2 | 교사의 반 찾기와 이름으로 반 찾기 | `sections.teacher_id`로 교사 한 명의 반 목록 조회; 이름(`Algebra 1 (3)`)과 이름 + 교사로 반 찾기 | 반 목록이 맞음; 겹치는 이름은 교사를 보여 주는 "어느 반인가요?" 목록; 공동 교사(Smith0001, 23번 반)도 숙달도가 22번 반에 저장된 수업에 도달 |
| A3 | 반 요약 | 성취기준별로 반 학생들의 `mastery_score` 평균, `Current` 스냅샷, 약한 것부터; 공동 수업 반은 두 교사 쪽에서 모두 실행 | 학생 2-3명 손 계산과 일치; 두 공동 교사가 같고 비어 있지 않은 결과를 받음 |
| A4 | 이름으로 학생 찾기 | 전체 이름, 이름 일부, 학생 ID, 철자가 틀린 이름 (이 데이터에는 동명이인이 없으므로 여러 명 일치는 이름 일부로 확인) | 정확히 한 명, "누구인가요?" 목록 (최대 약 5명), 또는 "찾을 수 없음"; 학생을 추측하지 않음 |
| A5 | 학기 구간별 추이 | 학생 한 명, 성취기준 하나, 스냅샷 3개 모두 | 날짜와 함께 날짜순; 누적임을 표시; 두 수업에 있는 성취기준은 수업별로 한 번씩 (수업 이름 표시) |
| A6 | 문항 분석 | 평가 하나: 문항별 정답률, `responses`에서 가장 흔한 오답; 이어서 한 반에서 성취기준 하나의 가장 많이 틀린 문항 (`assessment_questions.standard_code`) | 만점 / 부분 점수 / 0점 / 무응답을 올바르게 읽음; 성취기준별 목록이 데모 재지도 답변에 쓰임 |

#### B. KG 연결 (보류: 데모 후)
| # | POC | 확인 방법 | 통과 기준 |
|---|---|---|---|
| B1 | 코드 정규화 | 학생 코드를 KG 코드로 바꾸는 함수 (학년대 접두어, 대문자, 대시, `F.IF.C.7.B` 같은 하위 문자 형식) | 121개 중 63개보다 많이 일치; 수동 확인에서 잘못된 일치 없음 |
| B2 | 약한 성취기준의 선수 학습 | 약한 성취기준 -> NJ 노드 -> 정렬된 성취기준 -> `buildsTowards`, 기존 `KGTools` 사용 | 알려진 20개 코드에서 처음부터 끝까지 동작 |

#### C. 에이전트: 파이프라인이 사용할 수 있는가?
| # | POC | 확인 방법 | 통과 기준 |
|---|---|---|---|
| C1 | Understand가 질문을 인식 | 질문 유형 3개와 반/학생 필드 추가; 학생 질문 약 15개와 현재 교육과정 질문 약 10개 실행 | 15개 중 14개 이상에서 의도와 이름이 맞음; 교육과정 질문이 학생 경로로 가지 않음; 이름은 그대로 복사하고 완성하지 않음 |
| C2 | 파이프라인의 새 분기 | 현재 Retrieve와 그래프 연결(`orchestrator/graph.py`)은 KG 대상을 전제로 함. 학생 질문은 별도 경로 필요: Understand -> 학생/반 확인 -> 분석 조회 -> Synthesize -> Verify | Retrieve를 수정하지 않고 이 경로를 추가하는 설계를 오너가 승인 (모듈화 규칙) |
| C3 | 모델이 숫자를 정확히 전달 | 코드가 이미 형식을 맞춘 숫자 표(예: `77.6%`, 스냅샷 이름과 날짜 포함)를 `qwen3:14b`에 주고 교사용 요약 요청 | 10회 실행에서 지어내거나 반올림하거나 바뀐 숫자 없음; 숫자 확인(답변의 모든 숫자가 근거에 있음)이 일부러 넣은 틀린 숫자를 잡아냄; 코드가 쓴 안내가 모두 남음 |
| C4 | 속도 | 질문 하나 전체 시간 측정 | 측정해서 기록하되 막는 조건은 아님: 녹화 영상이라 기다리는 시간은 편집에서 자를 수 있음. 녹화가 지루하지 않게 약 15초 이하를 목표로 함 |

#### D. 데모
| # | POC | 확인 방법 | 통과 기준 |
|---|---|---|---|
| D1 | Open WebUI에서 동작 | 슈퍼 계정으로 http://localhost:3000 에서 데모 질문; 화면에 보일 것을 정함 (진행 상황 줄은 켬, 감사 로그는 끌지 켤지) | 출처가 있는 읽기 쉬운 답변; 영상에 나오면 안 되는 것이 화면에 없음 |
| D2 | 데모 스크립트 | 합성 데이터의 실제 반과 학생으로 고정 질문 3-5개 (후보: Smith0010의 `Algebra 1 (3)`과 그 반 학생 한 명), "어느 반인가요?" 장면 하나 포함 | 매 실행 좋고 정확한 답변; temperature가 꼭 0일 필요는 없으므로 녹화마다 표현은 달라질 수 있음 |

### 순서와 묶음 (데모 버전: A -> C -> D, B는 나중에)
같은 단계의 POC는 한 번에 함께 할 수 있으며, 단계 안의 묶음끼리는 서로 의존하지 않습니다.

| 단계 | 함께 할 것 | 함께 하는 이유 | 먼저 필요한 것 |
|---|---|---|---|
| 1 | **A1** 단독 | 다른 모든 POC가 읽기 전용 연결을 사용 | 없음 |
| 2a | **A2 + A3** (반) | A3는 A2가 찾은 반을 요약 | A1 |
| 2b | **A4 + A5** (학생) | A5는 A4가 찾은 학생을 추적 | A1 |
| 2c | **A6** (문항) | 아무 평가 하나; 다른 A 결과 불필요 | A1 |
| 2d | **C2 설계** (초안) | 문서 설계; 2a-2c와 동시에 쓰고, A 쿼리가 정해지면 확정 | 확정에는 오너 승인 |
| 3 | **C1 + C3** | 둘 다 `qwen3:14b`에 보내는 일회용 프롬프트, 파이프라인 변경 없음: C1은 2a/2b의 실제 반/학생 이름, C3는 2a-2c의 숫자 표 사용 | 2a-2c 단계 |
| 4 | 학생 경로 구현 | 실제 코드: `understand.py` 확장(C1), 학생 데이터 Protocol 뒤에 C2 분기 추가 (가짜 객체로 단위 테스트), Verify가 모든 숫자 확인(C3), 연결 설정은 `.env`, 새 학생 평가 사례 (reviewed=false, 오너 검토) | C2 승인, 3단계 통과 (드라이버 결정됨: psycopg 3) |
| 5 | **C4 + D1 + D2** + 회귀 확인 | 처음부터 끝까지 한 번 실행으로 시간(C4), Open WebUI 확인(D1), 고정 데모 질문(D2)을 함께 확인; 51개 사례 게이트를 다시 실행해 교육과정 답변이 바뀌지 않았는지 확인 | 4단계 |

1-3단계는 저장소 코드 밖의 일회용 스크립트입니다. C2가 승인될 때까지 파이프라인은 바뀌지 않습니다.
B1과 B2는 데모 후에 다시 합니다. C2 설계에 KG 선수 학습 단계 자리를 남겨 두어 나중에 다시 쓰지 않고 추가할 수 있게 합니다.

### 계획 검토 후 오너 결정 사항 (2026-12-04)
1. **슈퍼 계정 하나가 모든 데이터를 봄 (앞의 "`.env` 데모 교사" 결정을 대체).** 교사 신원이 없으므로 데모 질문에 "내"를 쓰지 않습니다. 이름이 겹치는 반은 교사 이름과 함께 "어느 반인가요?" 목록으로 되묻거나, 질문에 교사를 넣습니다. 데모 교사를 자기 반으로 제한할지에 대한 질문은 더 이상 해당되지 않습니다.
2. **Langfuse: 데모 동안 내용 기록 완전히 끔** (교육과정 질문을 포함한 모든 질문에 `LANGFUSE_CAPTURE_CONTENT=false`). 시간과 크기는 계속 기록됩니다. Understand가 경로가 정해지기 전에 학생 이름을 보기 때문에, 학생 단계만 가리는 방식은 쓰지 않습니다. 이것은 감사 로그(`ORCH_SHOW_AUDIT`)와 별개입니다. 감사 로그는 채팅 화면에 보이고 Langfuse로 보내지지 않으며, 이 결정으로 바뀌지 않습니다. 영상에 보일지는 D1에서 정합니다.
3. **Postgres 접근은 단순하게: psycopg 3, 고정된 읽기 전용 SQL, ORM 없음, async 없음.** 지금은 단순한 조회만 하고 앞으로도 넓힐 계획이 없습니다. 라이브러리는 학생 데이터 Protocol 뒤에 둡니다.

### POC A 이후 오너 결정 사항 (2026-12-04)
POC 1-4의 우려와 해결: [POC-A-concerns-plan.md](POC-A-concerns-plan.md#한국어). 추천대로 결정:
1. **숙달도 구간:** 0.8 이상 숙달, 0.6-0.8 근접, 0.6 미만 미달. 약한 순 정렬은 그대로이고 이름표에만 구간을 씀.
2. **넓은 이름:** 일치하는 학생이 5명 초과면 목록 대신 "N명이 일치합니다. 전체 이름이나 ID를 알려 주세요".
3. **한 기술의 두 코드** (`A.REI.3` / `A.REI.B.3`): 두 행을 그대로 두고 "(earlier code)" 설명으로 찾은 안내 추가; 합치기는 B1에서.
4. **근거 적음:** 문항 3개 미만에 근거한 성취기준에는 "근거 적음" 고정 안내.

이 안내들과 함께 "학년 첫날부터 누적"(스냅샷 날짜 포함), "MP2 이후 새 평가 없음", 완전 정답과 부분 점수 나란히, 빈 문항 본문 대신 성취기준 설명, 빈 반에는 "기록된 평가 없음"을 코드가 근거에 써 넣고 (C2 설계), C3에서 확인합니다.

### 데모용 오너 결정 사항 (2026-12-04, 구현 완료)
1. **접근:** 데모는 로컬에서만 돌립니다. `.env`에 `ORCH_API_KEY`를 설정했고, 키 없이 부른 API는 모두 401을 받습니다(확인함). Open WebUI가 키를 보냅니다. `docker-compose.yml`이 `.env`에서 읽지만, 기존 볼륨에서는 Open WebUI가 저장한 연결 설정을 쓰므로 관리자 설정 > Connections에 한 번 넣어야 합니다. 가입은 꺼져 있습니다(`ENABLE_SIGNUP=false`; 관리자 계정이 있고 볼륨에도 이미 꺼짐으로 저장됨).
2. **작은 반:** 숙달 데이터가 있는 학생이 5명 미만인 반(`STUDENT_MIN_CLASS_SIZE=5`)에는 반 요약과 반 재교육 답을 전혀 주지 않고 고정 안내만 줍니다(상태 refused, 숫자 없음, 모델은 데이터를 보지 않음). 그 반의 학생 한 명에 대한 질문은 그대로 답하지만, 안내 문구가 그쪽으로 안내하지는 않습니다. python 리뷰 뒤(오너, 같은 날): 같은 최소 인원을 행에도 적용해, 5명 미만이 점수를 받은 표준과 5명 미만이 답한 문항은 안내와 함께 빠지고, 반 행에서 "lowest student score"를 없앴습니다(학생 한 명의 점수이므로). 합성 데이터에는 이렇게 작은 반이나 행이 없어서(가장 작은 것이 20명) 단위 테스트로만 확인했습니다.
3. **데모에서 감사 로그 끔:** `.env`에 `ORCH_SHOW_AUDIT=false`(확인함: 답에 감사 로그 없음).
4. **반 행에도 "nothing new assessed since ...":** 반 요약과 반 재교육의 표준 행에도, 이전 스냅샷 뒤로 새 평가가 없으면 학생 추세 행과 같은 코드 안내가 붙습니다.

### 데모 후 할 일 (기록만, 구현 안 함)
- **실제 데이터 전에 접근 제어:** 교사별 계정과 볼 수 있는 반과 학생의 제한. 데모의 슈퍼 계정 하나와 API 키로는 실제 데이터에 부족합니다.
- **학생 DB만 꺼져도 `/readyz`가 실패:** 그때도 교육과정 경로는 동작하므로 두 부분을 따로 보고해야 합니다.
- **슬롯 채우기 POC**(모델은 `{2:average}`만 쓰고 숫자와 이름표는 코드가 채움): [claim-wording-plan.md](claim-wording-plan.md), 오너 결정 3.
- **설명 검사로 대체된 횟수를 세는 평가 지표**(RAG 리뷰).

**커밋 시점 리뷰 결과 (2026-12-04, 커밋을 막는 것은 없었음):**
- RAG 리뷰, 가능하면 데모 전: (1) 방향 검사가 부정을 무시함(변화 없는 행의 "has not improved"는 대체되고, 내려간 행의 "did not drop"은 통과); (2) 맞는 구간별 추세 문장("MP2 60.0%에서 65.0%로 올랐다")이 처음-최신만 비교해서 대체됨; (3) 숫자 앞의 등급 단어("mastered range at 65.0%")와 글로 쓴 1~10 인원("Seven students mastered")은 검사하지 않음.
- RAG 리뷰, 평가: 오너가 학생 사례 12개 검토; 위 세 가지 사례 추가; 학생 기준값과 기준치(통과, 대체, 거부 비율) 기록; C3를 반복 가능한 게이트 평가로.
- 보안 리뷰: `STUDENT_MIN_CLASS_SIZE`를 1로 둘 수 있음(하한 5 또는 경고?); 학생 데이터와 감사 로그가 함께 켜지면 시작 거부(감사 블록이 Open WebUI 채팅 기록에 저장됨); 접근 제어가 생기면 이름은 사용자 턴에서만 찾기; 연결 풀(지금은 쿼리마다 연결). 바로 고친 것: 이름이 웹 주소이면 고정 답에 그대로 보이지 않음.

### 상태
| # | 상태 |
|---|---|
| A1 | **통과** (2026-12-04, [결과](POC1-result.md#한국어)): `app_reader`로 SELECT 가능 (학생 960, 교직원 94, 반 248, 평가 1,840, 숙달도 89,822행); INSERT, UPDATE, DELETE, TRUNCATE, CREATE TABLE (mastery, public), CREATE SCHEMA 모두 거부됨 (42501) |
| A2, A3 | **통과** (2026-12-04, [결과](POC2-result.md#한국어)): 바뀐 계획으로 다시 확인: 이름으로 찾으면 교사 이름과 함께 "어느 반인가요?", 이름 + 교사면 한 수업, 공동 교사 Smith0001이 반 22 데이터에 도달; 두 공동 교사의 요약이 동일; Algebra 1 (3) 요약이 원본 답안 재계산과 일치 (167/167). 참고: 248개 행 모두 이름을 공유 (122는 서로 다른 이름의 수); `A.REI.3` / `A.REI.B.3` 따로 표시 |
| A4, A5 | **통과** (2026-12-04, [결과](POC3-result.md#한국어)): 전체 이름, 성, 데이터베이스 ID, SIS ID로 한 명; 이름 일부는 전체 수와 함께 최대 5명의 "누구인가요?" 목록; 철자 오류, 와일드카드, 없는 ID는 찾을 수 없음 (추측 없음). 추이: 누적 스냅샷 3개 날짜순, 두 수업의 성취기준은 수업별 표시; 반 25를 모든 스냅샷에서 원본 답안으로 재계산 (차이 0). 참고: 누적 점수는 내려갈 수 있음; 아주 넓은 이름 일부는 더 정확한 이름 요청 |
| A6 | **통과** (2026-12-04, [결과](POC4-result.md#한국어)): 답 종류를 올바르게 읽음 (Current 점수 42,481개 모두 설명됨, 예외 0; 이 데이터에는 `(no credit)` 값 없음); Algebra 1 Quiz 2 문항별 표가 독립 집계와 일치; 성취기준별 가장 많이 틀린 문항 작동. 빈틈: 문항 내용이 없음(자리표시자) → 다시 가르칠 것은 문항 번호만 말할 수 있음; S.ID.B.6은 문항 1개에 기반 |
| B1 | 데모 후로 보류 (기준: 121개 중 63개 일치) |
| B2 | 데모 후로 보류 (일부 확인: 20개 코드가 정렬을 통해 선수 학습 보유) |
| C1, C3 | **통과** (2026-12-04, [결과](POC5-result.md#한국어)): C1 학생 질문 15개 중 14개 정답, 교육과정 오분류 0; C3 7차: 모델 문장 38/40, 코드 문장 대체 1(실제 오류), 거부 1, 심은 틀린 숫자 거부 40/40, 노트 유지 40/40 (설명 검사와 코드가 계산한 숙달 비율 적용 후). 51개 게이트 전부 1.0 |
| C4 | 시작 전 |
| C2 | **승인** (2026-12-04): [C2-design.md](C2-design.md#한국어-요약); 질문 1-5 추천대로 결정. 다음: 구현 1단계 (예전 코드 짝 규칙과 학생별 틀린 문항 쿼리를 실제 데이터로 확인) |
| D1-D2 | 시작 전 |
