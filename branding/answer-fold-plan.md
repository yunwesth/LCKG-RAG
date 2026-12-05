# 답변 접기 플랜: "요약 + 접기 하나"

상태: **구현 완료, 미커밋** (2026-12-05). 소유자가 제안대로 승인. 작성: `ecc:planner`, 정리·구현: Claude.

## 0. 구현 결과
- 파일: 새 `orchestrator/layout.py`, `orchestrator/next_step.py`; 수정 `state.py`(ReplyParts), `verify.py`·`student/verify.py`(답변은 그대로, 조각을 함께 넘김), `student/evidence.py`(`is_privacy_note`), `messages.py`(`GO_FURTHER`), `graph.py`(접기 적용, 실패하면 접지 않은 답), `turn_memory.py`(기억 키를 접기 앞부분으로), `common/settings.py`·`wiring.py`·`.env.example`(`ORCH_FOLD_DETAILS=true`).
- 테스트: `tests/test_layout.py`, `tests/test_next_step.py`. 746개 통과, ruff 통과.
- 리뷰: `ecc:python-reviewer`(BLOCK 1건: 선생님 이름 없는 반에서 오류 → 수정), `ecc:rag-pipeline-reviewer`(조건부 승인: 기억 키가 Open WebUI 처리에 흔들림 → 보이는 부분으로 키를 만들도록 수정). 그 밖에 고친 것: 잘림 메모가 있을 때 다음 질문 줄 누락, 후속 질문 답변은 접지 않음, 모델 요약의 `<`·`>` 처리, 모든 줄이 정확히 한 번 나오는지 테스트.
- 실제 확인(API): 반 요약 530자/4,309자, 학생 694자/3,833자, 선수 학습 947자/5,222자가 먼저 보임. "What is [2]?", "What comes even earlier?" 정상. "What should Jane0241 Doe0241 review?"는 reteach로 처리됨.
- 소유자 확인 완료(2026-12-05): Open WebUI 라이트·다크 모드에서 접기와 인용한 줄 표 정상. 리뷰 질문 2개도 "보이게"로 결정되어 반영(아래 질문은 기록용).

### 리뷰가 다시 물은 것 (소유자 결정 필요)
1. **"Notes on the lines cited above"를 보이게 둘까?** 승인안은 접기. RAG 리뷰는 보이게 두기를 권함: 요약이 인용한 줄의 경고(예: S.ID.B.6은 문항 1개뿐이라 "little evidence")를 모델이 빠뜨려도 Verify가 막지 않음. 보통 1~3줄.
2. **잘림 메모를 보이게 둘까?** "The data was cut at the row limit, so some results may be missing." / "(Results were truncated; only the nearest are shown.)": 드물고 한 줄. 두 리뷰 모두 보이게 두기를 권함.
목표: 선생님이 처음 보는 답변을 짧게. 숫자 근거는 지우지 않고 접어 둡니다.

## 1. 바뀐 모습

```
NVAI
Algebra 1 (3) with Smith0010 has 24 students and 7 standards [1]. S.ID.B.6 is lowest at 78.3% [2] ...

You could ask: What should I reteach in Algebra 1 (3) with Smith0010?

▶ Details and sources (8)      ← 누르면 펼쳐짐: 참고 메모, 학생 데이터 표, Further back, 출처
```

바뀌지 않는 것: 숫자 검사(Verify, 학생 숫자 검사, C3), 되묻기·찾지 못함·거절·인사 답변, 평가(평가는 답변 문장이 아니라 meta 값을 채점).

## 2. 핵심 발견 (설계를 정한 이유)
후속 질문("What is [2]?")은 서버가 보낸 답변 전체의 해시로 이전 답을 찾습니다(`graph.py:154`, `turn_memory.py:33-43`). 그래서 접기는 **API 출력 단계가 아니라 파이프라인 안, 기억 저장 전에** 적용해야 합니다. API에서 붙이면 Open WebUI가 돌려보내는 글과 저장된 글이 달라 후속 질문이 항상 실패합니다.

## 3. 만드는 방법 (모듈식)
- `orchestrator/state.py`: 답변 조각 `ReplyParts`(요약, 보이는 메모, 접을 내용, 출처, 출처 수)를 추가.
- `orchestrator/verify.py`, `orchestrator/student/verify.py`: 지금 만드는 답변과 **똑같은 글**을 조각으로도 넘김. 검사 로직은 그대로.
- 새 `orchestrator/layout.py`: 조각을 "요약 + 다음 질문 + 접기"로 조립. 접기 안의 데이터 글은 `<`, `>`를 바꿔서 제목 하나가 접기를 깨지 못하게 함.
- 새 `orchestrator/next_step.py`: 다음 질문 한 줄을 코드가 씀(모델이 쓰지 않음, `[n]` 없음, 이름은 기존 안전 검사 통과 시에만).
- 적용 지점은 `graph.py` 한 곳. 설정 `ORCH_FOLD_DETAILS`(코드 기본 false, `.env` true). 끄면 지금과 바이트까지 똑같음.
- audit 블록은 지금처럼 맨 끝(접기 뒤)에 붙고, 서로 삼키지 않음(정규식 확인).

## 4. 다음 질문 한 줄 (질문 종류별)
| 질문 | 다음 질문 |
|------|-----------|
| 반 요약 | What should I reteach in {반} with {선생님}? |
| 학생 진도 | What should {학생} review? (Understand가 reteach로 받는지 실제 확인 후 결정) |
| 다시 가르칠 내용 | 반이면 How is {반} with {선생님} doing?, 학생이면 How is {학생} doing? |
| 선수 학습(표준) | 지금 있는 "To look one step further back, you can ask: ..." 문장을 보이게 꺼냄(접기 안에서는 빼서 두 번 안 나오게) |
| 후속 질문 답변 | 없음 |

## 5. 소유자 결정 필요
1. **접기 밖에 남길 메모**: 제안은 답의 뜻을 바꾸는 메모 2개만 보이게.
   - 표준 경로: "No prerequisites are recorded for [1] itself, so these come from its aligned standard [2]."
   - 학생 경로: "작은 반이라 일부 줄을 숨겼다"는 개인정보 메모.
   - 나머지("Scores are cumulative", 점수 구간, "little evidence", "nothing new since ...", "Notes on the lines cited above")는 접기 안.
2. **"Notes on the lines cited above"**(요약에 인용된 줄의 메모)를 보이게 둘지 접을지. 제안: 접기(요약이 이미 같은 말을 하는 경우가 많음).
3. 학생 다음 질문 문구 "What should {학생} review?"는 실제로 물어 보고 확정.

## 6. 테스트 먼저 (TDD)
- `tests/test_layout.py`: 설정 꺼짐 = 지금과 동일, 접기 구조·빈 줄·N, `<` 처리, audit·reasoning 제거가 접기를 건드리지 않음, 다음 질문에 `[n]` 없음.
- `tests/test_next_step.py`: 질문 종류별 1개 + 안전하지 않은 이름이면 줄 없음.
- 후속 질문: 접힌 답을 그대로 돌려보내면 기억이 맞는지.
- Verify: 조각을 합치면 지금 답과 정확히 같은지.
- C3와 51개 게이트는 다시 돌릴 필요 없음(Verify·숫자 검사·Understand 그대로). 원하면 설정 켠 상태로 게이트 1회.

## 7. 실제 확인 (Open WebUI)
1. 표준 질문 → "What is [2]?" (**가장 중요**: Open WebUI가 접기 글을 그대로 돌려보내야 후속 질문이 됨)
2. 반 요약 → 다음 질문 클릭
3. 학생 진도 → "What should Jane0241 Doe0241 review?"
4. 숫자 검사 대체 답변
5. audit 켠 상태: 접기 다음 audit
6. 접기 안 표가 라이트/다크에서 보이는지

## 8. 일정과 위험
- 코드와 테스트 약 1일, 실제 확인과 리뷰(`ecc:python-reviewer`, `ecc:rag-pipeline-reviewer`) 약 반나절.
- 위험 1. Open WebUI가 저장할 때 `<details>`를 바꾸면 후속 질문이 깨짐 → 확인 1번. 대안: 접기를 뺀 글로 해시.
- 위험 2. 선생님이 접힌 메모를 놓침 → 5절 1번 결정.
- 위험 3. 다음 질문 문구를 Understand가 잘못 분류 → 문구마다 실제 확인 후 채택.
