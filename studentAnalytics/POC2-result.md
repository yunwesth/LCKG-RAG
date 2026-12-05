# POC 2 (A2 + A3) result: finding a section and summarising it

[English](#english) · [한국어](#한국어)

Checklist: [student-analytics-poc.md](student-analytics-poc.md) (A2, A3) · Script: [scripts/poc_a2_a3.py](scripts/poc_a2_a3.py)

---

## English

**Result: PASS** (2026-12-04).

**Rechecked against the updated plan (2026-12-04).** The first run passed the old criteria but did not test three new ones:
- section lookup by name;
- section lookup by name + teacher;
- the summary for a co-taught class seen from both teachers.

The script was extended with these checks and rerun: all pass.

### Pass criteria (updated plan)
- **A2:** correct sections for a teacher; a repeated name gives a "which one?" list showing the teachers; the co-teacher (Smith0001, section 23) reaches the class whose mastery is stored under section 22.
- **A3:** mean `mastery_score` per standard, `Current`, weakest first; matches a hand calculation on 2-3 students; both co-teachers get the same, non-empty result.

### Setup
Read-only as `app_reader` (see [POC 1](POC1-result.md)), Python `psycopg` 3 in a scratch venv. Rerun:
`PGPASSWORD='<app_reader password>' python scripts/poc_a2_a3.py`.

Test subjects (synthetic data):
- Smith0010 (staff 10): three Algebra 1 sections, one co-taught.
- Smith0001 (staff 1): co-teacher only.
- Section 25: `Algebra 1 (3)`, the demo candidate.

### A2 result 1: a teacher's sections
| Teacher | Section | Students | Co-teachers | Data read from |
|---|---|---|---|---|
| Smith0010 | 22 Algebra 1 (1) | 24 | John0001 Smith0001 | 22 |
| Smith0010 | 25 Algebra 1 (3) | 24 | - | 25 |
| Smith0010 | 27 Algebra 1 (5) | 24 | - | 27 |
| Smith0001 | 23 Algebra 1 (1) | 24 | John0010 Smith0010 | **22** |
| Smith0001 | 2 English 9 (1) | 24 | John0002 Smith0002 | **1** |

How it works:
- A co-taught class is one `sections` row per teacher.
- The rows share `source_id` up to the `:T<teacher>` suffix (for example `gen:HS1-ALG1:1`).
- The query groups rows on that key and picks the row that holds the data.

### A2 result 2: a section by name (new)
The lookup returns one result per *class*: a co-taught pair is one class listing both teachers. The name must match exactly (any letter case); it is never completed or guessed.

| Asked | Classes found | Outcome |
|---|---|---|
| `Algebra 1 (3)` | 2: Smith0010 (data 25), Smith0057 (data 149) | "which one?" with teacher names |
| `algebra 1 (3)` + `Smith0010` | 1 (data 25) | answer |
| `Algebra 1 (1)` | 2: Smith0001 + Smith0010 (data 22), Smith0048 + Smith0057 (data 146) | "which one?", each co-taught pair shown once |
| `Algebra 1 (1)` + `Smith0001` | 1 (data 22) | the co-teacher reaches the shared class |
| `Algebra 1` (partial) | 0 | "not found" (no completion) |
| `Algebra 9 (9)` | 0 | "not found" |

### A3 result 1: Algebra 1 (3), `Current`, weakest first
| Standard | Average mastery | Lowest | Students | Below 0.8 |
|---|---|---|---|---|
| S.ID.B.6 | 0.7826 | 0.000 | 23 | 5 |
| A.REI.B.3 | 0.8769 | 0.583 | 24 | 6 |
| A.REI.3 | 0.8770 | 0.684 | 24 | 7 |
| F.IF.B.4 | 0.8956 | 0.636 | 24 | 3 |
| A.CED.A.1 | 0.9115 | 0.750 | 24 | 3 |
| A.SSE.A.1 | 0.9251 | 0.682 | 24 | 1 |
| F.LE.A.1 | 0.9381 | 0.750 | 24 | 1 |

**Check (stronger than the planned 2-3 students):**
- Every stored per-student mastery value in the section was recomputed independently from the raw answers (`student_results.responses` + `assessment_questions`).
- Rule used: letter questions are worth 1 point if the answer equals the key; the one point-scored question gets the rest of the score.
- Result: 167 stored rows, 167 recomputed, **0 differ** (tolerance 0.00001, the stored rounding).
- Students 3, 9 and 10 are printed in full by the script as the worked example.
- S.ID.B.6 has 23 students because one student has no result for the only test that covers it.

### A3 result 2: co-taught class from both teachers (new)
| Class | Rows compared | Result |
|---|---|---|
| Algebra 1 (1), Smith0010 + Smith0001 | 22 and 23 | identical, 7 standards |
| English 9 (1), Smith0002 + Smith0001 | 1 and 2 | identical, 6 standards |

### Correction to the plan's data facts
The plan says "122 of 248 section rows share a name with another section". Rechecked:
- **122** is the number of *distinct* section names.
- Every one of them is used by more than one class (the two schools mirror each other), so **all 248 rows** share their name with another class.
- The conclusion is the same, only stronger: a section name alone is never enough, so the "which one?" step will trigger for every name-only question on this data.

### Findings the tool must handle
1. **Co-taught data lives on one row only.** In all 4 co-taught pairs, assessments and mastery sit on one teacher's row. Without the mapping, the co-teacher's row gives an empty summary. 18 of 248 sections have no mastery at all (4 are these co-teacher rows).
2. **Section names always repeat** (see the correction above). The demo either answers a "which one?" turn or names the teacher in the question, as the plan says.
3. **One standard can appear under two codes.** `A.REI.3` and `A.REI.B.3` are both listed, with near-equal averages. The demo answer should not present them as two different skills without a note. Merging them belongs to B1, which is deferred until after the demo.

### Assumptions (not owner decisions)
- "Below 0.8" is a POC cut-off for illustration only. The real threshold (or bands such as mastered / near / not yet) needs the owner's decision.
- The teacher list (result 1) is looked up by staff id. In the demo there is no teacher identity (super account), so section questions go through the name lookup (result 2).

### Next
POC 3 (A4 + A5): look up a student by name or id, then trace their mastery across marking periods.

---

## 한국어

**결과: 통과** (2026-12-04).

**바뀐 계획으로 다시 확인 (2026-12-04).** 처음 실행은 이전 기준으로는 통과했지만 새 기준 세 가지를 확인하지 않았습니다:
- 이름으로 반 찾기;
- 이름 + 교사로 반 찾기;
- 공동 수업 반을 두 교사 각각의 입장에서 요약.

스크립트에 이 확인을 추가해 다시 실행했고, 모두 통과했습니다.

### 통과 기준 (바뀐 계획)
- **A2:** 교사의 반 목록이 정확함; 겹치는 이름이면 교사 이름이 보이는 "어느 반인가요?" 목록; 공동 교사(Smith0001, 반 23)가 숙달도가 반 22에 저장된 수업에 도달.
- **A3:** 성취기준별 평균 `mastery_score`, `Current`, 약한 것부터; 학생 2-3명 손 계산과 일치; 두 공동 교사가 같고 비어 있지 않은 결과를 받음.

### 준비
`app_reader`로 읽기 전용 ([POC 1](POC1-result.md) 참고), 임시 venv의 Python `psycopg` 3. 다시 실행:
`PGPASSWORD='<app_reader 비밀번호>' python scripts/poc_a2_a3.py`.

대상 (합성 데이터):
- Smith0010 (교직원 10): Algebra 1 반 3개, 그중 1개는 공동 수업.
- Smith0001 (교직원 1): 공동 교사로만 참여.
- 반 25: `Algebra 1 (3)`, 데모 후보.

### A2 결과 1: 교사의 반
| 교사 | 반 | 학생 수 | 공동 교사 | 데이터를 읽는 행 |
|---|---|---|---|---|
| Smith0010 | 22 Algebra 1 (1) | 24 | John0001 Smith0001 | 22 |
| Smith0010 | 25 Algebra 1 (3) | 24 | - | 25 |
| Smith0010 | 27 Algebra 1 (5) | 24 | - | 27 |
| Smith0001 | 23 Algebra 1 (1) | 24 | John0010 Smith0010 | **22** |
| Smith0001 | 2 English 9 (1) | 24 | John0002 Smith0002 | **1** |

작동 방식:
- 공동 수업 반은 교사마다 `sections` 행이 하나씩 있습니다.
- 이 행들은 `:T<교사>` 접미사 앞까지 같은 `source_id`를 공유합니다 (예: `gen:HS1-ALG1:1`).
- 쿼리는 이 키로 행을 묶고 데이터가 있는 행을 고릅니다.

### A2 결과 2: 이름으로 반 찾기 (새로 추가)
결과는 *수업* 단위로 하나씩 나옵니다. 공동 수업 쌍은 두 교사를 함께 보여주는 하나의 수업입니다. 이름은 정확히 일치해야 하며 (대소문자 무관), 자동 완성하거나 추측하지 않습니다.

| 질문 | 찾은 수업 | 결과 |
|---|---|---|
| `Algebra 1 (3)` | 2: Smith0010 (데이터 25), Smith0057 (데이터 149) | 교사 이름과 함께 "어느 반인가요?" |
| `algebra 1 (3)` + `Smith0010` | 1 (데이터 25) | 답변 |
| `Algebra 1 (1)` | 2: Smith0001 + Smith0010 (데이터 22), Smith0048 + Smith0057 (데이터 146) | "어느 반인가요?", 공동 수업 쌍은 한 번씩만 표시 |
| `Algebra 1 (1)` + `Smith0001` | 1 (데이터 22) | 공동 교사가 공유 수업에 도달 |
| `Algebra 1` (일부) | 0 | "찾을 수 없음" (자동 완성 없음) |
| `Algebra 9 (9)` | 0 | "찾을 수 없음" |

### A3 결과 1: Algebra 1 (3), `Current`, 약한 것부터
| 성취기준 | 평균 숙달도 | 최저 | 학생 수 | 0.8 미만 |
|---|---|---|---|---|
| S.ID.B.6 | 0.7826 | 0.000 | 23 | 5 |
| A.REI.B.3 | 0.8769 | 0.583 | 24 | 6 |
| A.REI.3 | 0.8770 | 0.684 | 24 | 7 |
| F.IF.B.4 | 0.8956 | 0.636 | 24 | 3 |
| A.CED.A.1 | 0.9115 | 0.750 | 24 | 3 |
| A.SSE.A.1 | 0.9251 | 0.682 | 24 | 1 |
| F.LE.A.1 | 0.9381 | 0.750 | 24 | 1 |

**검증 (계획했던 학생 2-3명보다 강함):**
- 반에 저장된 학생별 숙달도 값 전부를 원본 답안(`student_results.responses` + `assessment_questions`)에서 독립적으로 다시 계산했습니다.
- 사용한 규칙: 객관식 문항은 정답이면 1점, 점수형 문항 하나는 총점의 나머지.
- 결과: 저장된 행 167개, 다시 계산한 행 167개, **차이 0개** (허용 오차 0.00001, 저장된 반올림 단위).
- 학생 3, 9, 10은 스크립트가 전부 출력합니다 (손 계산 예시).
- S.ID.B.6은 학생이 23명입니다. 이 성취기준을 다루는 유일한 시험에 한 학생의 결과가 없기 때문입니다.

### A3 결과 2: 두 교사 입장에서 본 공동 수업 반 (새로 추가)
| 수업 | 비교한 행 | 결과 |
|---|---|---|
| Algebra 1 (1), Smith0010 + Smith0001 | 22와 23 | 동일, 성취기준 7개 |
| English 9 (1), Smith0002 + Smith0001 | 1과 2 | 동일, 성취기준 6개 |

### 계획의 데이터 사실 정정
계획에는 "248개 반 행 중 122개가 다른 반과 이름을 공유"라고 되어 있습니다. 다시 확인한 결과:
- **122**는 *서로 다른* 반 이름의 수입니다.
- 그 이름 하나하나가 둘 이상의 수업에서 쓰이므로 (두 학교가 서로 같은 구성), **248개 행 모두** 다른 수업과 이름을 공유합니다.
- 결론은 같고 더 강해집니다: 반 이름만으로는 절대 충분하지 않으므로, 이 데이터에서는 이름만 있는 질문마다 "어느 반인가요?" 단계가 나옵니다.

### 도구가 처리해야 할 발견 사항
1. **공동 수업 데이터는 한 행에만 있습니다.** 공동 수업 4쌍 모두, 평가와 숙달도는 한 교사의 행에만 있습니다. 연결이 없으면 공동 교사의 행에서는 빈 요약이 나옵니다. 248개 반 중 18개는 숙달도가 전혀 없습니다 (그중 4개가 이런 공동 교사 행).
2. **반 이름은 항상 겹칩니다** (위 정정 참고). 데모는 계획대로 "어느 반인가요?" 턴에 답하거나, 질문에 교사 이름을 넣습니다.
3. **한 성취기준이 두 코드로 나올 수 있습니다.** `A.REI.3`와 `A.REI.B.3`가 둘 다 있고 평균도 거의 같습니다. 데모 답변에서 이를 설명 없이 서로 다른 두 기술로 보여주면 안 됩니다. 합치는 일은 데모 이후로 미룬 B1에 속합니다.

### 가정 (오너 결정 아님)
- "0.8 미만"은 예시용 POC 기준일 뿐입니다. 실제 기준(또는 숙달 / 근접 / 미달 같은 구간)은 오너가 정해야 합니다.
- 교사의 반 목록(결과 1)은 교직원 ID로 조회했습니다. 데모에는 교사 신원이 없으므로 (슈퍼 계정), 반 질문은 이름 찾기(결과 2)를 거칩니다.

### 다음
POC 3 (A4 + A5): 이름이나 ID로 학생을 찾고, 학기 구간별 숙달도 변화를 추적.
