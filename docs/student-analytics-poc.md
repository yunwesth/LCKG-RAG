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
- Langfuse content capture stays **off** for student data.
- POC only: **access control is not needed** now. Student access stays behind one Protocol so it can be added later.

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

### Proposed first release (3 questions)
1. "How is my *Algebra 1 (3)* section doing?" Mastery per standard, weakest first.
2. "How is *student name* doing?" Mastery per standard and change across marking periods.
3. "What should I reteach for *section / student*?" Weakest standards plus KG prerequisites when a link exists.

### POC list

#### A. Data: can we get the right numbers?
| # | POC | How to test | Pass if |
|---|---|---|---|
| A1 | Read-only access | Connect from Python as `app_reader`; try a SELECT and an INSERT | SELECT works, INSERT is refused |
| A2 | Find a teacher's classes | Pick a staff member; list their sections via `sections.teacher_id` | Correct sections; co-taught sections handled |
| A3 | Section summary | Average mastery per standard for one section, `Current` snapshot | Matches a hand calculation on 2-3 students |
| A4 | Student lookup by name | Full name, part of a name, student id; duplicate names | Exactly one match, or a "which one?" list |
| A5 | Trend over marking periods | One student, one standard, all snapshots | In date order; one standard in two classes gives two rows (handled) |
| A6 | Question analysis | One assessment: % correct per question, most common wrong answer from `responses` | Full / partial / no credit / no response read correctly |

#### B. Link to the KG
| # | POC | How to test | Pass if |
|---|---|---|---|
| B1 | Code normalisation | Function mapping student codes to KG codes (grade-band prefix, upper case, dashes, sub-letter forms such as `F.IF.C.7.B`) | More than 63 of 121 match; no wrong matches on a manual check |
| B2 | Prerequisites for a weak standard | Weak standard -> NJ node -> aligned standard -> `buildsTowards`, through the existing `KGTools` | Works end to end for the 20 known codes |

#### C. Agent: can the pipeline use it?
| # | POC | How to test | Pass if |
|---|---|---|---|
| C1 | Understand recognises the questions | Add the 3 question types; run about 15 sample questions | Right intent and section/student name in at least 14 of 15 |
| C2 | A new branch in the pipeline | Today Retrieve and the graph wiring (`orchestrator/graph.py`) assume a KG target. Student questions need their own path: Understand -> resolve student/section -> fetch analytics -> Synthesize -> Verify | A design the owner approves that adds this path without editing Retrieve (modular rule) |
| C3 | The model reports numbers correctly | Give `qwen3:14b` a table of computed numbers; ask for a teacher-friendly summary | No invented or changed numbers in 10 runs; Verify checks every number against the evidence |
| C4 | Speed | Time a full question | Under about 15 s (close to today's p50) |

#### D. Demo
| # | POC | How to test | Pass if |
|---|---|---|---|
| D1 | Works in Open WebUI | Ask the 3 demo questions at http://localhost:3000 | Readable answers with sources |
| D2 | Demo script | 3-5 fixed questions with a real section and student from the synthetic data | Same good answer every run (temperature 0) |

### Order
1. A1-A6: scripts only, no pipeline change (about half a day). Proves the numbers.
2. B1, then C2. C2 is the one design decision and needs owner approval.
3. C1, C3, C4, then D.

A and B are throwaway scripts outside the repo code; nothing in the pipeline changes until C2 is approved.

### Status
| # | Status |
|---|---|
| A1-A6 | not started |
| B1 | not started (baseline: 63/121 match) |
| B2 | partly checked (20 codes have prerequisites through alignment) |
| C1-C4 | not started |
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
- 학생 데이터에 대해 Langfuse 내용 기록은 **끈 상태**로 둡니다.
- POC 단계이므로 지금은 **접근 제어가 필요 없습니다**. 학생 데이터 접근은 Protocol 하나 뒤에 두어 나중에 추가할 수 있게 합니다.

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

### 첫 릴리스 제안 (질문 3개)
1. "내 *Algebra 1 (3)* 반은 어때?" 성취기준별 숙달도, 가장 약한 것부터.
2. "*학생 이름*은 어때?" 성취기준별 숙달도와 학기 구간(marking period)별 변화.
3. "*반 / 학생*에게 무엇을 다시 가르쳐야 해?" 가장 약한 성취기준과, 연결이 있으면 KG 선수 학습.

### POC 목록

#### A. 데이터: 올바른 숫자를 얻을 수 있는가?
| # | POC | 확인 방법 | 통과 기준 |
|---|---|---|---|
| A1 | 읽기 전용 접근 | Python에서 `app_reader`로 접속; SELECT와 INSERT 시도 | SELECT는 되고 INSERT는 거부됨 |
| A2 | 교사의 반 찾기 | 교직원 한 명을 골라 `sections.teacher_id`로 반 목록 조회 | 반 목록이 맞고, 공동 수업 반도 처리됨 |
| A3 | 반 요약 | 한 반의 성취기준별 평균 숙달도, `Current` 스냅샷 | 학생 2-3명 손 계산과 일치 |
| A4 | 이름으로 학생 찾기 | 전체 이름, 이름 일부, 학생 ID; 동명이인 | 정확히 한 명, 또는 "누구인가요?" 목록 |
| A5 | 학기 구간별 추이 | 학생 한 명, 성취기준 하나, 모든 스냅샷 | 날짜순; 같은 성취기준이 두 수업에 있으면 두 행(처리됨) |
| A6 | 문항 분석 | 평가 하나: 문항별 정답률, `responses`에서 가장 흔한 오답 | 만점 / 부분 점수 / 0점 / 무응답을 올바르게 읽음 |

#### B. KG 연결
| # | POC | 확인 방법 | 통과 기준 |
|---|---|---|---|
| B1 | 코드 정규화 | 학생 코드를 KG 코드로 바꾸는 함수 (학년대 접두어, 대문자, 대시, `F.IF.C.7.B` 같은 하위 문자 형식) | 121개 중 63개보다 많이 일치; 수동 확인에서 잘못된 일치 없음 |
| B2 | 약한 성취기준의 선수 학습 | 약한 성취기준 -> NJ 노드 -> 정렬된 성취기준 -> `buildsTowards`, 기존 `KGTools` 사용 | 알려진 20개 코드에서 처음부터 끝까지 동작 |

#### C. 에이전트: 파이프라인이 사용할 수 있는가?
| # | POC | 확인 방법 | 통과 기준 |
|---|---|---|---|
| C1 | Understand가 질문을 인식 | 질문 유형 3개 추가; 예시 질문 약 15개 실행 | 15개 중 14개 이상에서 의도와 반/학생 이름이 맞음 |
| C2 | 파이프라인의 새 분기 | 현재 Retrieve와 그래프 연결(`orchestrator/graph.py`)은 KG 대상을 전제로 함. 학생 질문은 별도 경로 필요: Understand -> 학생/반 확인 -> 분석 조회 -> Synthesize -> Verify | Retrieve를 수정하지 않고 이 경로를 추가하는 설계를 오너가 승인 (모듈화 규칙) |
| C3 | 모델이 숫자를 정확히 전달 | `qwen3:14b`에 계산된 숫자 표를 주고 교사용 요약 요청 | 10회 실행에서 지어내거나 바뀐 숫자 없음; Verify가 모든 숫자를 근거와 대조 |
| C4 | 속도 | 질문 하나 전체 시간 측정 | 약 15초 이하 (현재 p50과 비슷) |

#### D. 데모
| # | POC | 확인 방법 | 통과 기준 |
|---|---|---|---|
| D1 | Open WebUI에서 동작 | http://localhost:3000 에서 데모 질문 3개 | 출처가 있는 읽기 쉬운 답변 |
| D2 | 데모 스크립트 | 합성 데이터의 실제 반과 학생으로 고정 질문 3-5개 | 매 실행 같은 좋은 답변 (temperature 0) |

### 순서
1. A1-A6: 스크립트만, 파이프라인 변경 없음 (약 반나절). 숫자가 맞는지 증명.
2. B1, 그다음 C2. C2는 유일한 설계 결정이며 오너 승인이 필요.
3. C1, C3, C4, 그다음 D.

A와 B는 저장소 코드 밖의 일회용 스크립트입니다. C2가 승인될 때까지 파이프라인은 바뀌지 않습니다.

### 상태
| # | 상태 |
|---|---|
| A1-A6 | 시작 전 |
| B1 | 시작 전 (기준: 121개 중 63개 일치) |
| B2 | 일부 확인 (20개 코드가 정렬을 통해 선수 학습 보유) |
| C1-C4 | 시작 전 |
| D1-D2 | 시작 전 |
