# Plan: three gaps in the claim check (`orchestrator/student/claims.py`)

Status: BUILT 2026-12-04 (uncommitted), all four gaps incl. gap 2 (owner: "fix the problems"). Two review rounds
(python, rag) plus a third round; C3 run 10 PASS. See "Result" at the end of the English part.
Related: `claim-wording-plan.md` (the claim check itself; failure answer = code-written sentence + table),
C3 drafts in `scripts/poc_c3_drafts.txt` (40 runs).

## 1. The problem

The claim check makes sure a number copied from the evidence keeps its meaning. A review found three sentence forms
it does not handle yet. The examples are about one student's per-standard trend (MP1 -> MP2 -> Current).

| Gap | Example | What happens today | Effect |
|---|---|---|---|
| 1a. Negation is ignored | "She has not improved on A.REI.B.3" (no change) | sees "improved", replaces a true answer | true answer replaced by code text |
| 1b. Negation is ignored | "F.BF.B.3 did not drop" (it went down) | base verb "drop" is not matched at all, so it passes | wrong claim reaches the teacher |
| 2. Step changes are unknown | 60.0% -> 50.0% -> 55.0%, "rose to 55.0% since MP2" | compared with first -> latest (down), replaced | true answer replaced by code text |
| 3a. Band word before the number | "in the mastered range at 65.0%" (band is near) | only "65.0% (mastered)" is checked; passes | wrong claim reaches the teacher |
| 3b. Spelled-out 1-10 | "Seven students mastered S.ID.B.6" (really 18) | the word-number check only covers 11 and up; passes | wrong claim reaches the teacher |

None of these appeared in the 40 C3 runs, but all can happen. 1b and 3 let a wrong claim out, so they should be
fixed before the demo; 1a and 2 only replace a true answer with the code-written one.

## 2. Plan

### Gap 1: negation
- If a negator (not, n't, never, no longer, failed to) stands a few words before a direction word, invert the
  claim into an allowed set: "not improved" passes for down or no change; "not dropped" passes for up or no change.
- Match base verbs (improve, increase, rise, grow, drop, decline, decrease, fall, slip, dip, go up/down) only after
  an auxiliary + negator (did/does/has/have not, didn't, ...). Advice such as "needs to improve" stays ignored.
- Read "unchanged", "stayed the same", "did not change" as a "no change" claim and check it the same way.
- `_mismatch` checks "the recorded change is in the allowed set" instead of "equals one direction".

### Gap 2: step changes
- Evidence (`evidence.py`, `models.py`): trend rows record each step's change, e.g.
  `steps = {("MP1", "MP2"): "down", ("MP2", "Current"): "up"}`. Snapshot names come from the data, not from code.
- Check: when the clause names a time anchor, compare with that step:

  | Anchor in the sentence | Compared with |
  |---|---|
  | "since / after / from MP2" | MP2 -> latest |
  | "between MP1 and MP2", "from MP1 to MP2" | MP1 -> MP2 |
  | "at / by MP2" | the step ending at MP2 |
  | no anchor | first -> latest, as today |

  Not chosen: "pass if any step matches" when there is no anchor. A teacher reads an "improved" without a time as
  the overall change.
- Prompt, one line: "When you describe one step, name the marking period (since MP2)."

### Gap 3a: band word before the number
- Add fixed forms only:
  - "in the mastered/near/not yet range|band|zone|level at|with N%"
  - "(is|was) mastered/near/not yet at N%"
  - "N% puts it in the near band"
- Not chosen: pairing a number with the nearest band word. It would refuse true sentences such as
  "18 mastered, 0 near, 5 not yet, average 78.3%".

### Gap 3b: spelled-out 1-10
- New small module `orchestrator/student/number_words.py`: in a check-only copy of the draft, turn zero..ten into
  digits only when they stand right before a count noun (students, questions, standards, classes) or a band word.
  "Seven students mastered" becomes "7 students mastered".
- The existing number check and band-count check then apply: a real count of 18 is refused; a true
  "one question" ("based on 1 question") passes.
- "one of the weakest" (no count noun after it) is left alone, so true sentences are not refused.
- `verify.py` gets one line that calls it before the number checks. The model text shown is not changed.

## 3. Tests (written first, `ecc:tdd-guide`)

New cases in `tests/test_student_claims.py`, fixed drafts, no model.

Must be caught:
- "F.BF.B.3 did not drop" (it went down)
- "in the mastered range at 65.0%" (band is near)
- "Seven students mastered S.ID.B.6" (really 18)
- "improved since MP2" (the MP2 -> Current step went down)

Must pass:
- "She has not improved on A.REI.B.3" (no change)
- "rose to 55.0% since MP2" for 60.0 -> 50.0 -> 55.0
- "dropped" with no anchor (overall down)
- "one of the weakest", "based on one question" (when true)

Regression: all 40 C3 drafts must keep their current result.

## 4. Order

1. Write the tests.
2. Gap 1 (negation, base verbs): only `claims.py` changes; the smallest step.
3. Gap 3a (band word before the number).
4. Gap 3b (`number_words.py`, one line in `verify.py`).
5. Gap 2 (step changes): evidence, model, check and prompt change together; the largest step.
6. `make test`, `ruff`, reviewers `ecc:python-reviewer` and `ecc:rag-pipeline-reviewer`.
7. Rerun C3. Targets: no wrong claim passes; the share of answers replaced by code text does not rise.
8. Record the leftover limits in `claim-wording-plan.md` and the C3 result doc: forms outside the fixed patterns and
   interpretation sentences are still not checked.

## 5. Owner decisions

1. Do gap 2 before the demo too? Recommended: 1 and 3 before the demo (a wrong claim can get out); gap 2 may move
   after the demo if time is short (it only replaces a true answer with code text).

## 6. Files

| File | Change |
|---|---|
| `orchestrator/student/claims.py` | negation, base verbs, "no change" claims, band word before the number, step anchors |
| `orchestrator/student/models.py` | trend rows get per-step changes |
| `orchestrator/student/evidence.py` | fill per-step changes |
| `orchestrator/student/synthesize.py` | one prompt line (name the period for a step) |
| `orchestrator/student/number_words.py` | NEW: spelled-out 0-10 before count nouns, check copy only |
| `orchestrator/student/verify.py` | one call to `number_words` before the number checks |
| `tests/test_student_claims.py` | new cases |

## 7. Result (2026-12-04)

- Built: negation with fixed auxiliaries ("did not drop", "hasn't improved", curly apostrophe read as straight), "no
  improvement" / "no drop", "unchanged / stayed the same" (strict) and "stable / steady" (up to 2.0 points), step
  anchors only right after the verb ("since 2026-27 MP2", "between MP1 and MP2", "from 37.5% at MP1 to 36.4% at
  MP2"), an unreadable step uses the whole change (never skipped), the "nothing new ... since <date>" note is not an
  anchor, progressive verbs ("is improving", "got worse", "trending up"), "it / her score" refers to the last code in
  the sentence, band word before the number (also "near mastery with an average of"), counts of students as words
  ("Seven students") checked by the claim check only (`number_words.py`). Prompt: "name both snapshots right after
  the verb, for example 'dropped between 2026-27 MP1 and 2026-27 MP2'".
- Student reteach evidence now lists the standards first ([2][3][4]) and their missed questions after: C3 run 9 had
  4 refusals because the model numbered the standards [2][3][4] while questions sat in between.
- Reviews: round 1 python + rag BLOCK (anchors far from the verb, unreadable step skipped the check, word counts
  refused); round 2 rag APPROVE WITH CONDITIONS, python BLOCK for 2 small regressions; both regressions and the
  likely-output gaps fixed; every probe is a test (649 tests pass).
- C3: run 9 (first version) 35/1/4 FAIL (4 reteach citation slips); run 10 36/2/2 PASS (both fallbacks real
  misreadings, 87.7% average read as "87.7% mastered"; refusals: an invented "10", one citation slip). Replay of all
  saved drafts (runs 1-10) vs HEAD: outside old-numbering reteach drafts, the only change is a real misreading now
  caught ("87.7% near mastery").
- Attribution (owner, after rag round 2 HIGH 1): a percent or "N points" must belong to a standard named in its
  clause, and a cited question row must be tagged with one (`_attribution`). Clause level, not nearest code: the
  nearest-code rule refused true "respectively" lists, ranges and asides in the saved drafts. Replay of runs 1-10
  (leaving out run 1-9 reteach drafts, old numbering): HEAD 231 passed / 15 fallback / 34 refused, now 227 / 21 /
  32; every changed verdict was read and is a real misreading (e.g. "A.REI.B.3 has 78.3%", which is S.ID.B.6's).
- Round 3: rag APPROVE WITH CONDITIONS; python BLOCK for two regressions ("key is B." no longer split as a
  sentence; "her score improved on X" bound to the previous code), both fixed with tests. 678 tests pass.
- Known limits (not built): direction words such as "shows declines", "declines by", "improves to", "growth",
  "on the rise"; two numbers swapped between standards of one clause; a number of another ROLE of the same standard
  ("A.REI.B.3 has an average of 66.7%", a question's success rate); band word next to a score in other forms
  ("S.ID.B.6 is mastered (78.3%)"); parallel lists ("as did F.BF.B.3"); a pronoun in the NEXT sentence; share forms
  ("87.7% mastery"); counts of standards or questions written as words. "stable/steady" allows up to 2.0 points
  (`STABLE_POINTS`): "remained stable, down 2.1 points" now falls back (owner may change the number).

---

# 계획: 설명 검사(`orchestrator/student/claims.py`)의 세 가지 구멍 — 한국어

상태: 2026-12-04 구현 완료(커밋 전). 구멍 2 포함 4개 모두. 리뷰 2회(python, rag), C3 10차 통과. 결과는 영어 부분 끝 "Result" 참고.
관련 문서: `claim-wording-plan.md` (설명 검사 자체; 실패 시 답 = 코드가 쓴 문장 + 표),
C3 초안은 `scripts/poc_c3_drafts.txt` (40회).

## 1. 문제

설명 검사는 근거에서 옮긴 숫자가 맞는 뜻으로 쓰였는지 확인합니다. 리뷰에서 아직 다루지 못하는 문장 형태 세 가지를 찾았습니다.
예시는 모두 학생 한 명의 표준별 추세(MP1 → MP2 → 현재)에 대한 것입니다.

| 구멍 | 예 | 지금 동작 | 결과 |
|---|---|---|---|
| 1a. 부정을 무시 | "She has not improved on A.REI.B.3" (변화 없음) | "improved"만 보고 맞는 답을 바꿈 | 맞는 답이 코드 문장으로 바뀜 |
| 1b. 부정을 무시 | "F.BF.B.3 did not drop" (실제로 내려감) | 원형 "drop"은 패턴에 없어 검사 없이 통과 | 틀린 설명이 교사에게 나감 |
| 2. 중간 구간을 모름 | 60.0% → 50.0% → 55.0%, "rose to 55.0% since MP2" | 처음 → 현재(하락)와 비교해 바꿈 | 맞는 답이 코드 문장으로 바뀜 |
| 3a. 등급 단어가 숫자 앞 | "in the mastered range at 65.0%" (실제 near) | "65.0% (mastered)" 형태만 검사, 통과 | 틀린 설명이 교사에게 나감 |
| 3b. 1~10을 글자로 | "Seven students mastered S.ID.B.6" (실제 18명) | 글자 숫자 검사는 11 이상만, 통과 | 틀린 설명이 교사에게 나감 |

C3 40회에서는 하나도 나오지 않았지만 모두 일어날 수 있습니다. 1b와 3은 틀린 설명이 나가므로 데모 전에 고쳐야 합니다.
1a와 2는 맞는 답이 코드가 쓴 답으로 바뀔 뿐입니다.

## 2. 계획

### 구멍 1: 부정
- 방향 단어 몇 단어 앞에 부정어(not, n't, never, no longer, failed to)가 있으면 주장을 뒤집어 허용 범위로 바꿉니다.
  "not improved"는 하락이나 변화 없음이면 통과, "not dropped"는 상승이나 변화 없음이면 통과.
- 원형 동사(improve, increase, rise, grow, drop, decline, decrease, fall, slip, dip, go up/down)는 조동사 + 부정
  (did/does/has/have not, didn't 등) 뒤에 올 때만 주장으로 읽습니다. "needs to improve" 같은 조언은 지금처럼 무시합니다.
- "unchanged", "stayed the same", "did not change"는 "변화 없음" 주장으로 읽고 같은 방식으로 확인합니다.
- `_mismatch`는 "방향 하나와 같은가" 대신 "기록된 변화가 허용 범위 안에 있는가"를 봅니다.

### 구멍 2: 중간 구간
- 근거(`evidence.py`, `models.py`): 추세 행에 구간별 변화를 기록합니다. 예:
  `steps = {("MP1", "MP2"): "down", ("MP2", "Current"): "up"}`. 시점 이름은 데이터에서 가져오고 코드에 고정하지 않습니다.
- 검사: 절 안에 시점 표현이 있으면 그 구간과 비교합니다.

  | 문장의 시점 표현 | 비교할 구간 |
  |---|---|
  | "since / after / from MP2" | MP2 → 현재 |
  | "between MP1 and MP2", "from MP1 to MP2" | MP1 → MP2 |
  | "at / by MP2" | MP2로 끝나는 구간 |
  | 시점 표현 없음 | 지금처럼 처음 → 현재 |

  고르지 않은 방법: 시점 표현이 없을 때 "아무 구간과 하나라도 맞으면 통과". 교사는 시점 없는 "improved"를 전체 변화로 읽습니다.
- 프롬프트에 한 줄: "한 구간의 변화를 말할 때는 시점을 이름으로 적어라(since MP2)."

### 구멍 3a: 등급 단어가 숫자 앞
- 정해진 형태만 추가합니다:
  - "in the mastered/near/not yet range|band|zone|level at|with N%"
  - "(is|was) mastered/near/not yet at N%"
  - "N% puts it in the near band"
- 고르지 않은 방법: 숫자와 가장 가까운 등급 단어를 짝짓기. "18 mastered, 0 near, 5 not yet, average 78.3%" 같은
  맞는 문장을 막게 됩니다.

### 구멍 3b: 1~10을 글자로
- 새 작은 모듈 `orchestrator/student/number_words.py`: 검사용 사본에서만, zero~ten이 count 명사(students, questions,
  standards, classes)나 등급 단어 바로 앞에 올 때 숫자로 바꿉니다. "Seven students mastered" → "7 students mastered".
- 그러면 기존 숫자 검사와 등급 인원 검사가 그대로 적용됩니다. 실제 인원이 18이면 걸리고, 사실인 "one question"
  ("based on 1 question")은 통과합니다.
- "one of the weakest"(뒤에 count 명사 없음)는 그대로 둡니다. 맞는 문장을 막지 않기 위해서입니다.
- `verify.py`에는 숫자 검사 전에 이 모듈을 부르는 한 줄만 추가합니다. 화면에 나가는 모델 문장은 바꾸지 않습니다.

## 3. 테스트 (먼저 작성, `ecc:tdd-guide`)

`tests/test_student_claims.py`에 고정 문장으로 추가, 모델 없이.

걸려야 하는 문장:
- "F.BF.B.3 did not drop" (실제로 내려감)
- "in the mastered range at 65.0%" (실제 near)
- "Seven students mastered S.ID.B.6" (실제 18명)
- "improved since MP2" (MP2 → 현재 구간이 실제로 내려감)

통과해야 하는 문장:
- "She has not improved on A.REI.B.3" (변화 없음)
- 60.0 → 50.0 → 55.0에서 "rose to 55.0% since MP2"
- 시점 없이 쓴 "dropped" (전체로 내려감)
- "one of the weakest", "based on one question" (사실인 경우)

회귀 확인: C3 초안 40개는 모두 지금과 같은 결과가 나와야 합니다.

## 4. 순서

1. 테스트 작성.
2. 구멍 1 (부정, 원형 동사): `claims.py`만 바뀌는 가장 작은 단계.
3. 구멍 3a (등급 단어가 숫자 앞).
4. 구멍 3b (`number_words.py`, `verify.py`에 한 줄).
5. 구멍 2 (구간별 변화): 근거, 모델, 검사, 프롬프트가 함께 바뀌는 가장 큰 단계.
6. `make test`, `ruff`, 리뷰어 `ecc:python-reviewer`, `ecc:rag-pipeline-reviewer`.
7. C3 재실행. 목표: 틀린 설명 통과 0건, 코드 문장으로 바뀌는 비율이 지금보다 늘지 않을 것.
8. 남는 한계를 `claim-wording-plan.md`와 C3 결과 문서에 기록: 정해진 형태 밖의 표현과 해석 문장은 여전히 검사하지 않음.

## 5. 오너 결정

1. 구멍 2도 데모 전에 할까요? 권장: 1과 3은 데모 전(틀린 설명이 나갈 수 있음), 2는 시간이 부족하면 데모 후로
   미뤄도 됨(맞는 답이 코드 문장으로 바뀔 뿐).

## 6. 파일

| 파일 | 변경 |
|---|---|
| `orchestrator/student/claims.py` | 부정, 원형 동사, "변화 없음" 주장, 숫자 앞 등급 단어, 시점 표현 |
| `orchestrator/student/models.py` | 추세 행에 구간별 변화 |
| `orchestrator/student/evidence.py` | 구간별 변화 채우기 |
| `orchestrator/student/synthesize.py` | 프롬프트 한 줄 (구간을 말할 때 시점 이름) |
| `orchestrator/student/number_words.py` | 새 파일: count 명사 앞 글자 숫자 0~10, 검사용 사본에서만 |
| `orchestrator/student/verify.py` | 숫자 검사 전에 `number_words` 호출 한 줄 |
| `tests/test_student_claims.py` | 새 테스트 |
