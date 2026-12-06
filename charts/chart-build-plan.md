# 채팅 안 차트: 빌드 플랜 (v1, 숙달 밴드 파이)

- 작성일: 2026-12-06
- 상태: **owner 승인 대기.** 승인 전에는 제품 코드를 쓰지 않습니다.
- 근거: `charts/POC1-result.md` ~ `POC6-result.md` (여섯 개 모두 끝남), `charts/chart-poc-plan.md`, owner의 답 (2장).
- 방식: `ecc:plan` 절차로 작성. 빌드는 테스트 먼저(`ecc:tdd-workflow`), 끝나면 리뷰어 4종 (8장).

## 1. 무엇을 만드나

교사가 **반 이름이 든 질문**에서 파이 차트를 요청하면, 답변의 요약과 표 사이에 표준별 숙달 밴드(Mastered / Near / Not yet) 파이가 그려집니다. 숫자는 코드가 evidence 행의 fact 문자열에서 복사합니다. 모델은 차트에 관여하지 않습니다.

| v1에 들어감 | v1에 안 들어감 (10장) |
|---|---|
| 반 질문(`section_summary`, 반 `reteach`) + 파이 요청 | "Draw that as a pie chart." 같은 후속 요청 |
| 파이 1개(표준을 말함) 또는 여러 개(최대 9개, 3개씩 한 줄) | 막대, 추이 선 |
| 못 그리는 요청에 한 줄 안내 | 학생 질문과 교육과정 질문의 차트 |
| 지난 답변의 차트 블록을 글자 한도에서 빼기 | 글자 한도(20,000자) 올리기 |
| flag `ORCH_CHARTS` (코드 기본값 꺼짐) | Understand 프롬프트 변경 (하지 않음) |

## 2. owner 결정

| # | 항목 | 결정 | 날짜 |
|---|---|---|---|
| 1 | 차트 종류 | 숙달 밴드 파이만 | 12-06 |
| 2 | 형식 | Vega-Lite (Mermaid 제외) | 12-06 |
| 3 | 그리는 시점 | 요청할 때만 | 12-06 |
| 4 | 요청 감지 | 코드의 키워드 감지기 (Understand 프롬프트는 그대로) | 12-06 |
| 5 | 위치 | 요약과 표 사이 | 12-06 |
| 6 | 후속 요청 | **v1은 지원 안 함.** 반 이름 없는 파이 요청에는 고정 안내문 | 12-06 (오늘) |
| 7 | 파이 상한 | **9개 (3×3).** 넘으면 고정 문장 | 12-06 (오늘) |
| 8 | 대화 글자 한도 | **지난 답변의 차트 블록만 빼기.** 한도 올리기는 별개 항목 | 12-06 (오늘) |
| 9 | 못 그리는 요청 | **보통 답변 + 한 줄 안내** | 12-06 (오늘) |
| 10 | 밴드 색 | **POC 색 그대로**: `#2166ac` / `#e0a526` / `#c4451c`, 투명 배경 + 회색 글자 `#8a8a8a` | 12-06 (오늘) |
| 11 | 옛 코드 표준 | **표와 똑같이 둘 다** 그림. 옛 코드 파이는 제목에 표시 | 12-06 (오늘) |
| 12 | 켜는 방식 | **flag, 코드 기본값 꺼짐** | 12-06 (오늘) |

## 3. POC가 확인한 것과 아직 확인하지 않은 것

| 확인됨 | 근거 |
|---|---|
| Open WebUI 0.13.4가 ` ```vega-lite ` 블록을 라이트/다크에서 그림 | P1, P6 |
| 파이 값 = fact 문자열 = 원본 Postgres. 불일치 0건 (1,270행) | P2 |
| 감지기: 파이 요청 34/34, 오탐 0건 (eval 51, C1 25, 교육과정 문장 25, 추가 세트) | P3 |
| 차트 단어가 Understand 라우팅을 바꾸지 않음 (15/15, 교육과정 0/10 오분류) | P4 |
| 실제 파이프라인에서 6/6, 파이 10개 숫자 일치, 빌더 1 ms 미만 | P6 |

| 아직 확인 안 됨 | 이 플랜에서 다루는 곳 |
|---|---|
| 파이 순서를 표와 같게 하는 방법 (facet은 코드 알파벳순으로 정렬함) | T2, V5 |
| 파이 7~9개의 화면 모양 (6개까지만 봄) | V5 |
| 옛 코드 제목이 3열 배치에서 잘리지 않는지 | V5 |
| 스트리밍 도중 원본 JSON이 잠깐 보이는지 | V5 (측정만) |
| 질문이 말한 표준이 그 반에 없을 때 지금 파이프라인이 무엇을 답하는지 | T3 첫 단계 |
| 5명 미만 반, 되묻기 답변에 파이 요청이 붙을 때 | T3 테스트 |
| 감지기의 실제 교사 문장 일반화 (새 문장 25개로만 확인) | 운영 후 재측정 (10장) |

## 4. 설계

### 4.1 흐름

```
Pipeline.run (orchestrator/graph.py)
  1. graph: Understand → ... → Verify        변경 없음
  2. charts.attach(state)                    새 단계. flag가 켜졌을 때만, fold 앞
  3. layout.fold(state)                      한 줄 추가: 요약 → [차트] → 표 → "You could ask" → 접힌 Details
  4. turn memory 저장                         변경 없음 (학생 답변은 원래 저장 안 함)

API (orchestrator/api.py prepare)
  지난 assistant 메시지: strip_audit → strip_reasoning → strip_blocks(새로)   그 다음 글자 수 검사
```

Verify, Synthesize, Understand, evidence, 표 builder는 고치지 않습니다. 감지기가 `none`을 돌려주면 `attach`는 받은 state를 그대로 돌려줍니다.

### 4.2 `charts.attach`가 하는 일

| 감지 결과 | 답변 | 하는 일 |
|---|---|---|
| `none` | 무엇이든 | 아무것도 안 함 |
| `pie` | 반 답변 (standard 행 있음) | `reply_parts.chart`를 채움 |
| `pie` | 반 답변인데 말한 표준의 행이 없음 | 차트 없음 + 안내 N3 |
| `pie` | 학생 답변, 교육과정 답변 | 차트 없음 + 안내 N1 |
| `pie` | 답변이 아님 (되묻기, 지원 안 함, 거절) | 답변 끝에 안내 N1 |
| `other_chart` | 무엇이든 | 차트 없음 + 안내 N2 |

안내는 답변된 경우 `reply_parts.lead`(맨 위, 보이는 부분)에 넣고, 답변이 아닌 경우 `reply` 끝에 한 줄로 붙입니다. 시간 초과와 서비스 장애 응답은 `attach` 앞에서 끝나므로 안내가 붙지 않습니다.

그릴 행을 고르는 규칙:
1. 질문이 표준을 말했으면(`understanding.code`) 그 표준의 행 하나. 없으면 N3.
2. 아니면 답변이 인용한 standard 행(`state.citations` 순서 = 표의 순서).
3. 요약이 standard 행을 하나도 인용하지 않았으면 그 반의 standard 행 전부. **(제가 정한 것입니다. POC6은 이때 차트를 그리지 않았습니다.)**
4. 9개를 넘으면 앞의 9개만 그리고 차트 아래에 N4.
5. fact 문자열을 못 읽은 행은 건너뜀. 전부 못 읽으면 차트 없음 + N5, 로그에는 오류 종류만 남김.

차트 모양: 1개면 파이 하나(범례에 `Mastered: 18`), 2개 이상이면 한 스펙 안에 3개씩 한 줄(조각 안에 학생 수). 제목은 표준 코드, 옛 코드는 `A.REI.3 (earlier code)`. 화면에 나가는 라벨은 허용 문자만 남깁니다 (영문, 숫자, 공백, `.()-`, 40자).

### 4.3 파일

| 파일 | 작업 | 내용 |
|---|---|---|
| `orchestrator/chart_request.py` | 새로 | 감지기 `classify(text) -> "pie" / "other_chart" / "none"`. `charts/scripts/poc_detector.py`를 옮김 |
| `orchestrator/student/chart.py` | 새로 | fact 문자열 → Vega-Lite 블록. 차트 종류별 builder registry (`table._BUILDERS`와 같은 모양): 막대와 선은 builder 추가로 끝남 |
| `orchestrator/charts.py` | 새로 | `attach(state, max_pies)` (4.2)와 `strip_blocks(text)` |
| `orchestrator/messages.py` | 추가 | 고정 문구 N1~N5 (5장) |
| `orchestrator/state.py` | 한 줄 | `ReplyParts.chart: str \| None = None` |
| `orchestrator/layout.py` | 두 줄 | 차트를 요약과 표 사이에 |
| `orchestrator/graph.py` | 몇 줄 | `Pipeline(charts=, chart_max_pies=)`, `run`에서 fold 앞에 `attach` (실패하면 로그 남기고 차트 없이 답함, fold와 같은 방식) |
| `orchestrator/api.py` | 한 줄 | `prepare`에서 `strip_blocks` |
| `orchestrator/wiring.py` | 몇 줄 | 설정 전달. `ORCH_CHARTS=true`인데 `ORCH_FOLD_DETAILS=false`면 시작할 때 `ConfigError` |
| `orchestrator/student/table.py` | 작게 | 옛 코드 찾는 부분을 공개 함수로 (차트와 표가 같은 규칙을 씀). 표 출력은 불변 |
| `common/settings.py`, `.env.example` | 추가 | `ORCH_CHARTS` (false), `ORCH_CHART_MAX_PIES` (9, 1~15) |
| `tests/test_chart_request.py`, `test_student_chart.py`, `test_charts.py` | 새로 | 6장 |
| `tests/test_layout.py`, `test_orchestrator_api.py`, `test_settings.py`, `test_student_wiring.py` | 추가 | 6장 |
| `evals/student_candidates.jsonl` | 추가 | 후보 4개 (`reviewed=false`) |

따라 할 기존 패턴: builder registry `orchestrator/student/table.py:116-128`, fact에서 값 읽기 `table.py:37-39`, 화면 데이터 정리 `table.py:24-30`, flag `common/settings.py:79` (`ORCH_FOLD_DETAILS`), 시작 시 설정 검사 `orchestrator/wiring.py:32`, fold 실패 처리 `orchestrator/graph.py:154-158`, 지난 답변 정리 `orchestrator/api.py:139`.

## 5. 고정 문구 (영어, **빌드 전에 owner 확인 필요**)

| # | 언제 | 제안 문구 |
|---|---|---|
| 캡션 | 차트 바로 위 | `Students by mastery band:` |
| N1 | 파이 요청인데 반 답변이 아님 | `Pie charts are drawn for class questions only. Name the class and its teacher in the same question as the pie chart request.` |
| N2 | 막대, 선 등 다른 차트 요청 | `Only pie charts of mastery bands are available for now, so this answer has no chart.` |
| N3 | 말한 표준이 그 반의 행에 없음 | `No pie chart for {code}: this class has no reportable data on that standard.` |
| N4 | 9개를 넘음 | `The first 9 standards are drawn. The rest are in the table below.` |
| N5 | fact 문자열을 못 읽음 | `The chart could not be drawn. The numbers are in the table below.` |

문구에 `<`, `>`, 백틱을 쓰지 않습니다 (P1 발견: 마크다운이 삼킴). N3의 `{code}`는 `messages.safe`를 거칩니다. NVAI 문체 검토(`branding/`의 고정 문구 검토)는 owner 확인 때 같이 봅니다.

## 6. 작업 단계 (각 단계는 테스트 먼저)

| 단계 | 할 일 | 테스트가 고정하는 것 | 확인 명령 |
|---|---|---|---|
| T0 | 새 브랜치 (`feat/student-analytics`의 `33dece1`에서). 고정 문구 확정 | - | - |
| T1 | 감지기 `orchestrator/chart_request.py` | P3의 문장 세트 전부를 회귀 테스트로: 파이 34/34, 다른 차트 18/18, eval 51개와 C1 25개와 교육과정 문장 전부 `none`, 2~5차 문장. 20,000자 입력이 50 ms 안에 끝남 | `pytest tests/test_chart_request.py` |
| T2 | 빌더 `orchestrator/student/chart.py` | 값 = fact 문자열, 합 = n. `roles`를 안 읽음. 0인 밴드. fact 모양이 다르면 `None`. 파이 순서 = 넘겨준 행 순서 (스펙에 정렬 순서가 명시됨). 9개 상한. 옛 코드 제목. 위험한 라벨(백틱 3개, `<script>`, `</details>`, 200자)이 블록을 못 깸. 1개/3개/9개 스펙이 vega-lite 6.4.1에서 SVG가 됨 (scratch 폴더의 Node, 테스트 밖 스크립트) | `pytest tests/test_student_chart.py` |
| T3 | `attach`와 연결: 먼저 "말한 표준이 반에 없을 때" 지금 동작을 확인하고 테스트로 적음. 그 다음 `charts.py`, `ReplyParts.chart`, `layout.fold`, `Pipeline`, 설정, wiring | 4.2 표의 여섯 줄 각각. **flag가 꺼지면 답변이 글자 하나 안 바뀜.** flag가 켜져도 `none`이면 state 그대로. 차트 위치(요약과 표 사이, 표가 없으면 fold 앞). 5명 미만 반과 되묻기 답변에는 차트 없음. `attach`가 예외를 내도 답변은 나감. 학생 답변이 기억에 저장되지 않는 것은 그대로. 요약 안의 `<script>`가 escape됨 (P1 발견 5, 지금 코드가 이미 하는 일을 고정) | `pytest tests/test_charts.py tests/test_layout.py tests/test_student_wiring.py tests/test_settings.py` |
| T4 | `strip_blocks`를 API에 | 지난 assistant 답변의 차트 블록이 글자 수에 0자. user 메시지의 같은 모양 블록은 그대로. 차트 없는 답변은 글자 하나 안 바뀜 (기억의 해시가 안 흔들림). 닫히지 않은 블록 수천 개에도 선형 시간 (정규식 대신 `str.find` 반복) | `pytest tests/test_orchestrator_api.py tests/test_turn_memory.py` |
| T5 | eval 후보 4개 (반+파이, 표준을 말한 반+파이, 학생+파이, 막대 요청), `.env.example`, `docs/progress.md`, `CLAUDE.md` | - | `make test` (`.env` 없이), `ruff check common kg_tools ingest orchestrator student_tools evals scripts tests` |
| T6 | 검증 (7장)과 리뷰 (8장) | - | - |

`.env`에 `ORCH_CHARTS=true`를 넣는 것은 T6 직전에 owner에게 말하고 합니다.

## 7. 검증 (합격 기준은 지금 고정하고 실행 후에 바꾸지 않음)

| # | 확인 | 합격 기준 |
|---|---|---|
| V1 | 단위 테스트, ruff, boundary 테스트 | 전부 통과. 기존 983개 중 깨지는 것 0개 |
| V2 | flag 꺼짐 | 답변이 지금과 같음 (단위 테스트) |
| V3 | flag 켜짐, 51-case gate (실제 서버) | 전부 1.0, baseline 대비 후퇴 없음 |
| V4 | flag 켜짐, 실제 서버에 질문 10개: P6a~f + 말한 표준이 반에 없음 + 막대 요청 + 반 이름 없는 파이 요청 + 표준 7개 반 | 10개 모두 4.2 표대로. 파이 숫자 = 같은 답변 Details의 `students by band`, **불일치 0건.** 파이 순서 = 표 순서 |
| V5 | Open WebUI 화면, 라이트/다크: 파이 1개, 3개, 7개, 옛 코드 제목, 안내 N1~N3 | owner가 캡처를 보고 승인. 완료 후 원본 JSON이 보이는 캡처 0장. 스트리밍 도중 JSON이 보이는지는 **측정만** |
| V6 | 긴 대화: 한 채팅에서 반+파이 질문을 이어서 | 서버가 센 글자 수에 차트 블록이 0자. 몇 번째 턴에서 한도에 걸리는지는 **기록만** (차트가 없어도 반 답변이 약 5,100자라 5~6번째에 걸릴 것으로 계산됨) |
| V7 | C1과 C3 (flag 켜짐) | C1 14/15 이상, C3 PASS (심은 틀린 숫자 40/40 거절) |
| V8 | 리뷰어 4종 | CRITICAL과 HIGH 지적 0건 남음 |

V3, V7, V4는 같은 Ollama를 쓰므로 하나씩 돌립니다. POC용 대화는 끝나면 지웁니다. 되돌리기: `.env`에서 `ORCH_CHARTS=false` 후 서버 재시작.

## 8. 리뷰

`ecc:python-reviewer` (전부), `ecc:rag-pipeline-reviewer` (`layout`, `graph`, `attach`), `ecc:fastapi-reviewer` (`api.py`), `ecc:security-reviewer` (사용자 입력에 도는 정규식, 화면에 나가는 DB 문자열, `strip_blocks`). 각 에이전트에게 "CLAUDE.md의 Progress log를 먼저 읽고, 필요한 소스만 읽어라"를 전달합니다.

## 9. 위험

| 위험 | 가능성 | 대응 |
|---|---|---|
| facet 정렬 지정이 Open WebUI의 vega-lite에서 안 먹음 | 중간 | T2에서 같은 버전으로 그려 보고, 안 되면 순서 번호 필드로 정렬. V4와 V5에서 다시 확인 |
| 파이 7~9개나 옛 코드 제목이 화면에서 작거나 잘림 | 중간 | V5에서 owner가 봄. 잘리면 제목을 코드만 남기고 옛 코드 표시는 표의 Notes에 맡김 |
| 감지기 오탐으로 교육과정 답변에 안내가 붙음 | 낮음 | 오탐이어도 답변 내용은 그대로이고 안내 한 줄만 붙음. P3 세트를 회귀 테스트로 유지 |
| `graph.py`, `layout.py`, `api.py`를 건드려 기존 답변이 바뀜 | 낮음 | V2 (글자 단위 동일), V3 (gate), 예외 시 차트 없이 답함 |
| 안내가 답변의 맨 위에 와서 요약을 밀어냄 | 낮음 | 한 줄. V5에서 owner가 위치를 봄 |
| Open WebUI를 올리면 차트가 안 그려질 수 있음 (0.13.4에 고정) | 낮음 | 올릴 때 V5를 다시 함. 이미지 버전은 고정되어 있음 |
| 다른 세션이 같은 파일이나 Ollama를 씀 | 중간 | 새 브랜치에서 작업. gate, C1, C3는 다른 Ollama 사용이 없을 때만 |

## 10. v1 뒤로 미룬 것

1. **후속 요청:** 반 이름 없는 파이 요청이면 직전 사용자 질문을 Understand에 다시 넣어 반을 되찾는 방법. 먼저 10~20개 대화로 정확도를 재고 결정.
2. **막대와 추이 선:** builder 추가 + 감지기의 `other_chart`를 종류별로 나눔. 추이 선은 학생 질문의 `trend` 행을 씀.
3. **글자 한도 올리기** (`ORCH_MAX_CHARS`): 차트와 별개. 전체 메시지를 읽는 코드를 먼저 확인.
4. 감지기를 실제 교사 질문으로 다시 재기. 진짜 학생 데이터로 숨김 규칙(5명 미만) 다시 확인.

## 11. 규모

| 부분 | 크기 |
|---|---|
| 새 모듈 3개 | 약 250줄 (POC 코드 약 170줄을 옮기고 다듬음) |
| 기존 파일 수정 8개 | 합쳐서 약 40줄 |
| 테스트 | 약 400줄 |
| 시간 | 코드와 단위 테스트 반나절, 실제 서버 검증과 화면 확인과 gate/C1/C3 반나절, 리뷰와 수정 2~3시간. **합계 1~1.5일** |

복잡도: 중간. 새 코드는 대부분 POC에서 이미 돌려 본 것이고, 위험은 기존 파일 세 개(`graph.py`, `layout.py`, `api.py`)에 닿는 몇 줄에 있습니다.

## 12. 빌드를 시작하기 전에 owner에게 필요한 것

1. 이 플랜 승인.
2. 5장의 고정 문구 확인 (고칠 문장이 있으면 알려 주세요).
3. 4.2의 3번 규칙 확인: 요약이 표준을 하나도 인용하지 않았을 때 반의 표준 전부를 그릴지, 차트 없이 둘지.
4. 누가 빌드할지 (이 세션 또는 다른 에이전트)와 브랜치 이름.
