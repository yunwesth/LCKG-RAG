# POC 4 (A6) result: question analysis

[English](#english) · [한국어](#한국어)

Checklist: [student-analytics-poc.md](student-analytics-poc.md) (A6) · Script: [scripts/poc_a6.py](scripts/poc_a6.py)

---

## English

**Result: PASS** (2026-12-04). One gap matters for the demo's reteach answer: questions have no text (see below).

### Pass criteria (plan)
- One assessment: % correct per question and the most common wrong answer, from `responses`.
- Then the most-missed questions for one standard in one section (`assessment_questions.standard_code`).
- Full / partial / no credit / no response must be read correctly.
- The per-standard list is what the demo reteach answer uses.

### Setup
Read-only as `app_reader` ([POC 1](POC1-result.md)), Python `psycopg` 3. Rerun from `scripts/`:
`PGPASSWORD='<app_reader password>' python poc_a6.py`.

### How answers are read
Each value in `responses` (keyed by question number) is classified as one of:
- **full:** the key letter, or `Full credit` on a point-scored question.
- **partial:** ends with `(partial credit)`.
- **no credit:** ends with `(no credit)`.
- **no response:** `No response`.
- **wrong:** any other letter.

What the data actually holds (`Current`, all 42,481 results):
- Letter questions: the key, a wrong letter, or `No response`.
- Point-scored questions: `Full credit`, `Partial (partial credit)` or `No response`.
- Counts: full 372,916, wrong 75,995, partial 12,450, no response 6,149. **No `(no credit)` value exists in this data**, so that branch is handled but could not be tested on real rows.
- No question is ever missing from `responses`.

### Check 1: the reading explains every score (all 42,481 `Current` results)
Rule: letter questions give 1 point when full. The one point-scored question must then hold the rest of the score:
- all of its points for `Full credit`;
- none for `No response`;
- strictly between for partial.

**Result: 0 of 42,481 results break this rule.**

### Part 1: one assessment, per question
Algebra 1 Quiz 2 (assessment 178, section 25, `Current`, 24 students). The SQL result was compared with an independent tally in Python from the raw JSON: identical for every question.

| Q | Standard | Key | Full | Partial | Wrong | No resp. | % full | Most common wrong |
|---|---|---|---|---|---|---|---|---|
| 1 | F.IF.B.4 | C | 23 | 0 | 1 | 0 | 95.8 | B |
| 2 | A.SSE.A.1 | A | 23 | 0 | 1 | 0 | 95.8 | C |
| 3 | A.SSE.A.1 | C | 22 | 0 | 2 | 0 | 91.7 | A |
| 4 | F.IF.B.4 | B | 23 | 0 | 1 | 0 | 95.8 | C |
| 5 | A.REI.B.3 | A | 21 | 0 | 3 | 0 | 87.5 | C |
| 6 | F.IF.B.4 | A | 21 | 0 | 2 | 1 | 87.5 | C |
| 7 | F.IF.B.4 | D | 20 | 0 | 4 | 0 | 83.3 | A |
| 8 | A.REI.B.3 | C | 19 | 0 | 5 | 0 | 79.2 | A |
| 9 | F.IF.B.4 | A | 22 | 0 | 2 | 0 | 91.7 | D |
| 10 | F.IF.B.4 | B | 20 | 0 | 3 | 1 | 83.3 | A |
| 11 | A.CED.A.1 | A | 24 | 0 | 0 | 0 | 100.0 | - |
| 12 | A.REI.B.3 | A | 23 | 0 | 1 | 0 | 95.8 | B |
| 13 | A.REI.B.3 | Full credit | 16 | 8 | 0 | 0 | 66.7 | - |

### Part 2: most-missed questions for one standard (section 25, `Current`)
Ranked by the share of students fully right (partial counts as not fully right).

**S.ID.B.6** (the weakest standard in [POC 2](POC2-result.md)): only **one** question in the whole year.
- 78.3%: Algebra 1 Test 3 (Unit 3), question 1 (key C, 23 students).

**A.REI.B.3**, lowest first (11 questions in total):
| % fully right | Question |
|---|---|
| 66.7 | Quiz 2 (Unit 2), Q13 (point-scored) |
| 79.2 | Quiz 2 (Unit 2), Q8 (key C) |
| 82.6 | Test 6 (Unit 2), Q4 (key D) |
| 82.6 | Test 6 (Unit 2), Q11 (point-scored) |
| 87.0 | Test 3 (Unit 3), Q7; Test 6, Q1; Test 6, Q5 |
| ... | 4 more, up to 95.8 |

### Points for the demo answer
1. **Questions have no text.** All 20,254 `question_text` values are placeholders (`Question <n>`), and every `answer_*_text` is empty. The reteach answer can say "Quiz 2, question 8: 5 of 24 wrong, most chose A", but **not what the question asks**. On this data, the content to reteach can only come from the standard's code and description, and later from the KG (B, after the demo).
2. **Weak evidence must be visible.** S.ID.B.6 is the weakest standard but rests on one question. The answer should say how many questions a standard's score rests on.
3. **Partial credit is common on point-scored questions** (8 of 24 on Q13). "% fully right" alone makes them look worse than letter questions; showing full and partial side by side is fairer.
4. **The same standard under two codes:** `A.REI.3` questions are not in the A.REI.B.3 list (see [POC 2](POC2-result.md)); merging is B1, after the demo.

### Next
All A POCs are done. Next by the plan: the C2 design draft (for owner approval), then C1 + C3.

---

## 한국어

**결과: 통과** (2026-12-04). 단, 데모의 "다시 가르칠 것" 답변에 중요한 빈틈이 하나 있습니다: 문항에 내용이 없습니다 (아래).

### 통과 기준 (계획)
- 평가 하나: `responses`에서 문항별 정답률과 가장 흔한 오답.
- 그다음 한 반에서 한 성취기준의 가장 많이 틀린 문항 (`assessment_questions.standard_code`).
- 만점 / 부분 점수 / 0점 / 무응답을 올바르게 읽어야 함.
- 성취기준별 목록은 데모의 "다시 가르칠 것" 답변에 쓰임.

### 준비
`app_reader`로 읽기 전용 ([POC 1](POC1-result.md)), Python `psycopg` 3. `scripts/`에서 다시 실행:
`PGPASSWORD='<app_reader 비밀번호>' python poc_a6.py`.

### 답을 읽는 방법
`responses`(문항 번호가 키)의 각 값은 다음 중 하나로 분류합니다:
- **만점:** 정답 글자, 또는 점수형 문항의 `Full credit`.
- **부분 점수:** `(partial credit)`로 끝남.
- **0점:** `(no credit)`로 끝남.
- **무응답:** `No response`.
- **오답:** 그 외 글자.

실제 데이터 (`Current`, 결과 42,481개 전부):
- 객관식 문항: 정답, 틀린 글자, 또는 `No response`.
- 점수형 문항: `Full credit`, `Partial (partial credit)`, 또는 `No response`.
- 개수: 만점 372,916, 오답 75,995, 부분 점수 12,450, 무응답 6,149. **이 데이터에는 `(no credit)` 값이 없습니다.** 처리는 하지만 실제 행으로는 확인할 수 없었습니다.
- `responses`에서 빠진 문항은 없습니다.

### 검증 1: 읽은 방식이 모든 점수를 설명함 (`Current` 결과 42,481개 전부)
규칙: 객관식 문항은 만점이면 1점. 점수형 문항 하나가 나머지 점수를 가져야 합니다:
- `Full credit`이면 그 문항 점수 전부;
- `No response`면 0점;
- 부분 점수면 그 사이.

**결과: 42,481개 중 이 규칙을 어기는 결과 0개.**

### 1부: 평가 하나, 문항별
Algebra 1 Quiz 2 (평가 178, 반 25, `Current`, 학생 24명). SQL 결과를 원본 JSON에서 Python으로 따로 센 결과와 비교했고, 모든 문항에서 같았습니다.

| 문항 | 성취기준 | 정답 | 만점 | 부분 | 오답 | 무응답 | 만점 % | 가장 흔한 오답 |
|---|---|---|---|---|---|---|---|---|
| 1 | F.IF.B.4 | C | 23 | 0 | 1 | 0 | 95.8 | B |
| 2 | A.SSE.A.1 | A | 23 | 0 | 1 | 0 | 95.8 | C |
| 3 | A.SSE.A.1 | C | 22 | 0 | 2 | 0 | 91.7 | A |
| 4 | F.IF.B.4 | B | 23 | 0 | 1 | 0 | 95.8 | C |
| 5 | A.REI.B.3 | A | 21 | 0 | 3 | 0 | 87.5 | C |
| 6 | F.IF.B.4 | A | 21 | 0 | 2 | 1 | 87.5 | C |
| 7 | F.IF.B.4 | D | 20 | 0 | 4 | 0 | 83.3 | A |
| 8 | A.REI.B.3 | C | 19 | 0 | 5 | 0 | 79.2 | A |
| 9 | F.IF.B.4 | A | 22 | 0 | 2 | 0 | 91.7 | D |
| 10 | F.IF.B.4 | B | 20 | 0 | 3 | 1 | 83.3 | A |
| 11 | A.CED.A.1 | A | 24 | 0 | 0 | 0 | 100.0 | - |
| 12 | A.REI.B.3 | A | 23 | 0 | 1 | 0 | 95.8 | B |
| 13 | A.REI.B.3 | Full credit | 16 | 8 | 0 | 0 | 66.7 | - |

### 2부: 한 성취기준의 가장 많이 틀린 문항 (반 25, `Current`)
완전히 맞힌 학생 비율 순 (부분 점수는 완전히 맞힌 것으로 세지 않음).

**S.ID.B.6** ([POC 2](POC2-result.md)에서 가장 약한 성취기준): 한 해 전체에 문항이 **하나**뿐입니다.
- 78.3%: Algebra 1 Test 3 (Unit 3), 문항 1 (정답 C, 학생 23명).

**A.REI.B.3**, 낮은 것부터 (전체 11문항):
| 완전히 맞힌 % | 문항 |
|---|---|
| 66.7 | Quiz 2 (Unit 2), 13번 (점수형) |
| 79.2 | Quiz 2 (Unit 2), 8번 (정답 C) |
| 82.6 | Test 6 (Unit 2), 4번 (정답 D) |
| 82.6 | Test 6 (Unit 2), 11번 (점수형) |
| 87.0 | Test 3 (Unit 3), 7번; Test 6, 1번; Test 6, 5번 |
| ... | 4개 더, 최고 95.8 |

### 데모 답변을 위한 점
1. **문항에 내용이 없습니다.** `question_text` 20,254개가 모두 자리표시자(`Question <n>`)이고, `answer_*_text`는 모두 비어 있습니다. "다시 가르칠 것" 답변은 "Quiz 2의 8번: 24명 중 5명이 틀렸고 대부분 A를 골랐다"까지는 말할 수 있지만, **문항이 무엇을 묻는지는 말할 수 없습니다**. 이 데이터에서는 다시 가르칠 내용이 성취기준 코드와 설명에서만 나올 수 있고, 나중에 KG(B, 데모 이후)에서 나올 수 있습니다.
2. **근거가 약하면 보여줘야 합니다.** S.ID.B.6은 가장 약한 성취기준이지만 문항 하나에 기대고 있습니다. 답변은 그 점수가 몇 개 문항에 기반하는지 말해야 합니다.
3. **점수형 문항에서는 부분 점수가 흔합니다** (13번에서 24명 중 8명). "완전히 맞힌 %"만 보면 객관식 문항보다 더 나빠 보이므로, 만점과 부분 점수를 함께 보여주는 것이 공정합니다.
4. **한 성취기준이 두 코드로:** `A.REI.3` 문항은 A.REI.B.3 목록에 없습니다 ([POC 2](POC2-result.md) 참고). 합치는 일은 데모 이후의 B1입니다.

### 다음
A POC가 모두 끝났습니다. 계획상 다음: C2 설계 초안 (오너 승인용), 그다음 C1 + C3.
