# 채팅 안 차트: POC 플랜

- 작성일: 2026-12-06
- 상태: **owner 승인 대기.** 승인 후 다른 에이전트가 POC를 실행합니다.
- 근거: `charts/chart-in-chat-research.md` (리서치 보고)와 owner의 답 8개 (아래).
- 이 문서의 범위: POC만. 제품 코드는 POC 결과로 정식 플랜을 만든 뒤에 씁니다.

## 1. 목표

교사가 반에 대한 질문에서 파이 차트를 요청하면, 채팅창 안에 표준별 숙달 밴드(mastered / near / not yet) 파이가 그려지게 합니다. 숫자는 지금 표를 만드는 것과 같은 evidence 행에서 코드가 가져옵니다. 모델은 숫자를 쓰지 않습니다.

제품 코드를 쓰기 전에, 아래 POC가 위험한 가정을 하나씩 싸게 확인합니다. 하나가 실패하면 설계를 바꾼 뒤에 빌드합니다.

## 2. owner 결정 (2026-12-06)

| # | 질문 | 결정 |
|---|---|---|
| 1 | 첫 버전의 차트 | **숙달 밴드 파이만.** 막대와 추이 선은 시간이 되면 나중에 추가 |
| 2 | 형식 | Vega-Lite와 Mermaid를 **둘 다 그려 보고 결정** |
| 3 | 그리는 시점 | **요청할 때만** |
| 4 | 요청 감지 | **키워드로 코드가 감지** (Understand 프롬프트는 건드리지 않음) |
| 5 | 표준을 말하지 않은 경우 | **표준마다 파이 하나씩** (개수 상한 필요) |
| 6 | 위치 | **요약과 표 사이** (요약 → 차트 → 인용 행 표 → "You could ask") |
| 7 | "이걸 파이 차트로" 후속 질문 | POC에서 **되는지 측정만** (빌드 범위 아님) |
| 8 | POC 이후 | 다른 에이전트가 POC 실행 → 결과로 **정식 플랜** → owner 승인 → 빌드 |

## 3. 코드에서 확인한 사실 (플랜의 근거)

| 사실 | 위치 | 플랜에 주는 영향 |
|---|---|---|
| 밴드 수는 `standard` 행의 fact 문자열에 이미 있음: `students by band: 18 mastered, 0 near, 5 not yet (of 23)` | `orchestrator/student/evidence.py:209-213` | 파이 값은 이 문자열에서 읽음. 다시 계산하지 않음 |
| `roles`는 숫자 문자열이 키라서, 두 밴드의 수가 같으면 한 키에 역할이 둘 붙음 | `evidence.py:214-216` | 파이는 `roles`가 아니라 fact 문자열에서 읽어야 함 |
| `standard` 행은 반 질문(`section_summary`, 반 `reteach`)에만 있음. 학생 질문은 `trend` 행뿐 | `evidence.py:300-380`, `models.py:27` | 밴드 파이는 반 질문에서만 가능. 학생 질문 + 파이 요청은 차트 없이 답함 (문구는 정식 플랜에서) |
| 표는 행 종류별 builder registry이고, 칸은 fact 문자열에서 복사하며 `_cell`로 정리함 | `orchestrator/student/table.py:24-39, 116-128` | 차트 builder도 같은 모양으로 만듦 |
| 보이는 순서는 `layout.fold`가 정함: lead, 요약, 표, 다음 질문, 접힌 Details | `orchestrator/layout.py:39-43` | 차트는 요약과 표 사이에 한 줄 추가로 들어감 |
| 표는 `ReplyParts.table`로 전달되고 `student/verify._reply`가 채움 | `orchestrator/state.py:106-114`, `student/verify.py:148` | 정식 빌드에서 `chart` 필드를 같은 길로 추가 |
| 학생 5명 미만인 반과 표준은 evidence 단계에서 빠짐 | `evidence.py:184` (`reportable`) | 차트는 남은 행으로만 그리므로 같은 보호를 받음. 밴드 수는 이미 Details에 나오는 값이라 새로 드러나는 것은 없음 |
| Understand 프롬프트에 "표준 코드가 있는 질문은 prerequisites"라는 문장이 있음. C1에서 "표준을 말한 반 질문"이 한 번 잘못 분류됨 | `orchestrator/understand.py:35`, `studentAnalytics/POC5-result.md` | 차트 단어나 표준 코드가 들어가면 분류가 흔들릴 수 있음. P4에서 측정 |
| 대화 전체 한도 20,000자, 반 답변은 표준 최대 15행 | `.env.example:43, 106` | 파이 여러 개의 크기를 P2에서 측정 |

## 4. POC 목록

실행 순서는 P1 → P2 + P3 → P4 → P5 → P6입니다. **합격 기준은 실행 전에 고정**되어 있고, 실행 후에 바꾸지 않습니다.

### P1. 그려지는가 (Open WebUI, 가짜 서버)

가장 먼저 합니다. 여기서 두 형식이 모두 실패하면 나머지는 의미가 없습니다.

방법: `scripts.serve` 대신 작은 가짜 OpenAI 호환 서버(`charts/scripts/poc_stub_server.py`)를 같은 주소(`ORCH_HOST`:`ORCH_PORT`)에 띄웁니다. 이 서버는 질문에 들어 있는 키워드(예: `render-1a`)에 따라 미리 써 둔 답변을 SSE로 돌려줍니다. Open WebUI 설정은 바꾸지 않습니다. Open WebUI에서 그 키워드를 질문으로 보내고 라이트/다크 모드 화면을 캡처합니다.

| # | 확인할 것 | 미리 써 둔 답변 | 합격 기준 |
|---|---|---|---|
| P1a | Vega-Lite 파이 하나 | `S.ID.B.6`: 18 mastered, 0 near, 5 not yet (of 23) | 메시지 안에 차트가 그려짐. 코드가 아니라 그림으로 보임 |
| P1b | Mermaid 파이 하나 | 같은 데이터 | 위와 같음 |
| P1c | 파이 여러 개 | 표준 3개와 6개. Vega-Lite는 (1) 한 스펙 안에 작은 파이 여러 개, (2) 블록 여러 개. Mermaid는 블록 여러 개 | 3개와 6개 모두 그려지고 어느 파이가 어느 표준인지 읽힘 |
| P1d | 0인 밴드, 한 밴드에 전원 | `18 / 0 / 5`, `23 / 0 / 0` | 오류 없이 그려짐. 0인 밴드를 범례에 남길지 뺄지 화면을 보고 기록 |
| P1e | 마우스를 올리지 않아도 숫자가 보이는가 | 조각이나 범례에 학생 수 표시 | 세 밴드의 학생 수가 그림에서 읽힘 |
| P1f | 다크 모드 | Vega-Lite 세 가지: 기본(흰 배경), 투명 배경 + 중간 톤 글자, 어두운 배경 지정. Mermaid는 기본 | 라이트/다크 모두에서 글자와 범례가 읽히는 변형이 형식마다 하나 이상 |
| P1g | 실제 답변 모양 안에서 | 요약 문장 → 차트 → 인용 행 표 → "You could ask" → 접힌 `<details>` | 다섯 부분이 모두 제대로 보이고, 접힌 블록이 열리고 닫힘 |
| P1h | 위험한 라벨 | 제목과 라벨에 백틱, 따옴표, `</details>`, `<script>`, 200자 설명 | 접힌 블록이 깨지지 않고 스크립트가 실행되지 않음. 그려지지 않더라도 코드로 안전하게 보이면 통과로 기록 |
| P1i | 스트리밍 중의 모습 | P1a를 천천히 나눠 보냄 | 끝난 뒤 정상 차트. 도중에 오류 상자가 보이는지 기록 |

산출물: 변형별 화면 캡처(라이트/다크)와 아래 비교표. **형식은 owner가 캡처를 보고 고릅니다.**

| 비교 항목 | Vega-Lite | Mermaid |
|---|---|---|
| 그려짐 (P1a/P1b) | | |
| 파이 3개, 6개의 모양 (P1c) | | |
| 0인 밴드 처리 (P1d) | | |
| 숫자가 보임 (P1e) | | |
| 다크 모드 (P1f) | | |
| 위험한 라벨 (P1h) | | |
| 스트리밍 중 (P1i) | | |
| 파이 1/3/6/15개의 글자 수 (P2에서) | | |

중단 규칙: P1a와 P1b가 둘 다 그려지지 않으면 멈추고 보고합니다. 대안은 리서치 보고 3장에 있습니다.

### P2. 숫자가 맞는가 (코드만, Postgres)

방법: `charts/scripts/poc_pie_builder.py`. 모델 없이 실제 학생 경로의 데이터 단계로 여러 반의 `Analytics`를 만들고, `standard` 행마다 fact 문자열 `students by band: ...`에서 파이 스펙을 만듭니다. 두 형식 모두 만듭니다.

| # | 확인할 것 | 합격 기준 |
|---|---|---|
| P2a | 파이 값 = evidence 값 | 모든 (반, 표준) 행에서 세 밴드 수가 fact 문자열과 같고, 합이 `(of n)`의 n과 같음. **불일치 0건** |
| P2b | 파이 값 = 원본 데이터 | 반 5개를 골라 Postgres에서 직접 다시 센 밴드 수와 비교. **불일치 0건** |
| P2c | 스펙이 유효한가 | 만든 Vega-Lite 스펙 전부가 Open WebUI와 같은 버전(vega 6.2, vega-lite 6.4.1)으로 오류 없이 SVG가 됨. Node는 scratch 폴더에서만 설치 |
| P2d | 크기 | 파이 1, 3, 6, 15개일 때 형식별 글자 수를 기록. 합격 기준 없음 (상한을 정하기 위한 측정) |
| P2e | 숨겨진 행 | 5명 미만이라 빠진 표준과 반은 파이에도 없음. **새는 행 0건** |

데이터에서 대상 반을 고를 때 P2a는 가능한 한 모든 반을 돌립니다 (저널 기준 (반, 표준) 행 1,270개).

### P3. 요청을 알아채는가 (코드만)

방법: `charts/scripts/poc_detector.py`. 마지막 사용자 질문을 `pie`(파이 요청), `other_chart`(막대, 선 등 아직 지원하지 않는 차트 요청), `none` 셋 중 하나로 분류하는 키워드 감지기를 만들고 문장 목록으로 잽니다.

| 세트 | 내용 | 합격 기준 |
|---|---|---|
| 파이 요청 30개 이상 | "Show a pie chart of ...", "pie graph", "as a pie", "draw a pie chart for S.ID.B.6 ..." 등 표현을 바꿔서 | **27/30 이상**을 `pie`로 분류. 놓친 문장은 목록으로 |
| 다른 차트 요청 15개 이상 | "bar chart", "line graph", "plot the trend", "graph this" | 기록만 (v1은 지원 안 함). `pie`로 분류되면 실패로 셈 |
| 차트 요청이 아닌 문장 | eval 51개(`evals/eval_set.jsonl`), C1의 학생 질문 15개와 교육과정 질문, 그리고 차트 단어가 들어간 교육과정 문장 20개 이상 ("scatter plot", "graphing linear equations", "line plot", "bar model", "number line", "pie"가 들어간 분수 문장) | **`pie`나 `other_chart`로 분류되는 것 0건** |

주의: `S.ID.B.6`은 산점도에 관한 표준입니다. "plot", "graph", "line"은 수학 주제어이기도 해서 단어만 보면 틀립니다. 감지기는 "차트를 그려 달라는 표현"을 봐야 합니다.

### P4. 차트 단어가 Understand를 흔드는가 (Ollama)

키워드 감지는 Understand 프롬프트를 바꾸지 않지만, 질문 문장에 "pie chart"가 들어가면 분류가 달라질 수 있습니다. 실제 `orchestrator/understand.py`와 Ollama로 잽니다 (`studentAnalytics/scripts/poc_c1.py`와 같은 방식).

| 세트 | 내용 | 합격 기준 |
|---|---|---|
| 반 질문 + 파이 요청 15개 | C1의 반 질문에 파이 표현을 붙임. 표준을 말한 것 5개 포함 (예: "Show a pie chart of the mastery bands for Algebra 1 (3) with Smith0010 on S.ID.B.6") | **14/15 이상**이 맞는 intent(`section_summary` 또는 `reteach`)와 맞는 반/교사 이름 |
| 같은 15개에서 파이 표현을 뺀 것 | 기준선 | 기록 (차트 단어 때문인지, 원래 틀리는지 구분) |
| 학생 질문 + 파이 요청 5개 | "Pie chart for Jane0003 Doe0003" | 기록. 학생 intent로 가는지 |
| 차트 단어가 든 교육과정 질문 10개 | "What should students know before making a scatter plot?" | **학생 경로로 가는 것 0건** |

실패하면 대책 하나를 같은 세트로 다시 잽니다: 감지기가 찾은 차트 표현을 코드로 지운 문장을 Understand에 넣는 방법. 결과를 나란히 보고합니다. Understand 프롬프트를 고치는 대책은 51-case gate와 C1이 필요하므로 POC에서 하지 않고 선택지로만 적습니다.

### P5. 후속 질문 (Ollama, 측정만)

합격 기준이 없습니다. 숫자를 보고 정식 플랜에서 정합니다.

방법: 두 턴 대화 10개. 첫 턴은 반 질문과 실제 파이프라인이 낸 답변 텍스트, 둘째 턴은 "Draw that as a pie chart." 같은 후속 요청. 실제 Understand를 돌립니다.

기록할 것:
- 둘째 턴에서 intent가 반 intent로 나오고 반/교사 이름이 다시 채워지는 비율.
- 첫 답변에 차트 블록이 들어 있을 때와 없을 때의 차이 (Understand는 직전 답변의 앞부분을 봅니다).
- 표준을 말한 후속 요청("Pie chart for S.ID.B.6 please")의 결과.

### P6. 처음부터 끝까지 (실제 파이프라인, Ollama, Open WebUI)

방법: `charts/scripts/poc_e2e_server.py`. 실제 파이프라인을 그대로 만들고, **스크립트 안에서만** 배치 단계를 감싸 P3 감지기와 P2 builder로 만든 차트를 요약과 표 사이에 넣습니다. 제품 코드 파일은 고치지 않습니다. `scripts.serve` 대신 이 서버를 띄우고 Open WebUI에서 질문합니다. 형식은 P1 뒤에 owner가 고른 것을 쓰고, 아직 안 골랐으면 둘 다 합니다.

| # | 질문 | 기대 |
|---|---|---|
| P6a | 표준을 말한 반 질문 + 파이 | 그 표준의 파이 하나 |
| P6b | 표준을 말하지 않은 반 질문 + 파이 | 답변이 인용한 표준마다 파이 하나씩 |
| P6c | 반 reteach 질문 + 파이 | reteach 표준들의 파이 |
| P6d | 학생 질문 + 파이 | 차트 없이 정상 답변 |
| P6e | "pie"가 든 교육과정 질문 | 차트 없이 정상 KG 답변 |
| P6f | 파이 요청이 없는 반 질문 | 지금과 글자 하나 다르지 않은 답변 |

합격 기준:
- 여섯 개 모두 기대대로.
- 파이의 숫자가 같은 답변의 Details 안 `students by band`와 같음. **불일치 0건.**
- P6f의 답변이 감싸지 않은 파이프라인의 답변 모양과 같음 (차트 관련 텍스트 없음).
- 차트를 만드는 데 드는 시간을 기록 (builder만, 밀리초).
- P6a → P6b → P6c를 한 대화에서 이어서 물은 뒤 일반 질문 하나가 여전히 답해짐. 한도(20,000자)에 걸리면 몇 번째 턴에서 걸리는지 기록.

## 5. 넘겨받는 에이전트의 규칙

- 먼저 `CLAUDE.md`의 Progress log와 `charts/chart-in-chat-research.md`를 읽습니다. 필요한 소스 파일만 읽습니다.
- **제품 코드를 고치지 않습니다**: `orchestrator/`, `student_tools/`, `kg_tools/`, `common/`, `evals/`, `tests/`, `scripts/`. POC 코드는 `charts/scripts/`에만 둡니다. `charts/` 아래에 `__init__.py`를 만들지 않습니다 (boundary 테스트가 깨질 수 있음).
- `.env`, Open WebUI 관리자 설정, Open WebUI DB를 바꾸지 않습니다. 컨테이너를 고치지 않습니다.
- 가짜 서버와 e2e 서버는 `scripts.serve`가 꺼져 있을 때만 같은 주소에 띄우고, 끝나면 내립니다. 받은 API key를 로그에 남기지 않습니다.
- Ollama를 쓰는 POC(P4, P5, P6)는 동시에 돌리지 않습니다. 서버는 `OLLAMA_THINK=false`.
- Python은 `.venv/bin/python`. `.env`가 필요한 실행은 `set -a; . ./.env; set +a`. 새 패키지는 프로젝트에 설치하지 않고 scratch 환경에만 설치합니다.
- 화면 캡처는 Playwright로 합니다 (데모 녹화 때 쓴 방식, 로그인은 `.env`의 `DEMO_WEBUI_EMAIL` / `DEMO_WEBUI_PASSWORD`. 비밀번호에 특수문자가 있어 `.env`를 글자 그대로 읽어야 함). 안 되면 owner에게 화면 확인을 부탁합니다. POC용 대화는 끝나면 지웁니다.
- 학생 데이터는 합성 데이터만 씁니다. 외부 서비스로 보내지 않습니다.
- 사용자에게 보이는 문구와 테스트 질문은 영어, owner 보고는 한국어.
- 커밋과 push는 owner가 말할 때만 합니다.
- 결과는 POC마다 `charts/POC<번호>-result.md`에 씁니다 (`studentAnalytics/POC1-result.md` 형식: 무엇을 돌렸나, 결과 표, 합격 여부, 발견한 문제, 다음 결정). 화면 캡처는 `charts/screenshots/`. 진행은 `CLAUDE.md` Progress log와 `docs/progress.md`에 적습니다.
- 합격 기준에 못 미치면 기준을 바꾸지 말고 실패로 보고합니다.

## 6. 따라 할 기존 패턴

| 분류 | 위치 | 패턴 |
|---|---|---|
| POC 스크립트 | `studentAnalytics/scripts/poc_c1.py:1-20` | docstring에 목적, 합격 기준, 실행 명령. `sys.path.insert(0, parents[2])`로 repo root 추가 |
| fact에서 값 읽기 | `orchestrator/student/table.py:37-39, 21` | `_after(row, "시작 문구")`, 정규식으로 fact 문자열에서 복사 |
| 화면에 나가는 데이터 정리 | `orchestrator/student/table.py:24-30` | `_cell`: 한 줄, 링크와 markup 제거, 길이 제한 |
| 행 종류별 builder | `orchestrator/student/table.py:116-128` | `_BUILDERS` registry |
| 배치 | `orchestrator/layout.py:38-43` | 코드가 쓴 안전한 텍스트는 escape 없이 보이는 부분에 넣음 |
| 결과 문서 | `studentAnalytics/POC1-result.md` .. `POC5-result.md` | 결과 표 + 합격 여부 + 열린 질문 |
| 정식 빌드 때의 테스트 | `tests/test_student_table.py`, `tests/test_layout.py` | 가짜 `Analytics`로 builder와 배치를 단위 테스트 |

## 7. 위험

| 위험 | 가능성 | 대응 |
|---|---|---|
| 실제 채팅에서 그려지지 않음 (소스만 읽었고 UI에서 본 적 없음) | 낮음 | P1을 먼저 함. 둘 다 실패하면 중단 |
| 차트 단어가 Understand 분류를 바꿈 ("draw"가 off-topic으로, 표준 코드가 prerequisites로) | 중간 | P4에서 측정. 대책(차트 표현을 지우고 Understand에 넣기)도 같이 측정 |
| 키워드가 수학 주제어와 겹침 (plot, graph, line, bar) | 높음 | P3의 오탐 0건 기준. v1은 파이만이라 범위가 좁음 |
| 파이 여러 개가 너무 크거나 읽기 어려움 | 중간 | P1c에서 모양, P2d에서 크기. 상한은 정식 플랜에서 결정 |
| Vega-Lite가 다크 모드에서 흰 카드 | 높음 | P1f에서 세 가지 변형. owner가 캡처로 결정 |
| Mermaid 파이가 0인 조각이나 특수문자에서 깨짐 | 중간 | P1d, P1h |
| 이전 답변의 차트 블록이 다음 턴의 Understand 입력에 섞임 | 중간 | P5에서 차이를 측정 |
| 스트리밍 중 덜 온 JSON 때문에 오류가 깜빡임 | 중간 | P1i에서 관찰. 필요하면 차트를 마지막 조각으로 한 번에 보내는 방법을 정식 플랜에 |
| 가짜 서버를 내리지 않아 실제 서버가 안 뜸 | 낮음 | 규칙: 끝나면 내리고 `/readyz` 확인 |

## 8. POC가 답하지 않는 것 (정식 플랜에서 owner가 결정)

1. 파이 개수 상한 (P1c, P2d 결과로 제안).
2. 학생 질문에서 파이를 요청했을 때의 고정 문구.
3. 막대나 선을 요청했을 때(v1 미지원)의 고정 문구.
4. 밴드 색 (색각 이상을 고려한 세 색)과 0인 밴드를 범례에 남길지.
5. 질문이 말한 표준이 그 반의 행에 없을 때의 처리.
6. 후속 질문을 지원할지 (P5 숫자를 보고).
7. flag 이름과 기본값 (`ORCH_CHARTS`, 코드 기본값 false 제안).

## 9. POC 이후

1. 에이전트가 `charts/POC1-result.md` .. `POC6-result.md`를 쓰고 한국어로 요약 보고.
2. owner가 형식(Vega-Lite 또는 Mermaid)과 8장의 항목을 결정.
3. `ecc:planner`로 정식 플랜 작성 (새 모듈 `orchestrator/student/chart.py`, `ReplyParts.chart`, `layout.fold`, flag, 테스트, eval 후보). owner 승인.
4. 빌드: 테스트 먼저, 끝나면 `ecc:python-reviewer`와 `ecc:rag-pipeline-reviewer`, 화면에 데이터가 나가므로 `ecc:security-reviewer`도.

## 10. 규모

| POC | 필요한 것 | 크기 |
|---|---|---|
| P1 | Docker(Open WebUI), 가짜 서버, Playwright | 중간 (변형이 많음) |
| P2 | `nvsyn-postgres` | 작음 |
| P3 | 없음 | 작음 |
| P4 | Ollama | 작음 (질문 45개) |
| P5 | Ollama, 실제 답변 텍스트 | 작음 |
| P6 | 전체 스택 | 중간 |

전체 복잡도: 중간. P2와 P3은 서비스가 거의 필요 없어서 P1과 나란히 진행할 수 있습니다.
