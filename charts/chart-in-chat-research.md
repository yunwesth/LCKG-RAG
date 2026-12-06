# 채팅창 안에서 차트 그리기: 리서치 보고

- 조사일: 2026-12-06
- 방법: ECC `search-first` 스킬, 리서치 에이전트 1회
- 상태: 조사만 끝남. 코드는 바뀌지 않았고, 아래 추천안은 아직 owner가 결정하지 않았습니다.

## 1. 결론

새 오픈소스를 들여올 필요가 없습니다. Open WebUI 0.13.4가 채팅 메시지 안의 `vega-lite` 코드 블록과 `mermaid` 코드 블록을 이미 차트로 그려 줍니다. 라이브러리는 이미지에 들어 있어서 인터넷이 필요 없습니다.

추천안은 **코드가 검증된 evidence 행으로 Vega-Lite 스펙(JSON)을 만들고, 그것을 답변 텍스트에 코드 블록으로 넣는 작은 새 모듈**입니다. 모델은 차트 종류와 그릴 항목만 정해진 목록에서 고릅니다. 새 Python 의존성은 없습니다.

확인 수준:

- 실행 중인 컨테이너(`learningcommonsrag-open-webui-1`, v0.13.4)의 소스를 읽어 확인했습니다.
- 같은 버전의 라이브러리로 UI 밖에서 Vega-Lite 렌더링을 재현했습니다.
- 로그인한 실제 채팅에서 그려지는 것은 아직 보지 못했습니다. Mermaid는 렌더링 자체를 해 보지 않았습니다.

## 2. 요구사항과 제약

| 항목 | 내용 |
|---|---|
| 원하는 것 | 사용자가 "막대 차트로 보여줘", "파이 차트 그려줘"라고 하면 채팅창 안에 차트가 그려짐 |
| 전달 경로 | 우리 서버는 Open WebUI의 tool이 아니라 OpenAI 호환 모델로 붙어 있음. 그래서 차트는 답변 텍스트(markdown) 안에 실려 가야 함 |
| 정확도 | 모델은 숫자를 자유롭게 쓰지 않음. 숫자는 SQL과 evidence 행에서 코드가 가져옴 |
| 개인정보 | 학생 데이터는 외부 서비스로 나가면 안 됨 |
| 오프라인 | 데모 때 인터넷이나 CDN 없이 동작해야 함 |
| 모듈성 | 새 모듈로 추가하고 Synthesize, Verify는 다시 쓰지 않음 |
| 크기 | `orchestrator/api.py`가 대화 전체 20,000자(`ORCH_MAX_CHARS`), 메시지 50개(`ORCH_MAX_MESSAGES`)를 넘으면 거부함. 코드 기본값과 `.env.example` 기준이며 실제 `.env` 값은 읽지 않았음 |

## 3. Open WebUI 0.13.4가 채팅에서 그릴 수 있는 것

"확인"은 실행 중인 이미지의 소스를 읽은 것을 뜻합니다. 브라우저에서 눌러 본 것은 없습니다.

| 형식 | 표시 위치 | 외부 모델 답변에서 되는가 | 필요한 설정 | 오프라인 | 확인 |
|---|---|---|---|---|---|
| `vega-lite` / `vega` 코드 블록 (JSON 스펙) | 메시지 안 SVG. 확대/이동, 다운로드, 복사 가능. 그려지면 코드는 숨겨짐 | 됨 (그냥 텍스트) | 없음 | 됨. `vega ^6.2.0`, `vega-lite ^6.4.1` 내장. 외부 로드는 차단되고 SVG는 DOMPurify를 거침 | 확인 + UI 밖 재현 |
| `mermaid` 코드 블록 (`pie`, `xychart`) | 메시지 안 SVG | 됨 | 없음 | 됨. `mermaid ^11.17.2` 내장 | 소스 확인. xychart 모양은 못 봄 |
| `html` / `svg` 코드 블록 | 옆 패널(Artifacts). 메시지에는 코드로 남음 | 됨 | "Detect Artifacts Automatically" (기본 켜짐, 모바일 제외) | CDN을 안 쓰면 됨 | 확인 |
| 본문에 직접 쓴 HTML (`<svg>`, `<img>`, `<div>`) | 그려지지 않고 텍스트로 보임 | 해당 없음 | 해당 없음 | 해당 없음 | 확인 |
| `<iframe src="http://우리서버/...">` | 메시지 안 iframe. 스크립트 금지 | 됨 | 없음 | 됨 | 소스 확인. 높이 자동 맞춤 없음, 브라우저가 우리 서버에 닿아야 함, 페이지에 Bearer key를 요구할 수 없음 |
| markdown 이미지, http(s) URL | 메시지 안 | 됨 | 없음 | 됨 | 확인. 위와 같은 접근/인증 문제 |
| markdown 이미지, `data:` URI | 메시지 안 | 됨 | 없음 | 됨 | 소스 확인, 눌러 보지 않음. 크기가 문제 (아래) |
| SSE 청크의 `delta.images` | 메시지 텍스트 위 | 소스상 됨 | 없음 | 됨 | 소스만 확인, 끝까지 동작은 미확인 |
| SSE 청크의 `"event"` 키 (`embeds`) | 메시지 위 샌드박스 iframe, 스크립트 허용 | 소스상 됨. 외부 모델용으로는 문서에 없음 | 없음 | HTML이 JS를 안에 담으면 됨 | 소스만 확인. 업그레이드 때 바뀔 수 있음 |
| 내장 Visualizations 도구 (`render_visualization`, 0.13.4 신규) | 메시지 안 격리 프레임 | 안 됨. Open WebUI가 tool 루프를 가져야 하고 모델이 HTML/JS를 씀 | 기본 꺼짐 | 됨 | 확인. 우리 규칙과 맞지 않음 |
| Python "Run" 버튼 (Pyodide + matplotlib) | 코드 블록 아래, 클릭 후 | 사용자가 직접 실행해야 함 | `ENABLE_CODE_EXECUTION` (기본 True) | 아마 됨 (미확인) | 임의 코드, 클릭 필요, 첫 로딩 느림 |

### 다크/라이트 모드

- Mermaid는 페이지 테마에 맞춰 `dark` 또는 `default` 테마를 고릅니다.
- Vega-Lite 출력은 흰 배경 사각형과 검은 글자입니다 (재현한 SVG에서 확인). 그래서 두 모드 모두에서 흰 카드처럼 보일 가능성이 큽니다. UI에서 직접 본 것은 아닙니다.

### 크기

| 방식 | 크기 |
|---|---|
| 지금의 접힌 반 요약 답변 | 약 4,300자 (저널 기준) |
| Vega-Lite 코드 블록, 데이터 3-6개 | 431-697자 (측정) |
| Vega-Lite 코드 블록, 15행 | 약 2-3.5 KB (추정) |
| 같은 차트를 base64 SVG `data:` URI로 | 6,230-14,738자 (측정) |
| matplotlib PNG | 더 큼 (측정 안 함) |

이미지를 텍스트에 넣으면 한두 턴 만에 20,000자 한도를 넘습니다. 스펙 블록은 그렇지 않습니다.

### Turn memory

학생 답변은 turn memory에 저장되지 않습니다 (`orchestrator/graph.py` 161행). 그래서 학생 답변에만 차트를 넣으면 memory key에 영향이 없습니다.

## 4. 후보 비교

별 수, 라이선스, 날짜는 2026-12-06에 GitHub API와 PyPI에서 확인한 값입니다.

### 4.1 형식과 라이브러리

| 이름 | 라이선스 | 별; 최신 | 출력 | "모델은 스펙, 코드는 데이터"에 맞는가 | 새 의존성 | 개인정보/오프라인 | 보안 | 점수 |
|---|---|---|---|---|---|---|---|---|
| Vega-Lite 스펙 + Open WebUI 렌더러 | BSD-3 | 5.6k; v6.5.0 (내장 6.4.1) | JSON, 브라우저에서 SVG | 맞음. 코드가 고정 틀을 채움 | 없음 | 완전 로컬 | 스펙은 코드가 만듦. 라벨에서 백틱 제거 필요 | **9**: 이미 UI에 있고, 작고, 선언형 |
| Mermaid `pie` / `xychart` | MIT | 91k; 내장 11.17.2 | 텍스트, SVG로 그려짐 | 맞음 | 없음 | 로컬 | 라벨의 따옴표와 줄바꿈이 문법을 깨뜨림 | **7.5**: 테마를 따르지만 파이와 기본 막대/선뿐 |
| vl-convert-python | BSD-3 | 175; 1.9.0 | Vega-Lite를 SVG/PNG로 | 맞음 (같은 스펙) | 33 MB wheel 하나 | 네트워크 불필요 (README) | 낮음 | 7: 테스트용 검증기로 유용 |
| Altair | BSD-3 | 10.5k; 6.3.0 | Python에서 Vega-Lite JSON | 맞음 | 여러 개 | 로컬 | 낮음 | 6: 틀 세 개에는 과함 |
| matplotlib | PSF 계열 | 23.6k; 3.11.2 | PNG/SVG | 맞음 | numpy, pillow 등 | 로컬 | 낮음 | 6: 탄탄하지만 전달 경로가 문제 |
| pygal | LGPL-3.0 | 2.8k; 3.1.3 | SVG | 맞음 | 순수 Python | 기본 SVG가 외부 JS를 참조 (기억, 재확인 안 함) | SVG는 `<img>`로만 | 5 |
| 기존 표 안의 유니코드 막대 (우리 코드) | 해당 없음 | 해당 없음 | `████░░ 78.3%` 같은 텍스트 | 맞음 | 없음 | 로컬 | 없음 | 5: 어떤 클라이언트에서도 되지만 파이는 불가 |
| Flint (`microsoft/flint-chart`) | MIT | 4.6k; v1.2 | 짧은 스펙을 Vega-Lite/ECharts/Chart.js로 변환 | 설계는 맞음 | Node. Python 포트는 미리보기 | 직접 돌리면 로컬. 호스팅 MCP 서버는 쓰면 안 됨 | 낮음 | 5: 아직 어림. 지켜볼 만함 |
| Plotly + Kaleido | MIT | 19k; 7.2.0 | HTML/JS 또는 PNG | 맞음 | Kaleido 1.x는 Chrome 필요 | 확인 안 함 | HTML은 iframe 필요 | 4 |
| ECharts / pyecharts | Apache-2.0 / MIT | 68k / 15.8k | HTML 안 JS | 맞음 | pyecharts는 기본으로 CDN 로드 (기억) | CDN 문제 | HTML/JS | 4 |
| Chart.js | MIT | 68k; v4.6.3 | JS로 canvas | 맞음 | 0.13.4에 내장이지만 내장 도구 전용 | 로컬 | iframe 안 HTML/JS | 4 |
| Kroki (자체 호스팅) | MIT | 4.4k | HTTP 서비스 | 맞음 | 컨테이너 추가 | 자체 호스팅 | 낮음 | 4: 운영할 서비스가 늘어남 |
| Bokeh | BSD-3 | 20.5k; 3.10.2 | HTML + BokehJS | 맞음 | 확인 안 함 | 확인 안 함 | HTML/JS | 3 |
| QuickChart (자체 호스팅) | AGPL-3.0 | 2.1k; 마지막 릴리스 2022-12 | Chart.js 설정을 PNG로 | 맞음 | Node 서비스 | 자체 호스팅 | 낮음 | 3: AGPL, 추가 서비스 |
| Observable Plot | ISC | 5.5k; v0.6.19 | JS로 SVG | 맞음 | Node | 로컬 | 낮음 | 3: Python 경로 없음 |

### 4.2 이미 "채팅에서 차트 요청"을 하는 프로젝트 (참고용)

| 프로젝트 | 차트를 정하는 방식 | 우리 정확도 규칙과 맞는가 | 메모 |
|---|---|---|---|
| Open WebUI 내장 Visualizations (0.13.4) | 모델이 HTML/SVG/JS를 씀 | 아니오 | 샌드박스 설계는 좋음 |
| Open WebUI 커뮤니티 "Visualize Data" 함수들 | 대화 텍스트를 모델에 보내 HTML을 만드는 것으로 보임 (코드는 못 봄) | 아니오 | Open WebUI 안에서 도는 구조라 우리와 다름 |
| Classic298/open-webui-plugins "Inline Visualizer" (BSD-3, 642) | 확인 못 함 | 모름 | Open WebUI 플러그인 |
| antvis/mcp-server-chart (MIT, 4.4k) | 선언형. 모델이 데이터까지 인자로 채움 | 일부 | 기본 렌더러가 AntV 호스팅 서비스라 학생 데이터가 나감 |
| hustcc/mcp-echarts, hustcc/mcp-mermaid, isaacwasserman/mcp-vegalite-server, apache/echarts-mcp | 선언형, 데이터는 모델이 줌 | 일부 | 우리는 MCP 클라이언트가 아님. 참고만 |
| nyanp/chat2plot (MIT, 280; 마지막 릴리스 2023-06) | 모델이 JSON 차트 설정을 내고 코드가 그림 | 예. 가장 가까운 설계 | 오래됨. 패키지 말고 아이디어(작은 pydantic 스키마)만 가져옴 |
| microsoft/lida (MIT, 3.3k) | 모델이 그리기 코드를 쓰고 실행 | 아니오 | |
| vanna-ai/vanna (MIT, 23.8k, 보관됨) | Text-to-SQL. 차트는 모델이 Plotly 코드를 씀 (기억) | 아니오 | 보관된 저장소 |
| sinaptik-ai/pandas-ai (24k) | 모델이 Python을 씀 (기억) | 아니오 | |
| microsoft/data-formulator (MIT, 17.8k) | 읽지 않음 | 모름 | 라이브러리가 아니라 앱 |
| LangChain / LlamaIndex | 선언형 차트 도구를 찾지 못함. 흔한 방식은 Python REPL로 matplotlib | 아니오 | |

## 5. 결정안

**추천: 조합(Compose).** 형식은 Vega-Lite, 렌더러는 Open WebUI 내장, 스펙을 만드는 얇은 코드는 우리가 씁니다.

- 메시지 안에 그려지고, 오프라인이며, 새 의존성이 없고, 작은 차트는 1 KB가 안 되는 유일한 방법입니다.
- 스펙은 코드가 evidence 행에서 채우는 데이터라서 모델이 숫자를 쓰지 않습니다.
- 같은 스펙을 나중에 다른 UI(vega-embed)나 서버(vl-convert)에서 그릴 수 있습니다.
- 기존의 "채팅에서 차트" 패키지는 모델이 코드를 쓰거나 모델이 데이터를 넘기는 구조라서 가져올 만한 것이 없습니다.

**차선: Mermaid `pie` / `xychart` 블록.** 같은 경로, 같은 모듈 모양입니다.

**두 안의 차이.** Vega-Lite는 범례, 밴드별 색, 묶음 막대, 일관된 스타일을 주지만 다크 모드에서 흰 카드로 보일 가능성이 크고 마우스 올림 표시가 없습니다. Mermaid는 테마를 따르고 더 짧지만 파이와 기본 막대/선만 있고 라벨에 특이한 문자가 있으면 깨지기 쉽습니다.

둘 다 Open WebUI에서만 차트로 보입니다. 다른 클라이언트에서는 코드 블록으로 보입니다.

## 6. 코드에 넣는 방법 (스케치)

1. **요청 감지.** 새 모듈(예: `orchestrator/chart/request.py`)이 마지막 사용자 턴에서 차트 단어(chart, graph, plot, pie, bar, line)를 찾아 작은 enum을 돌려줍니다. 코드만 쓰므로 Understand 프롬프트를 건드리지 않고 51-case gate를 다시 돌릴 필요가 없습니다. 다른 방법은 Understand의 JSON 스키마에 선택 필드 `chart`를 넣는 것으로, 돌려 말한 요청에 더 강하지만 gate와 C1을 다시 돌려야 합니다.
2. **스펙 선택.** 닫힌 enum만 가진 pydantic `ChartSpec` (종류: bar, pie, line; 값: 반 평균, 밴드 수, 추이). 행 종류마다 허용되는 차트를 정하는 registry를 두고, intent별 기본값을 둡니다.
3. **evidence에서 만들기.** 새 `orchestrator/student/chart.py`. `table._BUILDERS`와 같은 builder registry로, 표가 읽는 같은 `Analytics.rows`를 읽습니다.
   - `standard` 행: 반 평균 막대, `roles`의 `band_count:*`로 파이.
   - `trend` 행: `points`(스냅샷 이름, 날짜, 점수)로 선 또는 묶음 막대.
   - 값은 이미 서식이 적용된 문자열에서 읽으므로 차트, 표, 숫자 검사가 일치합니다.
   - 라벨은 `_cell`과 같은 정리 함수를 거치고 백틱도 제거합니다.
4. **배치.** `ReplyParts`에 `chart: str | None`을 추가하고, 표를 채우는 곳(`student/verify._reply`)에서 채우고, `layout.fold`가 요약과 표 사이에 보이게 넣습니다. flag(예: `ORCH_CHARTS`, 코드 기본값 false) 뒤에 둡니다. 바뀌는 곳은 표를 넣을 때와 같은 세 곳(`state.py`, `layout.py`, `student/verify.py`)과 settings입니다. Synthesize, Verify의 검사, `claims.py`는 그대로입니다.
5. **테스트와 eval.**
   - 단위: 감지 문구(맞는 것과 아닌 것), 행 종류별 기준 스펙(값이 evidence 문자열과 같은지), 0명인 밴드, 위험한 라벨(백틱, 따옴표, `</details>`), `STUDENT_MAX_ROWS`에서의 크기 상한, 배치 순서, boundary 테스트.
   - 스펙 유효성은 개발용 검사로 (vl-convert-python 또는 Vega-Lite JSON 스키마).
   - eval 후보(`reviewed=false`): 반 막대 차트, 한 표준의 밴드 파이, 학생 추이 차트, KG 질문에서의 차트 요청(차트 없이 정상 답변), 없는 데이터의 차트(고정 안내문).
   - Open WebUI 라이트/다크 모드에서 실제 확인.

## 7. owner가 정할 것

1. **첫 버전의 차트 종류.** 제안: 표준별 반 평균 막대, 한 표준의 숙달 밴드 파이, MP1 → MP2 → Current 선. 여러 표준에 걸친 파이는 의미가 없습니다.
2. **요청할 때만 그릴지, 데이터가 맞으면 항상 그릴지.** 보이게 둘지 접힌 Details 안에 넣을지.
3. **학생 경로만 할지.** KG 답변에는 숫자가 거의 없습니다. 선수 학습 체인 그림은 다른 기능입니다.
4. **"이걸 막대 차트로 그려줘" 후속 질문.** 학생 턴은 turn memory에 없어서, 대화에서 반이나 학생을 다시 찾아 학생 경로를 다시 돌려야 합니다 (UI에서 학생 답변이 43-54초 걸렸다는 기록이 있음). 첫 질문에서 차트를 같이 요청하면 피할 수 있습니다.
5. **다크 모드.** 흰 카드를 받아들일지, 투명 배경에 중간 톤 글자로 할지.
6. **UI 종속.** Open WebUI를 바꾸는 이야기가 나온 적이 있습니다. 블록은 Open WebUI에서만 그려지지만 스펙 자체는 옮길 수 있습니다.
7. **감지 방법.** 키워드(gate 재실행 없음) 또는 Understand(gate + C1).
8. **밴드 색.** 빨강/초록은 색각 이상 사용자에게 문제입니다. 표를 글자 대체물로 남겨 둡니다.
9. **크기 예산.** 15행이면 블록이 약 2-3.5 KB입니다. 행 수를 제한하거나 `prepare()`에서 과거 답변의 차트 블록을 떼어 내는 방법이 있습니다.
10. **Open WebUI 업그레이드.** 차트 렌더링은 0.10.0과 0.11.0에서 바뀐 적이 있습니다. 데모는 고정한 이미지 digest가 지켜 줍니다.

## 8. 확인하지 못한 것

- 로그인한 Open WebUI 채팅에서 차트를 그려 보지 않았습니다. Vega-Lite는 같은 라이브러리 버전으로 UI 밖에서 재현했고, Mermaid는 렌더링하지 않았습니다.
- `event`/`embeds`와 `delta.images` 경로는 소스만 읽었습니다. Open WebUI가 다음 턴에 메시지 파일을 모델에 어떻게 다시 보내는지는 모릅니다.
- markdown `data:` 이미지, `<iframe src>` 경로, 오프라인 Pyodide는 실행해 보지 않았습니다.
- 실제 `.env`의 `ORCH_MAX_CHARS`는 읽지 않았습니다 (비밀 파일).
- 커뮤니티 "Visualize Data" 함수의 코드는 페이지에서 볼 수 없었습니다. Classic298 플러그인은 README 표만 읽었습니다.
- 기억에 의존하고 오늘 재확인하지 않은 것: pygal의 외부 JS 참조, pyecharts의 CDN 기본값, PandasAI와 Vanna가 코드를 쓴다는 점, matplotlib 라이선스 문구.
- vl-convert에 들어 있는 Vega-Lite 버전, Altair의 런타임 의존성 수는 확인하지 않았습니다.
- LlamaIndex 차트 도구는 검색 결과가 없었습니다.
- 사용한 검색 경로: PyPI JSON API, npm, GitHub(`gh`, 인증됨), 웹 검색과 공식 문서, 웹 검색으로 본 MCP 디렉터리. MCP registry API는 직접 조회하지 않았습니다.

## 9. 실제 채팅에서 확인할 예시 블록

아래 블록은 **아직 Open WebUI에서 그려 보지 않은 예시**입니다. Open WebUI에서 답변 하나를 편집해 붙여 넣으면 코드 변경 없이 모양을 볼 수 있습니다. `78.3`과 `18 / 5`는 저널에 있는 합성 데이터 값이고, 나머지 숫자는 모양을 보기 위해 지어낸 값입니다.

막대 (표준별 반 평균):

```vega-lite
{
  "$schema": "https://vega.github.io/schema/vega-lite/v6.json",
  "title": "Class average by standard",
  "data": {"values": [
    {"standard": "S.ID.B.6", "avg": 78.3},
    {"standard": "A.REI.B.3", "avg": 81.0},
    {"standard": "A.REI.3", "avg": 74.5}
  ]},
  "mark": "bar",
  "encoding": {
    "x": {"field": "standard", "type": "nominal", "sort": null, "title": "Standard"},
    "y": {"field": "avg", "type": "quantitative", "scale": {"domain": [0, 100]}, "title": "Class average (%)"}
  }
}
```

파이 (한 표준의 숙달 밴드):

```vega-lite
{
  "$schema": "https://vega.github.io/schema/vega-lite/v6.json",
  "title": "S.ID.B.6: students by band (of 23)",
  "data": {"values": [
    {"band": "Mastered", "students": 18},
    {"band": "Near", "students": 0},
    {"band": "Not yet", "students": 5}
  ]},
  "mark": {"type": "arc"},
  "encoding": {
    "theta": {"field": "students", "type": "quantitative"},
    "color": {"field": "band", "type": "nominal", "sort": null, "title": "Band"}
  }
}
```

선 (한 학생의 추이):

```vega-lite
{
  "$schema": "https://vega.github.io/schema/vega-lite/v6.json",
  "title": "Score by snapshot",
  "data": {"values": [
    {"snapshot": "MP1", "score": 62.0},
    {"snapshot": "MP2", "score": 70.5},
    {"snapshot": "Current", "score": 74.0}
  ]},
  "mark": {"type": "line", "point": true},
  "encoding": {
    "x": {"field": "snapshot", "type": "ordinal", "sort": null, "title": "Snapshot"},
    "y": {"field": "score", "type": "quantitative", "scale": {"domain": [0, 100]}, "title": "Score (%)"}
  }
}
```

차선(Mermaid)으로 같은 파이와 막대. Mermaid 파이가 0인 조각을 받는지는 확인이 필요해서 여기서는 뺐습니다.

```mermaid
pie showData title S.ID.B.6 students by band (of 23)
    "Mastered" : 18
    "Not yet" : 5
```

```mermaid
xychart-beta
    title "Class average by standard"
    x-axis ["S.ID.B.6", "A.REI.B.3", "A.REI.3"]
    y-axis "Class average (%)" 0 --> 100
    bar [78.3, 81.0, 74.5]
```

## 10. 출처

Open WebUI:

- 실행 중인 이미지 `ghcr.io/open-webui/open-webui:v0.13.4`: `/app/package.json`, `/app/build/_app/immutable/chunks/*.js.map`, `/app/backend/open_webui/utils/middleware.py`, `socket/main.py`, `utils/files.py`, `tools/visualizations.py`, `env.py`, `config.py`
- https://github.com/open-webui/open-webui/blob/v0.13.4/CHANGELOG.md
- https://docs.openwebui.com/features/chat-conversations/chat-features/visualizations.md
- https://docs.openwebui.com/features/chat-conversations/chat-features/code-execution/mermaid.md
- https://docs.openwebui.com/features/chat-conversations/chat-features/code-execution/artifacts.md
- https://docs.openwebui.com/features/extensibility/plugin/development/events.md
- https://docs.openwebui.com/features/extensibility/plugin/development/rich-ui.md
- https://corgea.com/advisories/vulnerabilities/CVE-2026-70480 (Vega 외부 로딩, 0.11.0에서 수정됐다고 보고됨)

형식과 라이브러리:

- https://github.com/vega/vega-lite
- https://github.com/vega/altair
- https://github.com/vega/vl-convert
- https://github.com/mermaid-js/mermaid
- https://mermaid.js.org/syntax/xyChart.html
- https://github.com/matplotlib/matplotlib
- https://github.com/plotly/plotly.py
- https://github.com/plotly/Kaleido
- https://github.com/apache/echarts
- https://github.com/pyecharts/pyecharts
- https://github.com/chartjs/Chart.js
- https://github.com/bokeh/bokeh
- https://github.com/Kozea/pygal
- https://github.com/typpo/quickchart
- https://github.com/observablehq/plot
- https://github.com/yuzutech/kroki
- https://github.com/microsoft/flint-chart
- https://www.microsoft.com/en-us/research/blog/flint-a-visualization-language-for-the-ai-era

참고 프로젝트:

- https://github.com/antvis/mcp-server-chart
- https://github.com/hustcc/mcp-echarts
- https://github.com/hustcc/mcp-mermaid
- https://github.com/isaacwasserman/mcp-vegalite-server
- https://github.com/apache/echarts-mcp
- https://github.com/microsoft/lida
- https://github.com/nyanp/chat2plot
- https://github.com/vanna-ai/vanna
- https://github.com/sinaptik-ai/pandas-ai
- https://github.com/microsoft/data-formulator
- https://github.com/nl4dv/nl4dv
- https://github.com/Classic298/open-webui-plugins
- https://openwebui.com/f/omar97/visualize
- https://openwebui.com/f/iqballx/visualize_v2
- https://www.openwebui.com/f/kavinthangavel/visualize_data_v2
- https://arxiv.org/abs/2601.15385 (VegaChat)

읽은 프로젝트 파일: `orchestrator/layout.py`, `orchestrator/student/table.py`, `orchestrator/student/evidence.py`, `orchestrator/student/models.py`, `orchestrator/api.py`, `orchestrator/turn_memory.py`, `common/settings.py`, `docker-compose.yml`

임시 자료 (세션 scratchpad, 사라질 수 있음): `/private/tmp/claude-501/s/228909075227/scratchpad/chart-research/` (추출한 Open WebUI 소스 `owui-src/`, 렌더 테스트 `vega-test/render.mjs`와 `bar.svg`, `pie.svg`, `line.svg`)
