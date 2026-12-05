# Plan: right number, wrong meaning (student answers)

Status: DECIDED and BUILT (2026-12-04): owner chose 1 = yes, 2 = (c), 3 = yes (slot filling on the post-demo POC
list). Steps 1 and 2 are built (`orchestrator/student/claims.py`, tests `tests/test_student_claims.py`); step 3
(C3 rerun) result goes in the C3 result doc.
Built differently from the plan text (2026-12-04): (1) the false-refusal guard uses the 10 C3 run 4 drafts that
have no misreading, not any 10 that passed: all 9 passing class-reteach drafts said "78.3% of students mastered
it", and student progress run 1 said a falling standard "showed recent gains"; those went to the must-refuse
list. (2) The prompt also says not to put above/below/about/nearly before a copied number (prevents check 4).
(3) A direction word with no code before it applies to the next code ("improved on 6.1.12.GEOGI.12.A").
(4) Only claim-check failures fall back to the code-written sentence; number, code and link failures are still
refused.
Related: `C2-design.md` (owner decision 3: strict number check), C3 drafts in `scripts/poc_c3_drafts.txt`.

## 1. The problem

`orchestrator/student/verify.py` checks that every number in the model's summary appears in a row cited (or named by
code) in the same sentence. It does not check what the sentence says the number means.

Found in C3 run 3: the model wrote "only 78.3% of students mastered it". 78.3% is the class average score for
S.ID.B.6, not a share of students. The number check passes because 78.3% is in the cited row.

Related misreadings that the current check also lets through:

| Kind | Example | Truth in the row |
|---|---|---|
| Score read as a share of students | "78.3% of students mastered it" | class average score 78.3% |
| Band word contradicts the row | "78.3% (mastered)" | band is near |
| Band counts swapped | "5 students mastered" | 5 is the not-yet count |
| Comparative before a copied number | "above 87.7%" | exactly 87.7% |
| Direction word contradicts the trend | "improved" | change since MP1: down |

## 2. Plan

### Step 1: prevent (evidence wording + prompt)
- `orchestrator/student/evidence.py`: give each fact its meaning in the label.
  `average 78.3% (near)` becomes `class average score 78.3% (near)`;
  `by band: 18 mastered, 0 near, 5 not yet` becomes `students by band: 18 mastered, 0 near, 5 not yet (of 24)`.
  The table (`render_table`) uses the same facts, so the teacher sees the same labels.
- `orchestrator/student/synthesize.py` SYSTEM prompt, one rule: "A percent is a score unless its line says 'of
  students'. Never write 'X% of students' unless the evidence line says so."
- This lowers the rate; it guarantees nothing.

### Step 2: detect (code-only claim check, no model)
- When the evidence is built, record the role of each number per row: `score`, `share_of_students` (the
  "fully right" percent of question rows), `student_count`, `question_count`, `band_count:<band>`, `date`.
  New field on `StudentRow` (e.g. `roles: dict[str, str]`) filled where the facts are written.
- New module `orchestrator/student/claims.py`, called once from `verify_student._check` after the number checks.
  `orchestrator/verify.py` (KG path) is not touched. Checks per sentence, against the rows that sentence may use:
  1. "N% of (the) students/class/learners" or "N% ... mastered": N must have role `share_of_students`.
  2. A band word next to a score (same parentheses or within a few words) must equal that row's band.
  3. "N (students) mastered/near/not yet": N must equal that band's count.
  4. above/below/over/under/more than/less than/about/nearly/almost right before a copied number: refuse
     (copied numbers are exact).
  5. In a trend sentence, improved/rose/increased/dropped/fell/declined must match the row's change word.
- Each failure gives a `verify_reason` naming the check, like the existing ones.

### Step 3: measure and record
- Rerun C3. Targets: no misreading passes; at most 1 refusal in 10 runs.
- Write this case and the leftover risk into the C3 result doc. Leftover risk: interpretation sentences such as
  "the class struggles most" are still not checked; the code-written table under the summary stays.
- Only the student path changes. The 51-case gate should not be affected; it still runs as already planned
  (Understand changed in C2).

## 3. Tests (written first, `ecc:tdd-guide`)
- New `tests/test_student_claims.py` with fixed drafts, no model:
  - must refuse: the run 3 sentence and one draft per row of the table in section 1;
  - must pass: all 10 drafts that passed in C3 (`scripts/poc_c3_drafts.txt`), so the new check does not refuse good
    answers (false-refusal guard).
- Update tests in `tests/test_student_evidence.py` / `tests/test_student_path.py` that assert the old fact labels.
- After coding: `ecc:python-reviewer`, `ecc:rag-pipeline-reviewer`; `make test`, `ruff`.

## 4. Options not chosen

| Option | Why not now |
|---|---|
| Slot filling: the model writes `{2:average}`, code inserts "class average score 78.3%" | Strongest (number and meaning come together), but it is unknown whether `qwen3:14b` writes slots reliably; needs its own POC. Candidate after the demo. |
| LLM judge (a second model call checks each sentence) | Slow, and the judge itself is unreliable without its own eval set. |

## 5. Owner decisions

1. Build steps 1 and 2 now, before the demo? Recommended: yes.
2. What happens when the check fails?
   - (a) refuse, as today;
   - (b) rerun Synthesize once with the reason (graph change, more latency);
   - (c) drop the model text and answer with one code-written sentence plus the table.
   Recommended: (c), so the demo shows no refusal and every word on screen is written by code.
3. Put slot filling on the post-demo POC list?

## 6. Files

| File | Change |
|---|---|
| `orchestrator/student/models.py` | `StudentRow` gets a number-role field |
| `orchestrator/student/evidence.py` | clearer fact labels; fill number roles |
| `orchestrator/student/synthesize.py` | one prompt rule |
| `orchestrator/student/claims.py` | NEW: claim checks |
| `orchestrator/student/verify.py` | one call to `claims.check` |
| `tests/test_student_claims.py` | NEW |
| C3 result doc | this case + leftover risk |

---

# 계획: 숫자는 맞는데 뜻이 틀린 경우 (학생 답변) — 한국어

상태: 결정 완료, 구현 완료 (2026-12-04). 오너 결정: 1 = 예, 2 = (c), 3 = 예(슬롯 채우기는 데모 후 POC 목록).
1~2단계 구현(`orchestrator/student/claims.py`, 테스트 `tests/test_student_claims.py`). 3단계(C3 재실행) 결과는 C3 결과
문서에 적습니다.
계획서와 다르게 만든 점 (2026-12-04): (1) 잘못된 거부 방지용 초안은 C3 4차에서 통과한 것 중 오류가 없는 10개입니다.
통과한 반 재교육 초안 9개가 모두 "78.3% of students mastered it"라고 썼고, 학생 진도 1차는 하락한 표준을
"recent gains"라고 써서 이들은 거부 목록으로 옮겼습니다. (2) 프롬프트에 "옮긴 숫자 앞에 above/below/about/nearly를
쓰지 마라"도 넣었습니다(검사 4 예방). (3) 앞에 코드가 없는 방향 단어는 바로 뒤의 코드에 적용합니다.
(4) 코드 문장으로 대체하는 것은 설명 검사 실패뿐이고, 숫자·코드·링크 검사 실패는 지금처럼 거부합니다.
관련 문서: `C2-design.md` (오너 결정 3: 숫자 엄격 검사), C3 초안은 `scripts/poc_c3_drafts.txt`.

## 1. 문제

`orchestrator/student/verify.py`는 모델 요약의 모든 숫자가 같은 문장에서 인용한(또는 코드로 이름을 댄) 행에 있는지 확인합니다.
그 숫자가 문장에서 무슨 뜻으로 쓰였는지는 확인하지 않습니다.

C3 3차 실행에서 발견: 모델이 "only 78.3% of students mastered it"라고 썼습니다. 78.3%는 S.ID.B.6의 반 평균 점수이지
학생 비율이 아닙니다. 78.3%가 인용한 행에 있으므로 숫자 검사는 통과합니다.

현재 검사가 같은 방식으로 통과시키는 다른 잘못된 설명:

| 종류 | 예 | 실제 행의 내용 |
|---|---|---|
| 점수를 학생 비율로 읽음 | "78.3% of students mastered it" | 반 평균 점수 78.3% |
| 등급 단어가 행과 반대 | "78.3% (mastered)" | 등급은 near |
| 등급별 인원을 바꿔 씀 | "5 students mastered" | 5는 not yet 인원 |
| 그대로 옮긴 숫자 앞의 비교어 | "above 87.7%" | 정확히 87.7% |
| 방향 단어가 추세와 반대 | "improved" | MP1 대비 변화: 하락 |

## 2. 계획

### 1단계: 예방 (근거 문구 + 프롬프트)
- `orchestrator/student/evidence.py`: 사실 문구마다 뜻을 붙입니다.
  `average 78.3% (near)` → `class average score 78.3% (near)`,
  `by band: 18 mastered, 0 near, 5 not yet` → `students by band: 18 mastered, 0 near, 5 not yet (of 24)`.
  표(`render_table`)도 같은 문구를 쓰므로 교사도 같은 라벨을 봅니다.
- `orchestrator/student/synthesize.py` SYSTEM 프롬프트에 규칙 한 줄: "%는 줄에 'of students'가 없으면 점수다. 근거 줄에
  그렇게 적혀 있지 않으면 'X% of students'라고 쓰지 마라."
- 이것은 빈도를 줄일 뿐, 보장하지는 않습니다.

### 2단계: 검출 (모델 없이 코드로 하는 검사)
- 근거를 만들 때 행마다 숫자의 역할을 기록합니다: `score`(점수), `share_of_students`(문항 행의 "fully right" 비율),
  `student_count`(학생 수), `question_count`(문항 수), `band_count:<등급>`(등급별 인원), `date`(날짜).
  `StudentRow`에 새 필드(예: `roles: dict[str, str]`)를 두고, 사실 문구를 쓰는 곳에서 채웁니다.
- 새 모듈 `orchestrator/student/claims.py`를 만들고, `verify_student._check`의 숫자 검사 뒤에서 한 번 호출합니다.
  `orchestrator/verify.py`(KG 경로)는 건드리지 않습니다. 문장마다, 그 문장이 쓸 수 있는 행에 대해 검사합니다:
  1. "N% of (the) students/class/learners" 또는 "N% ... mastered": N의 역할이 `share_of_students`여야 함.
  2. 점수 옆(같은 괄호 안이나 몇 단어 안)의 등급 단어는 그 행의 등급과 같아야 함.
  3. "N (students) mastered/near/not yet": N은 그 등급의 실제 인원과 같아야 함.
  4. 그대로 옮긴 숫자 바로 앞의 above/below/over/under/more than/less than/about/nearly/almost: 거부
     (옮긴 숫자는 정확한 값이므로).
  5. 추세 문장의 improved/rose/increased/dropped/fell/declined는 그 행의 변화 방향과 같아야 함.
- 실패하면 기존 검사들처럼 어느 검사인지 적힌 `verify_reason`을 남깁니다.

### 3단계: 측정과 기록
- C3를 다시 돌립니다. 목표: 틀린 설명은 하나도 통과하지 않음, 거부는 10회 중 1회 이하.
- 이번 사례와 남는 위험을 C3 결과 문서에 적습니다. 남는 위험: "the class struggles most" 같은 해석 문장은 여전히
  검사하지 않음. 요약 아래의 코드가 쓴 표는 그대로 유지됩니다.
- 바뀌는 것은 student 경로뿐입니다. 51-case 게이트에는 영향이 없어야 하지만, C2에서 Understand가 바뀌었으므로 예정대로
  돌립니다.

## 3. 테스트 (먼저 작성, `ecc:tdd-guide`)
- 새 `tests/test_student_claims.py`, 모델 없이 고정된 초안으로:
  - 거부해야 함: 3차 실행 문장, 그리고 1절 표의 각 줄마다 초안 하나;
  - 통과해야 함: C3에서 통과한 초안 10개 전부(`scripts/poc_c3_drafts.txt`). 새 검사가 좋은 답을 거부하지 않는지 확인
    (잘못된 거부 방지).
- `tests/test_student_evidence.py` / `tests/test_student_path.py`에서 예전 문구를 확인하는 테스트를 고칩니다.
- 코딩 뒤: `ecc:python-reviewer`, `ecc:rag-pipeline-reviewer`; `make test`, `ruff`.

## 4. 고르지 않은 방법

| 방법 | 지금 안 하는 이유 |
|---|---|
| 슬롯 채우기: 모델은 `{2:average}`를 쓰고, 코드가 "class average score 78.3%"를 넣음 | 가장 확실함(숫자와 뜻이 함께 들어감). 하지만 `qwen3:14b`가 슬롯을 안정적으로 쓰는지 모르므로 별도 POC가 필요. 데모 후 후보. |
| LLM 판정 (두 번째 모델 호출로 문장마다 검사) | 느리고, 판정 자체도 별도 평가 세트 없이는 믿기 어려움. |

## 5. 오너 결정

1. 1~2단계를 데모 전에 지금 만들까요? 권장: 예.
2. 검사에 실패하면?
   - (a) 지금처럼 거부;
   - (b) 실패 이유를 붙여 Synthesize를 한 번 다시 실행 (그래프 변경, 지연 증가);
   - (c) 모델 문장을 빼고 코드가 쓴 한 문장 + 표로 답함.
   권장: (c). 데모에 거부 화면이 나오지 않고, 화면의 모든 글을 코드가 씁니다.
3. 슬롯 채우기를 데모 후 POC 목록에 올릴까요?

## 6. 파일

| 파일 | 변경 |
|---|---|
| `orchestrator/student/models.py` | `StudentRow`에 숫자 역할 필드 추가 |
| `orchestrator/student/evidence.py` | 사실 문구를 더 분명하게; 숫자 역할 채우기 |
| `orchestrator/student/synthesize.py` | 프롬프트 규칙 한 줄 |
| `orchestrator/student/claims.py` | 새 파일: 설명 검사 |
| `orchestrator/student/verify.py` | `claims.check` 호출 한 줄 |
| `tests/test_student_claims.py` | 새 파일 |
| C3 결과 문서 | 이번 사례 + 남는 위험 |
