# POC 5 (C1 + C3) result: Understand and number reporting

[English](#english) · [한국어](#한국어)

Checklist: [student-analytics-poc.md](student-analytics-poc.md) (C1, C3) · Claim fix: [claim-wording-plan.md](claim-wording-plan.md) · Scripts: [scripts/poc_c1.py](scripts/poc_c1.py), [scripts/poc_c3.py](scripts/poc_c3.py) · Last C3 drafts: [scripts/poc_c3_drafts.txt](scripts/poc_c3_drafts.txt)

---

## English

**Result: C1 PASS, C3 PASS** (2026-12-04, on the built C2 code). The 51-case gate passes (all 1.0).

### C1: Understand recognises the student questions
- Setup: the real `orchestrator/understand.py` (with the 3 student intents) against `qwen3:14b`, `OLLAMA_THINK=false`. 15 student questions and 10 curriculum questions.
- Pass (plan): right intent and names in at least 14 of 15. No curriculum question routed to the student path. Names copied as written, never completed.
- Result: **PASS** (2026-12-04, rerun on the final prompt).
  - Student questions right: 14/15.
  - Curriculum questions sent to the student path: 0/10.
  - Every name was copied as written, including a misspelled one ("Jane0003 Deo0003"), a bare first name ("Jane") and ids ("241").
  - Understand time per question: median 2.2 s, max 2.6 s.
  - The one miss: "How are the students in Algebra 1 (3) with Smith0010 doing on A.REI.B.3?" came back as `student_progress` with the class filled and no student; it should be `section_summary`. Not fixed. The class summary covers the same data, and a student intent without a student cannot fetch a student.
  - Gate side effect found and fixed: the new prompt made Understand shorten a lesson title ("Length Measurements within 120 Units" -> "Length measurements", 5/5 runs; the old prompt kept it 5/5). The 51-case gate failed on `lesson-03` (50/51). One line added to the `concept` field ("for a lesson, the lesson title exactly as written"). After that the gate is all 1.0 again (p50 6.9 s, p95 12.1 s), and C1 above was rerun on this prompt.

### C3: the model reports the code-written numbers correctly
**Setup**
- Live synthetic data, read-only as `app_reader`.
- Built with the real evidence builders. Four questions:
  - class summary and class reteach for `Algebra 1 (3)` with Smith0010;
  - student progress and student reteach for `Jane0241 Doe0241`.
- Each question runs 10 times through `synthesize_student` at the model's default temperature, then through `verify_student`.
- Each draft is checked again with one number changed (the planted wrong number).

**Pass:**
- the planted number is refused 40/40;
- every code-written note reaches the reply 40/40;
- the model text is shown in at least 9 of 10 runs (36/40).

**Final run (7)**

| Outcome (of 40) | Count |
|---|---|
| Model text shown (all checks passed) | **38** |
| Model text replaced by a code-written sentence + table (claim check) | 1 |
| Refused (number or citation check) | 1 |
| Planted wrong number refused | 40 |
| All code-written notes in the reply | 40 |
| Model time per summary | median 7.8 s, max 14.5 s |

- The one fallback was a real misreading: class reteach run 9 wrote "87.7% of students mastered". 87.7% is the class average for A.REI.B.3; the share who mastered is 75.0% (18 of 24).
- The one refusal: student reteach run 10 put question numbers 1 and 4 in a sentence that cited a different row.
- Read by hand: every "X% of students mastered" in the 38 passed drafts matches the code-computed share of its standard (78.3% S.ID.B.6, 75.0% A.REI.B.3, 70.8% A.REI.3, 87.5% F.IF.B.4 / A.CED.A.1, 95.8% A.SSE.A.1 / F.LE.A.1).
- No wrong number or wrong number-claim reached the teacher in these 40 runs.

**How it got there (runs 1-7)**

| Run | Passed | Fallback | Refused | What changed after it |
|---|---|---|---|---|
| 1 | 36 | - | 4 | Dates spelled out and a table added; prompt rules for both |
| 2 | - | - | - | Crashed, no result |
| 3 | 17 | - | 23 | Per-sentence check too strict (right number, neighbouring citation; dates from notes); numbers may come from rows named by code and from any note |
| 4 | 38 | - | 2 | Reading the drafts showed nearly every class reteach said "78.3% of students mastered": the number check cannot see a right number with a wrong meaning. Claim check built ([claim-wording-plan.md](claim-wording-plan.md)) |
| 5 | 31 | 8 | 1 | Reviewers (rag, python) found false fallbacks on true sentences and missed misreadings; fixed with tests |
| 6 | 30 | 6 | 4 | 5 of 6 fallbacks were "78.3% of students mastered" on S.ID.B.6, which is TRUE there |
| 7 | **38** | 1 | 1 | PASS |
| 8 | 36 | 2 | 2 | PASS, rerun after the owner's privacy changes (no "lowest student score", small rows hidden, "nothing new" on class rows). Both fallbacks were real misreadings (A.REI.B.3 given S.ID.B.6's share "78.3% (18 of 23)"; the average 87.7% called "mastered"); refusals: an invented "more than 10 questions" and a citation slip |

**Root cause found in run 6 (owner):** the problem was in the code, not the model.
- The evidence gave band counts ("18 mastered ... of 23") but never the share of students who mastered.
- S.ID.B.6 rests on one all-or-nothing question, so average = share correct = share mastered = 18/23 = 78.3%. The claim check had a blanket rule ("no number is a share who mastered") and rejected true sentences.
- Fix: the code computes "X% of students mastered (m of n)" for every standard (role `share_mastered`). The claim check allows "X% of students mastered" only when X is that share for the standard the sentence names.

**What the checks cover, and what they do not**
- Covered, in code:
  - every number is in the evidence and in a row the sentence cites or names;
  - no links or markup;
  - codes exist.
  - Five fixed misreadings: a score read as a share of students, a band word that is not the score's band, a wrong band count, a comparative in front of a copied percent, and a trend direction that contradicts the row.
- Not covered:
  - sentences without numbers ("the class struggles with graphing");
  - phrasings outside the fixed patterns;
  - a direction claim about one step ("dropped at MP2, then rose") is compared with the overall change.
- Sample: 4 questions × 10 runs on demo data. This is not a guarantee for other classes or wordings.

**Left for later:** slot filling (`{2:average}`) as a post-demo POC (owner decision 3); an eval metric that counts fallbacks; C4 (speed).

---

## 한국어

**결과: C1 통과, C3 통과** (2026-12-04, 구현된 C2 코드 기준). 51개 게이트도 통과(전부 1.0).

### C1: Understand가 학생 질문을 인식
- 실제 `orchestrator/understand.py`(학생 의도 3개 포함)를 `qwen3:14b`로 실행했습니다(`OLLAMA_THINK=false`). 학생 질문 15개와 교육과정 질문 10개입니다.
- 통과 기준: 15개 중 14개 이상에서 의도와 이름이 맞을 것. 교육과정 질문이 학생 경로로 가지 않을 것. 이름은 그대로 복사하고 완성하지 않을 것.
- 결과: **통과** (2026-12-04, 최종 프롬프트로 재실행).
  - 학생 질문 15개 중 14개가 맞았습니다.
  - 교육과정 질문 10개 중 학생 경로로 간 것은 0개입니다.
  - 이름은 모두 쓰인 그대로 복사됐습니다. 철자가 틀린 "Jane0003 Deo0003", 이름만 쓴 "Jane", 번호 "241"도 포함합니다.
  - Understand 시간은 중앙값 2.2초, 최대 2.6초입니다.
  - 틀린 1개: "How are the students in Algebra 1 (3) with Smith0010 doing on A.REI.B.3?"가 `section_summary`가 아니라 `student_progress`(반만 채워지고 학생 없음)로 분류됐습니다. 고치지 않았습니다. 반 요약에 같은 데이터가 있고, 학생이 없는 학생 의도로는 학생을 조회할 수 없습니다.
  - 게이트에서 발견해 고친 것: 새 프롬프트 때문에 Understand가 레슨 제목을 줄여 썼습니다("Length Measurements within 120 Units" -> "Length measurements", 5/5회. 옛 프롬프트는 5/5회 그대로). 그래서 51개 게이트가 `lesson-03`에서 실패했습니다(50/51). `concept` 설명에 "레슨이면 제목을 쓰인 그대로" 한 줄을 넣은 뒤 게이트가 다시 전부 1.0이 됐습니다(p50 6.9초, p95 12.1초). 위 C1은 이 프롬프트로 다시 돌린 결과입니다.

### C3: 모델이 코드가 쓴 숫자를 정확히 전달
**설정**
- 실제 합성 데이터를 `app_reader`로 읽기 전용으로 사용했습니다.
- 실제 근거 생성 코드로 질문 4개를 만들었습니다:
  - `Algebra 1 (3)`(Smith0010) 반 요약, 반 재교육;
  - `Jane0241 Doe0241` 학생 진도, 학생 재교육.
- 질문마다 기본 온도로 10회 요약하고 검사했습니다.
- 초안마다 숫자 하나를 바꿔(심은 틀린 숫자) 다시 검사했습니다.

**통과 기준:**
- 심은 숫자 거부 40/40;
- 노트 유지 40/40;
- 모델 문장 표시 10회 중 9회 이상(36/40).

**최종 7차**
- 결과: 모델 문장 그대로 **38**, 코드 문장과 표로 대체 1, 거부 1. 심은 숫자 거부 40/40, 노트 유지 40/40. 모델 시간은 중앙값 7.8초, 최대 14.5초입니다.
- **대체 1건은 진짜 오류입니다:** "87.7% of students mastered"라고 썼지만, 87.7%는 A.REI.B.3의 반 평균이고 숙달 비율은 75.0%(24명 중 18명)입니다.
- **거부 1건은 문항 번호 1, 4를 다른 줄을 인용한 문장에 쓴 경우입니다.**
- **직접 대조:** 통과한 38건의 "X% of students mastered"는 모두 그 표준의 코드 계산 숙달 비율과 같습니다.
- 40회 동안 틀린 숫자나 틀린 숫자 설명은 교사에게 나가지 않았습니다.

**과정 (1~7차):**
- 1차는 36/40입니다. 날짜를 글로 풀어 쓰고 표를 덧붙여서 프롬프트 규칙을 추가했습니다.
- 2차는 중단되어 결과가 없습니다.
- 3차는 17/40입니다. 문장별 검사가 너무 엄격했습니다.
- 4차는 38/40이지만, 초안을 읽어 보니 반 재교육 대부분이 "78.3% of students mastered"라고 써서 설명 검사를 만들었습니다.
- 5차(31/8/1)와 6차(30/6/4)에서는 리뷰를 반영했습니다. 6차 대체 6건 중 5건은 S.ID.B.6의 사실인 문장이었습니다.
- 7차는 38/1/1로 **통과**했습니다.
- 8차(36/2/2, **통과**)는 오너의 개인정보 결정(최저 점수 제거, 작은 행 숨김, 반 행의 "nothing new") 뒤에 다시 돌린 것입니다. 대체 2건은 모두 진짜 오류이고(A.REI.B.3에 S.ID.B.6의 비율을 붙임, 평균 87.7%를 숙달이라 부름), 거부 2건은 지어낸 "10개 넘는 문항"과 인용 실수입니다.

**6차에서 찾은 원인 (오너):** 문제는 모델이 아니라 코드였습니다.
- 근거에는 등급별 인원만 있고 숙달 비율이 없었습니다.
- S.ID.B.6는 문항이 1개(맞으면 100, 틀리면 0)라서 평균 = 정답 비율 = 숙달 비율 = 18/23 = 78.3%입니다. 그래서 그 문장은 사실이었는데, 검사는 "숙달 비율이라는 숫자는 없다"는 일괄 규칙으로 막았습니다.
- 수정: 코드가 표준마다 "X% of students mastered (m of n)"를 계산해 넣습니다. 검사는 문장이 이름을 댄 표준의 그 비율일 때만 허용합니다.

**검사 범위:**
- 코드로 확인하는 것:
  - 모든 숫자가 근거에 있고, 문장이 인용하거나 이름을 댄 줄에 있는지;
  - 링크와 마크업이 없는지;
  - 코드가 실제로 있는지;
  - 정해진 잘못된 설명 5가지.
- 확인하지 않는 것:
  - 숫자 없는 해석 문장;
  - 정해진 패턴 밖의 표현;
  - 한 구간의 방향 주장(전체 변화와 비교함).
- 표본은 데모 데이터의 질문 4개 × 10회이고, 다른 반이나 표현까지 보장하지는 않습니다.

**나중에 할 일:** 슬롯 채우기 POC(데모 후, 오너 결정 3), 대체 횟수를 세는 평가 지표, C4(속도).
