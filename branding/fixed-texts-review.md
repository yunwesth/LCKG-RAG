# NVAI 고정 문구 검토표 (브랜딩 플랜 단계 4)

상태: **반영 완료** (2026-12-05). 소유자가 A1과 B1-B8을 승인했고, 코드 리뷰(`ecc:python-reviewer`) 뒤 아래 4개는 문구를 조금 바꿨습니다(같은 문구가 다른 상황에서도 쓰이기 때문). 테스트: `tests/test_messages_wording.py`.

| # | 승인안과 달라진 점 | 최종 문구 | 이유 |
|---|------|------|------|
| B1 | 예시 코드 삭제 | I couldn't find that in the standards on record. Check the code and the state, or try a more specific topic. | "8.EE.C.8 in Texas"처럼 코드가 그 주에 없을 때도 이 문구가 나와서, 예시로 8.EE.C.8을 권하면 틀림 |
| B2 | "standards"·"one standard code" 삭제 | I couldn't write an answer I can check against the records, so I won't guess. Asking again usually works. | 학생 경로에서도 쓰임 |
| B3 | "This code" → "This appears", "(or Multi-State)" 대신 Multi-State를 목록 맨 앞에, "Options:" 유지 | This appears in several states' standards. Which set do you mean? Options: Multi-State, ... | 코드 없이 주제만 물어도 이 질문이 나옴. Multi-State가 선택지에 없으면 권하지 않음 |
| B8 | 이름 대신 중립 | Something I need is temporarily unavailable. Try again in a minute. | 이름은 설정값(코드에 넣지 않음). 학생 DB만 꺼졌을 때도 쓰임 |
대상: 코드가 쓰는 고정 문구(`orchestrator/messages.py`, `orchestrator/student/messages.py`). 모델 프롬프트는 이번 범위 밖입니다(플랜 4단계 표).
기준: 플랜 5절 말투 규칙(B3, 동료 교사처럼). 사용자 화면 문구라서 영어입니다.

열 설명: **#** 번호(답할 때 이 번호로), **언제** 화면에 나오는 때, **지금** 현재 문구, **제안** 새 문구, **이유** 바꾸는 까닭.
"그대로"는 바꿀 필요가 없다고 본 줄입니다.

## A. 꼭 고칠 것 (내용이 틀림)

| # | 함수 | 언제 | 지금 | 제안 | 이유 |
|---|------|------|------|------|------|
| A1 | `messages.unsupported()` | 지원하지 않는 질문(날씨, 이메일 쓰기 등) | I currently support prerequisite questions only (what must be learned first). | I can't help with that one. I answer questions about your classes and students (how a class or student is doing, what to reteach) and about standards and what comes before them. | 학생 데이터 기능이 생긴 뒤로 **틀린 안내**입니다. 규칙 5(대신 무엇을 물으면 되는지) |

## B. 다듬을 것 (내부 용어 "graph", 말투)

| # | 함수 | 언제 | 지금 | 제안 | 이유 |
|---|------|------|------|------|------|
| B1 | `messages.not_found()` | 표준·주제를 못 찾음 | I could not find that in the knowledge graph. Please give a standard code or a more specific topic. | I couldn't find that in the standards on record. Try a standard code (such as 8.EE.C.8) or a more specific topic. | "knowledge graph"는 내부 용어. 규칙 5 |
| B2 | `messages.refused()` | 검증을 통과하지 못한 표준 답변 | I could not produce an answer that is verifiable against the graph, so I will not answer. | I couldn't write an answer I can check against the standards on record, so I won't guess. Try asking again, or ask about one standard code. | 내부 용어, 다음 행동 제안(규칙 4) |
| B3 | `messages.clarify_jurisdiction()` | 같은 코드가 여러 주에 있음 | This standard exists in several jurisdictions. Which one do you mean? Options: California, ... | This code is used in several states' standards. Which set do you mean? For example: California, ... (or Multi-State) | "jurisdictions"는 교사에게 낯선 말. Multi-State를 알려 주면 한 번에 답이 나옴 |
| B4 | `messages.no_prerequisites()` | 선수 학습이 기록되지 않음 | No prerequisites are recorded in the graph for X [1], and no aligned standard has any either. | No prerequisites are on record for X [1], or for any standard aligned with it. | 내부 용어, 짧게(규칙 2) |
| B5 | `messages.further_back_header()` | 간접 선수 학습 목록 머리말 | Further back (indirect; check these only if the above is shaky): | Further back (indirect; worth a look if students struggle with the ones above): | "shaky"는 모호함. 판단 대신 상황으로 |
| B6 | `messages.no_detail()` | 후속 질문에서 설명이 없는 항목 | X [1] is in the graph, but the graph has no description or lesson detail for it. | X [1] is on record, but there is no description or lesson detail for it. | 내부 용어 |
| B7 | `student.messages.refused()` | 숫자 검사를 통과하지 못한 학생 답변 | I could not write a summary that matches the student data exactly, so I will not answer. Please ask again. | I couldn't write a summary that matches the student data exactly, so I won't guess. Asking again usually works. | 오늘 실제로 reteach 질문에서 한 번 나옴(재시도에서 답함). "Please" 대신 사실 |
| B8 | `messages.unavailable()` | Ollama·DB 장애 | The model or database is temporarily unavailable. Please try again shortly. | NVAI is temporarily unavailable. Try again in a minute. | 부스에서 내부 구성(model, database)을 드러낼 필요 없음 |

## C. 그대로 두기 (이미 B3에 맞음)

| 함수 | 문구 요약 |
|------|-----------|
| `guidance()` | 하는 일 + 질문 예시 4개(오늘 추천 질문 버튼과 같게 맞춤: Jane0241 Doe0241, "8.EE.C.8 in Multi-State") |
| `not_in_jurisdiction()`, `aligned_note()`, `go_further()`, `steps_back()`, `followup_*`, `further_back_intro()`, `timed_out()` | 사실 + 다음 질문 제안 |
| 학생 경로: `not_connected`, `which_subject`, `class_not_found`, `which_class`, `student_not_found` ("I never guess a student"), `which_student`, `too_many_students`, `no_assessments`, `class_too_small`, `no_student_data`, `no_snapshot` | 되묻기·찾지 못함·개인정보 문구. 이미 짧고 다음 행동을 알려 줌 |

## D. 이번에 손대지 않는 것 (위험)

- 학생 답변의 코드 메모 ("Note: Scores are cumulative ...", "nothing new assessed on this standard since ...", "little evidence: ...", "Notes on the lines cited above", "Details from the student data"): `orchestrator/student/claims.py`·`verify.py`의 숫자 검사가 이 문구를 읽으므로, 바꾸면 C3를 다시 돌려야 합니다. 데모 준비 플랜으로 넘깁니다.
- 진행 표시 줄("Looking up 8.EE.C.8 in the knowledge graph…", `orchestrator/progress.py`): 테스트가 문구를 고정함. 원하면 B와 같이 "in the standards"로 바꿀 수 있음(테스트 3줄 수정).
- 모델이 쓰는 문장. 예: 오늘 reteach 답변이 "You should reteach ..."로 시작했는데, 규칙 3("you could")과 어긋납니다. 프롬프트 변경이라 데모 준비 플랜(C3·51개 게이트 재실행)에서 다룹니다.

## 반영 방법 (승인 후)
문구만 바꾸고, 문구를 고정한 테스트가 있으면 같이 고칩니다. `make test`, `ruff`, 그리고 각 문구를 실제로 한 번씩 띄워 확인합니다(지원 안 함, 못 찾음, 여러 주, 거절은 가짜 실패로).
