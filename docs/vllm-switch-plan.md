# vLLM 연결 빌드 플랜 (v1, 승인 대기)

- 작성일: 2026-12-06. 아직 아무것도 만들지 않았습니다. 제품 코드는 수정하지 않았습니다.
- 계획 방식: ECC `plan` 절차를 이 세션 안에서 따랐습니다 (요구 정리, 코드 패턴 확인, 단계, 위험, 승인 대기).

## 1. 목표와 범위

**목표:** 이 저장소를 클론한 사람이 코드를 고치지 않고 `.env`만 바꿔서, Ollama 대신 vLLM(같은 컴퓨터든 다른 컴퓨터든)의 모델로 NVAI를 돌릴 수 있게 합니다.

**v1 범위**
- OpenAI 방식(`/v1/chat/completions`, `/v1/embeddings`, `/v1/models`)으로 말하는 모델 클라이언트 추가. vLLM이 이 방식을 씁니다.
- 채팅 모델과 임베딩 모델을 각각 `.env`로 고르기 (Ollama 또는 OpenAI 방식).
- 기본값은 지금과 같은 Ollama. `.env`를 안 바꾸면 동작이 변하지 않습니다.

**v1에 없는 것:** 스트리밍 토큰 출력, 여러 모델 서버 사이의 자동 전환, 외부 유료 API(OpenAI, Anthropic 등) 전용 기능. 외부 API로 학생 기록을 보내는 것은 별도 owner 결정입니다.

## 2. 지금 상태 (코드에서 확인한 사실)

- 모델을 부르는 코드는 `common/ollama_client.py`(82줄) 하나이고, Ollama 전용 주소 `/api/chat`, `/api/embed`, `/api/tags`를 씁니다.
- 파이프라인은 `common/protocols.py`의 `ChatModel.chat(messages, schema=)`과 `Embedder.embed(texts)`만 씁니다. Understand, Synthesize, Verify, 학생 경로, 차트는 Ollama를 모릅니다.
- `OllamaClient`를 직접 만드는 곳은 다섯 군데입니다: `orchestrator/wiring.py:43`, `scripts/ingest.py:35`, `scripts/healthcheck.py:60,71`, `scripts/build_eval_candidates.py:185`, `tests/test_kg_tools_live.py:22`.
- JSON 스키마 출력을 쓰는 곳은 두 군데입니다: `orchestrator/understand.py`와 `orchestrator/followup.py`. 스키마에 쓰인 기능은 `enum`, `["string","null"]` 타입, `required`뿐입니다. 나머지 네 군데의 `chat()` 호출은 일반 텍스트입니다.
- 지금 Ollama는 `qwen3:14b`(Q4_K_M, 4비트로 줄인 모델)를 4,096 토큰 창으로 돌립니다 (`/api/ps`에서 확인).
- 2026-12-06 확인: Ollama의 OpenAI 방식 주소로 Understand 요청을 보내면 지금 방식과 같은 JSON이 나옵니다. think 끄기 필드가 없으면 14.7초, 있으면 2.2초였습니다 (질문 1개).
- `ingest`는 Neo4j에 기록된 임베딩 모델 이름이 설정과 다르면 실행을 거부합니다 (`ingest/pipeline.py:41-49`, `ingest/validate.py:37`). 질문에 답할 때(검색)는 이 검사가 없습니다.

## 3. 설계

```
.env  CHAT_BACKEND / EMBED_BACKEND
        │
common/model_clients.py (새 파일: 고르는 곳)
        ├─ ollama            → common/ollama_client.py   (그대로)
        └─ openai_compatible → common/openai_client.py   (새 파일)
        │
orchestrator/wiring.py, scripts/* 는 고르는 함수만 부름
```

1. **새 클라이언트 `common/openai_client.py`.** `chat()`, `embed()`, `has_model()`, `close()`를 가집니다. 재시도 규칙은 Ollama 클라이언트와 같습니다 (5xx와 연결 오류는 재시도, 4xx는 바로 `LLMUnavailable`).
   - 스키마가 있으면 `response_format = {"type": "json_schema", "json_schema": {"name": ..., "schema": ...}}`로 보냅니다.
   - 답은 `choices[0].message.content`에서 읽습니다. 비어 있으면 `LLMUnavailable`입니다.
   - API 키가 있으면 `Authorization: Bearer`로 보냅니다. 키는 오류 문장과 로그에 넣지 않습니다.
2. **서버마다 다른 필드는 코드가 아니라 `.env`에 둡니다.** think 끄기는 서버마다 필드 이름이 다릅니다 (Ollama는 `reasoning_effort`, vLLM은 `chat_template_kwargs`). 그래서 `CHAT_API_EXTRA_BODY`(JSON)를 요청 본문에 합칩니다. `model`과 `messages`는 덮어쓸 수 없습니다.
3. **채팅과 임베딩을 따로 고릅니다.** vLLM은 서버 하나가 모델 하나를 띄우므로 채팅과 임베딩의 주소가 다릅니다. 지금은 객체 하나가 둘 다 하지만, `wiring.py`에서 채팅용과 임베딩용을 따로 만들게 됩니다.
4. **고르는 곳 `common/model_clients.py`.** `build_chat_model()`, `build_embedder()`, `chat_model_name()`, `embed_model_name()`. 고른 쪽의 설정만 읽으므로, 둘 다 OpenAI 방식이면 `OLLAMA_*` 값이 없어도 됩니다.
5. **기존 모듈 규칙.** `common/ollama_client.py`, `common/protocols.py`, 파이프라인 단계는 수정하지 않습니다. 재시도 코드 약 15줄이 두 클라이언트에 중복되지만, 기존 파일을 건드리지 않으려고 받아들입니다. 새 파일은 `common/`만 import하므로 `tests/test_module_boundaries.py`를 통과합니다.

## 4. 파일

| 파일 | 작업 | 내용 |
|---|---|---|
| `common/openai_client.py` | 새로 | OpenAI 방식 클라이언트 |
| `common/model_clients.py` | 새로 | 백엔드를 고르는 함수 4개 |
| `common/settings.py` | 추가 | 설정 클래스 3개 (백엔드 선택, 채팅 API, 임베딩 API). 기존 클래스는 그대로 |
| `orchestrator/wiring.py` | 수정 약 6줄 | `OllamaClient(...)` 대신 고르는 함수, 임베딩 객체 분리, `model_name` |
| `scripts/ingest.py` | 수정 3줄 | `build_embedder()`, `embed_model_name()` |
| `scripts/healthcheck.py` | 수정 | `check_ollama_models`를 백엔드 공통 `check_models`로 |
| `scripts/build_eval_candidates.py` | 수정 2줄 | 고르는 함수 사용 |
| `tests/test_kg_tools_live.py` | 수정 2줄 | 고르는 함수 사용 (vLLM 컴퓨터에서도 live 테스트 가능) |
| `common/errors.py` | 수정 1줄 | `LLMUnavailable` 설명의 "Ollama"를 "model server"로 |
| `.env.example` | 추가 | 5장의 항목 |
| `tests/test_openai_client.py`, `tests/test_model_clients.py` | 새로 | 6장 |
| `tests/test_settings.py` | 추가 | 새 설정 검사 |
| `docs/vllm-setup.md` | 새로 | 클론한 사람용 안내 (영어): vLLM 띄우기, `.env`, 확인 명령 |

## 5. `.env` 항목 (이름은 제안, owner 확인 필요)

```
# ollama | openai_compatible  (기본 ollama)
CHAT_BACKEND=ollama
EMBED_BACKEND=ollama

# CHAT_BACKEND=openai_compatible 일 때
CHAT_API_BASE_URL=            # 예: http://<vLLM 컴퓨터>:8000/v1
CHAT_API_KEY=
CHAT_API_MODEL=               # 예: Qwen/Qwen3-14B
CHAT_API_TIMEOUT_S=60
CHAT_API_MAX_RETRIES=3
CHAT_API_TEMPERATURE=0
CHAT_API_EXTRA_BODY=          # 예 (vLLM, Qwen3 think 끄기): '{"chat_template_kwargs":{"enable_thinking":false}}'

# EMBED_BACKEND=openai_compatible 일 때
EMBED_API_BASE_URL=
EMBED_API_KEY=
EMBED_API_MODEL=              # 예: Qwen/Qwen3-Embedding-0.6B
```

`OPENAI_` 접두사는 쓰지 않습니다. 다른 도구들이 `OPENAI_API_KEY`를 자동으로 읽기 때문입니다. URL과 모델 이름은 코드 기본값이 없습니다 (masterplan 규칙 5). `openai_compatible`을 골랐는데 URL이나 모델이 비어 있으면 시작할 때 설정 오류로 멈춥니다.

## 6. 단계 (테스트 먼저)

- **T0** 브랜치를 새로 만듭니다 (`feat/model-backend`, `master`에서). 기준 숫자를 같은 날 다시 잽니다: 지금 Ollama 방식으로 51개 게이트의 p50, p95.
- **T1** `tests/test_openai_client.py`를 먼저 씁니다 (`tests/test_ollama_client.py`와 같은 `httpx.MockTransport` 방식). 검사할 것:
  - 요청이 `<base>/chat/completions`로 가고 `model`, `messages`, `stream: false`가 들어 있음
  - 스키마가 있을 때만 `response_format`이 들어감
  - `EXTRA_BODY`가 합쳐지고, 없으면 안 들어가고, `model`과 `messages`는 못 덮어씀
  - temperature는 설정했을 때만 들어감
  - 키가 있으면 Bearer 헤더, 없으면 헤더 없음, 오류 문장에 키가 없음
  - `choices`가 비었거나 `content`가 null이면 `LLMUnavailable`
  - embed: `index` 순서로 정렬해 돌려줌, 개수가 다르면 `LLMUnavailable`
  - 5xx 재시도 후 성공, 재시도 소진 시 `LLMUnavailable`, 4xx는 재시도 안 함
  - `has_model`
- **T2** `common/openai_client.py`와 설정 클래스를 만들어 T1을 통과시킵니다.
- **T3** `tests/test_model_clients.py`를 먼저 쓰고 `common/model_clients.py`를 만듭니다. 검사할 것: 기본값이면 둘 다 Ollama, 채팅만 바꾸기, 둘 다 바꾸면 `OLLAMA_*` 없이 동작, 모르는 백엔드 값 거부, URL이나 모델이 비면 거부, 이름 함수가 고른 쪽의 모델 이름을 줌.
- **T4** `wiring.py`, 스크립트 세 개, live 테스트, `errors.py`, `.env.example`을 고칩니다. `make test`와 ruff(코드 폴더)를 돌립니다.
- **T5** `docs/vllm-setup.md`를 씁니다.
- **T6** 리뷰: `ecc:python-reviewer`, `ecc:security-reviewer`(API 키, 네트워크로 나가는 요청). 임베딩 백엔드까지 바꿀 때는 `ecc:rag-pipeline-reviewer`도 돌립니다.

## 7. 검증 (합격 기준은 실행 전에 고정, 바꾸지 않음)

Ollama 하나를 같이 쓰므로 아래 실행은 서로 겹치지 않게, 다른 세션의 측정과도 겹치지 않게 합니다.

| # | 어디서 | 확인할 것 | 합격 기준 |
|---|---|---|---|
| V1 | Mac | 단위 테스트, ruff, 모듈 경계 | 전부 통과 |
| V2 | Mac | `.env`를 안 바꿨을 때 (Ollama 기본) | 51개 게이트 51/51 모두 1.0, 기준 대비 회귀 없음 |
| V3 | Mac | 새 클라이언트를 Ollama의 `/v1`에 연결 (`CHAT_BACKEND=openai_compatible`) | 게이트 51/51 모두 1.0. C1 14/15 이상. C3 PASS (심은 틀린 숫자 40/40 거부). p50이 T0에서 잰 값의 1.5배 이하 |
| V3e | Mac | 임베딩 클라이언트: 같은 문장 20개를 `/api/embed`와 `/v1/embeddings`로 | 차원 1024, 코사인 0.9999 이상 20/20 |
| V4 | vLLM | 작은 확인 (제품 서버 없이): 모델 목록, Understand와 followup 스키마로 질문 15개, think 끄기, 틀린 키 | 목록에 모델 있음. JSON이 15/15 유효하고 제품의 pydantic 모델을 통과. 답에 `<think>` 0건, 빈 답 0건. 틀린 키는 `LLMUnavailable`이고 문장에 키 없음. 시간은 기록 |
| V5 | vLLM | 채팅만 vLLM으로 바꾸고 전체 | 지금 게이트와 같은 기준 (51/51 모두 1.0). C1 14/15 이상. C3 PASS (40/40 거부). 실패하면 기준을 낮추지 않고 어느 사례인지 보고 |
| V6 | vLLM | 동시 질문 3쌍 | 합격 기준 없음, 시간 기록 |
| V7 | 새 폴더 | 클론만으로 되는가: 새로 클론, venv, `make test`, `.env.example`로 `.env` 작성, `scripts.healthcheck`, 질문 1개 | 코드 수정 없이 전부 통과 |
| V8 | vLLM | (임베딩도 vLLM으로 옮길 때만) 9장 결정 3 참고 | 차원 1024. 그 뒤 기준은 owner 결정 후 고정 |

V1~V3은 vLLM 없이 Mac에서 끝납니다. V4부터는 떠 있는 vLLM 서버가 필요합니다.

## 8. 위험

| 위험 | 내용 | 대응 |
|---|---|---|
| think가 안 꺼짐 | 답이 몇 배 느려지거나, 답에 `<think>` 글이 섞여 Understand가 "unsupported"로 떨어짐 | `CHAT_API_EXTRA_BODY`, V4에서 확인. vLLM의 필드 이름은 기억에 의존한 값이라 V4가 실제 확인 |
| 스키마 출력 방식이 다름 | Ollama와 vLLM은 JSON을 강제하는 엔진이 다름 | V4에서 두 스키마 15/15 |
| 모델이 달라 답이 달라짐 | Ollama는 4비트 모델, vLLM은 보통 원본 정밀도 | 게이트, C1, C3가 판정 (V5) |
| 긴 프롬프트 | Ollama는 창(지금 4,096 토큰)을 넘는 프롬프트를 말없이 자르고, vLLM은 400 오류를 냄. 지금 프롬프트가 4,096을 넘는 경우가 있는지는 재지 않았음 | vLLM을 더 큰 창으로 띄우고, V5에서 400이 나오는지 봄 |
| 임베딩 불일치 | vLLM 임베딩 벡터가 Neo4j의 기존 벡터와 다를 수 있음 | v1 첫 확인은 임베딩을 Ollama에 둠 (결정 3) |
| 네트워크와 키 | 질문과 학생 기록이 네트워크를 지나감. 키는 `.env`의 비밀값 | 키 필수 권장, 로그와 오류에 키 금지(T1 테스트). 실제 학생 데이터 전에 암호화 구간 필요 |
| `.env`의 JSON 값 | `.env`를 source하면 특수문자 값이 잘리는 기존 문제 | 작은따옴표로 감싸고 `test_settings`에 검사 추가 |
| 포트 충돌 | vLLM 기본 포트 8000은 우리 서버 포트와 같음 | 같은 컴퓨터면 vLLM을 다른 포트로 |

## 9. owner가 정할 것

1. **어디서 돌립니까?** (가) Mac의 NVAI가 다른 컴퓨터의 vLLM을 부름, (나) 다른 컴퓨터에 클론해서 거기서 전부 돌림. 코드는 같고, (나)는 Neo4j 덤프 복원과 합성 학생 DB 옮기기가 추가로 필요합니다 (둘 다 git에 없음).
2. **vLLM에 올릴 모델.** 제안: `Qwen/Qwen3-14B` (지금과 같은 계열).
3. **임베딩.** 제안: 첫 확인은 Ollama에 그대로 둡니다. (나)에서 Ollama를 전혀 안 쓰려면 그 컴퓨터에서 다시 임베딩(약 100분)하는 쪽이 가장 깨끗합니다. 기존 벡터를 그대로 쓰려면 비교 기준을 먼저 정해야 합니다.
4. **`.env` 이름과 기본값** (5장) 그대로 괜찮습니까?
5. **커밋 시점.** 제안: V1~V3 통과 후 커밋, V5 통과 후 `master`에 머지. 커밋과 푸시는 owner 말씀이 있을 때만 합니다.

### owner 답변 (2026-12-06)

1. **Mac Studio에서 DGX Spark로 SSH해서 씁니다.** 이 플랜은 "NVAI는 Mac에서 돌고 vLLM은 Spark에서 돈다"로 읽었습니다. SSH 포트 포워딩(`ssh -L <Mac 포트>:localhost:<vLLM 포트> <spark>`)을 쓰면 `CHAT_API_BASE_URL=http://localhost:<Mac 포트>/v1`이 되고, 구간이 암호화되며 Spark의 포트를 바깥에 열 필요가 없습니다. (Spark 안에 클론해서 전부 돌리는 뜻이었다면 코드는 같고 V7 절차를 Spark에서 하면 됩니다.)
2. **모델:** Spark의 vLLM에 이미 올라가 있는 `cyankiwi/Qwen3.6-35B-A3B-AWQ-4bit`. API에서 부르는 이름은 `--served-model-name`의 `qwen3.6-35b-a3b`입니다 (같은 서버의 다른 이름: `qwen3.6-27b`, `qwen2.5-7b-fp8`, `qwen2.5-vl-7b`). 지금의 `qwen3:14b`와 다른 모델이므로 답이 달라질 수 있고, V5가 판정합니다. 이 모델의 think 끄기 필드는 V4에서 확인합니다.
3. **임베딩:** Ollama에 그대로 둡니다 (`EMBED_BACKEND=ollama`). V8은 하지 않습니다.
4. **`.env` 이름과 기본값:** 5장 그대로.
5. **커밋 시점:** V1~V3 통과 후 커밋, V5 통과 후 `master`에 머지.

## 10. 분량

| 부분 | 시간 |
|---|---|
| T1~T5 (코드와 테스트, 문서) | 1.5~2시간 |
| V1~V3 (게이트 2번, C1, C3) | 약 40분 |
| T6 리뷰와 수정 | 약 30분 |
| V4~V7 (vLLM이 이미 떠 있을 때) | 약 1.5시간 |
| V8 (선택) | 30분~2시간 |

vLLM 설치와 모델 내려받기 시간은 넣지 않았습니다. 새 코드는 약 200줄, 테스트는 약 250줄로 예상합니다.

## 11. 진행 기록

**2026-12-06, Mac 부분 (T0~T5)**
- 브랜치 `feat/model-backend` (`master` `20a06df`에서 시작).
- 새 파일: `common/openai_client.py`, `common/model_clients.py`, `docs/vllm-setup.md`, 테스트 4개 (`tests/test_openai_client.py`, `test_model_clients.py`, `test_model_wiring.py`, `test_healthcheck_models.py`).
- 수정: `common/settings.py`(클래스 3개 추가), `orchestrator/wiring.py`, `scripts/ingest.py`, `scripts/healthcheck.py`, `scripts/build_eval_candidates.py`, `tests/test_kg_tools_live.py`, `common/errors.py`(설명 문장), `.env.example`.
- 플랜과 다른 점 세 가지:
  1. `studentAnalytics/scripts/poc_c1.py`와 `poc_c3.py`도 고쳤습니다 (모델을 만드는 줄만). 두 스크립트가 `OllamaClient`를 직접 만들고 있어서, 고치지 않으면 새 백엔드로 C1과 C3를 돌릴 수 없었습니다. 질문과 합격 기준은 그대로입니다.
  2. T0의 기준 측정을 따로 돌리지 않았습니다. V2(새 코드, Ollama 방식)가 같은 날 같은 설정의 숫자이므로 V3의 시간 비교 기준으로 씁니다.
  3. `.env.example`의 새 API 항목은 빈 값이 아니라 주석으로 넣었습니다. 숫자 항목이 빈 값이면 설정 오류가 나기 때문입니다.
- 검증 결과는 아래 표에 적습니다.

| # | 결과 |
|---|---|
| V1 | 통과. 단위 테스트 전체와 ruff(코드 폴더), 모듈 경계 검사 |
| V2 | 통과. `.env`를 안 바꾼 새 코드(Ollama 방식): 게이트 51/51 모두 1.0, 오류 0, 기준 대비 회귀 없음, p50 7.4초, p95 18.8초 |
| V3 | 통과. 새 클라이언트를 Ollama의 `/v1`에 연결: 게이트 51/51 모두 1.0, 오류 0, p50 8.1초(V2의 1.10배, 기준 1.5배 이하), p95 15.8초. C1 14/15, 오분류 0. C3 PASS (표시 37/40, 대체 1, 거부 2, 심은 틀린 숫자 거부 40/40, 중앙값 9.4초). 게이트는 리뷰 수정 전 코드로, C1과 C3는 수정 후 코드로 돌았습니다 |
| V3e | 하지 않음. 임베딩은 Ollama에 두기로 했습니다 (결정 3). 임베딩 클라이언트는 단위 테스트로만 확인했습니다 |
| V4 | 통과 (Spark, vLLM v0.20.1, `qwen3.6-35b-a3b`, 창 32,768). 모델 목록에 있음. think 끄기: 필드 없이 26.1초(추론 3,093자), `chat_template_kwargs.enable_thinking=false`로 1.9초(추론 0자). Understand 스키마 15/15, follow-up 스키마 5/5, `<think>` 0건, 중앙값 1.8초. 일반 텍스트 0.4초. 창보다 긴 프롬프트는 400, 없는 모델 이름은 404로 `LLMUnavailable`. 틀린 키는 이 서버에 키가 없어 시험하지 못했습니다 |

**리뷰 (T6):** `ecc:python-reviewer`와 `ecc:security-reviewer` 모두 CRITICAL과 HIGH 없음. 반영한 것: 다른 컴퓨터로 가는 평문 http 거부(`CHAT_API_ALLOW_PLAINTEXT`, `EMBED_API_ALLOW_PLAINTEXT`로만 허용), 빈 답은 Ollama처럼 그대로 돌려줌(null일 때만 오류), 오류 문장에서 키를 자르기 전에 가리고 제어 문자를 지움, 주소의 `user:password@` 거부, 셸의 프록시 변수 무시, 재시도 끝 실패에 상태 코드 표시, 임베딩 답 모양 검사, 테스트가 셸 변수에 흔들리지 않게 `tests/conftest.py`에 fixture 추가. 남긴 것: Langfuse에 예외 문장이 기록될 가능성(이번 변경 전부터 있던 경로, 미확인), charts POC 스크립트 두 개는 여전히 Ollama 직접 호출, 429와 408은 재시도하지 않음.

**Spark 연결:** SSH `spark` 항목이 비밀번호 로그인이라 에이전트가 터널을 열 수 없었습니다. vLLM 포트가 사내 주소로 열려 있어 확인은 직접 주소(`CHAT_API_ALLOW_PLAINTEXT=true`)로 했습니다. 그 포트는 키 없이 네트워크 전체에 열려 있습니다.

**2026-12-06, vLLM 부분 (Spark, `qwen3.6-35b-a3b`, 채팅만 vLLM, 임베딩은 Ollama)**

| # | 결과 |
|---|---|
| V5 게이트 | **불합격.** 50/51, 오류 0, p50 5.2초, p95 11.2초. 실패 사례 `variant-02`: 질문의 코드 뒤에 마침표가 있고(`5.NF.A.1.`), 이 모델은 마침표까지 복사해 코드를 못 찾음(`not_found`). `qwen3:14b`는 마침표를 뺌 |
| V5 C1 | 통과. 14/15, 오분류 0, 중앙값 1.7초. 놓친 문항: `Jane0003 Deo0003`을 학생과 교사로 나눔 |
| V5 C3 | **불합격 (스크립트 판정 C3 FAIL).** model text shown (all checks passed): 24/40. model text replaced by a code-written sentence (claim check): 8/40. 거부 8/40. 심은 틀린 숫자 거부 40/40, 코드가 쓴 안내 40/40, 중앙값 5.6초. 틀린 숫자가 화면에 나간 경우는 없고, 모델 글이 검사에 걸려 대체되거나 거부된 비율이 `qwen3:14b`(대체 1, 거부 2)보다 높음 |
| V6 | 하지 않음 (사용량 한도) |
| V7 | 통과. 새 클론 + 묶음 전체 설치 + `.env`에 vLLM 줄만 추가: 단위 테스트 통과, healthcheck 5/5 PASS, 질문 1개 답함. 발견: `make setup`이 `orchestrator` 묶음을 설치하지 않아 새 클론에서 테스트가 안 돌았음 (`Makefile` 한 줄 수정, 미커밋) |

결론: 연결은 됩니다. 이 모델로 바꾸는 것은 V5 기준을 통과하지 못했으므로 `master` 머지는 하지 않았습니다.

## 12. Spark 모델용 요약 프롬프트 (2026-12-06 밤, 진행 중)

owner 지시: C3 불합격은 학생 요약 프롬프트(`orchestrator/student/synthesize.py`의 `SYSTEM`)를 이 모델에 맞게 손보는 쪽을 먼저 진행. 합격 기준은 C3 스크립트의 기준 그대로입니다 (심은 틀린 숫자 전부 거부, 안내 전부 유지, 모델 글이 표시되지 않은 경우 40건 중 4건 이하).

**제품 코드는 아직 바꾸지 않았습니다.** 후보 프롬프트는 저장소 밖 스크래치 폴더에 있고, 실행기가 프롬프트만 바꿔 실제 C3(질문, 증거, 검사, 합격 기준 그대로)를 돌립니다. Spark 모델에서 효과가 확인된 뒤에 테스트 먼저, 그다음 코드에 넣습니다.

### 12.1 Spark 모델 실패 16건의 분류 (V5 초안 40건을 읽음)

| 유형 | 건수 | 예 |
|---|---|---|
| 여러 표준의 숫자를 한 문장에 묶은 범위 문장 | 6 | "scores ranging from 33.3% to 66.7% [1]" |
| 인용 번호를 증거 줄 번호가 아니라 문장 순번처럼 쓰거나 한 칸 밀림 | 5 | `F.IF.B.4 [4]` (실제 줄은 [5]), 표준마다 `[1]` |
| 추세 표현이 기록과 다름 | 2 | "held steady" (기록은 down) |
| 증거에 없는 숫자 | 1 | "above 87%" |
| 표준 코드 오타 | 1 | `12.4.12.CI.1` (실제 `9.4.12.CI.1`) |
| 수업 이름의 숫자가 [1] 줄에 없음 | 1 | "Algebra 2 ... [1]" (검사기 쪽 한계) |

같이 본 것: 이 모델은 "최대 4개 표준" 규칙을 덜 지킵니다 (학생 진척 답에서 표준 중앙값 6개, 최대 12개. `qwen3:14b`는 중앙값 4개, 최대 5개).

### 12.2 후보

`SYSTEM`에 규칙 3개를 추가합니다 (기존 문장은 그대로).

```
- The citation is the number in brackets that starts the evidence line you copied from. It never counts your
  sentences, and a number written under one line is never cited with another line.
- A sentence with a number names one standard only. Never write a range ('from ... to ...') or a comparison
  across standards. The first sentence has no number unless it is written under [1].
- Describe a trend with the word in its 'change since' line (up, down or no change). Never call a score stable,
  steady, flat or stalled unless that line says 'no change'.
```

- **후보 A:** 위 규칙 3개 + 사용자 메시지 마지막 줄 끝에 `Name at most four standards, one per sentence.` 추가.
- **후보 B:** 위 규칙 3개만 (사용자 메시지는 그대로).

**토큰 여유:** Ollama의 창은 4,096토큰이고 넘으면 조용히 잘립니다. 가장 긴 프롬프트(학생 진척)가 현재 3,477토큰, 후보는 3,601토큰이라 답에 약 495토큰이 남습니다. 프롬프트를 더 늘릴 여지는 작습니다.

### 12.3 Ollama(`qwen3:14b`)에서의 결과: 회귀 없음

| | 현재 프롬프트 (V3) | 후보 A | 후보 B |
|---|---|---|---|
| 스크립트 판정 | C3 PASS | C3 PASS | C3 PASS |
| 모델 글 표시 | 37/40 | 38/40 | 38/40 |
| 코드 문장으로 대체 | 1 | 2 | 1 |
| 거부 | 2 | 0 | 1 |
| 심은 틀린 숫자 거부 | 40/40 | 40/40 | 40/40 |
| 안내 유지 | 40/40 | 40/40 | 40/40 |
| 요약 1건 중앙값 / 최대 | 9.4초 / 24.4초 | 8.5초 / 15.7초 | 8.7초 / 20.7초 |
| 반 요약에서 가장 약한 표준(`S.ID.B.6`) 언급 | 9/10 | 6/10 | 9/10 |

- 후보 A, B에서 걸린 건은 평균 점수 87.7%를 "87.7% of students"로 쓴 것(3건)과 다른 줄의 숫자 66.7%(1건)로, 새 규칙과 무관한 기존 유형입니다.
- 후보 A는 반 요약에서 가장 약한 표준을 덜 언급했습니다 (합격 기준에는 없는 항목, 10건 표본이라 우연일 수 있음). 표준을 4개로 묶으면서 점수가 높은 표준만 고른 답이 생겼습니다.
- 게이트는 돌리지 않았습니다. 제품 코드가 바뀌지 않았고, 게이트 51건은 이 프롬프트를 쓰지 않습니다. 프롬프트를 코드에 넣은 뒤에 돌립니다.

### 12.4 아직 못 한 것과 다음 순서

**Spark 모델에서는 후보를 돌리지 못했습니다.** 이 작업 시점에 Mac이 Spark와 다른 네트워크에 있었고, Tailscale의 Spark 노드는 46일째 offline에 키가 만료돼 다른 경로가 없었습니다. 따라서 후보가 Spark 모델의 실패를 줄이는지는 **확인되지 않았습니다.**

다음 순서 (Spark와 같은 네트워크에서). **클론해서 그대로 따라 할 수 있는 실행판: `docs/spark-test/README.md`** (후보 파일과 실행기도 그 폴더에 있음):

1. 후보 B, 그다음 후보 A를 Spark 모델로 C3 (각 약 4분, 겹치지 않게).
   ```
   D=/Users/yunwesth/LearningCommonsRAG-scratch/vllm-check-2026-12-06/prompt
   CHAT_BACKEND=openai_compatible CHAT_API_BASE_URL=http://<Spark 주소>:8000/v1 CHAT_API_MODEL=qwen3.6-35b-a3b \
   CHAT_API_EXTRA_BODY='{"chat_template_kwargs":{"enable_thinking":false}}' CHAT_API_ALLOW_PLAINTEXT=true \
   .venv/bin/python $D/c3_candidate.py spark_b $D/candidate_a_system.txt
   # 후보 A: 끝에 $D/candidate_a_tail.txt 를 붙이고 라벨을 spark_a 로
   ```
2. 통과한 후보가 있으면: 테스트 먼저, `SYSTEM`(후보 A면 사용자 메시지 줄도) 수정, `ecc:python-reviewer`, Ollama에서 C3와 게이트, Spark에서 C3와 게이트.
3. 둘 다 불합격이면 남은 실패 초안을 읽고 후보를 한 번 더 다듬거나, Spark에 `Qwen3-14B`를 올려 비교 (owner 결정).
4. 게이트의 `variant-02`(코드 끝 마침표)는 별도 항목이고 아직 owner 결정 대기입니다.

참고: C3는 온도를 서버 기본값으로 둡니다. Ollama `qwen3:14b`의 기본값은 temperature 0.6, top_k 20, top_p 0.95입니다. vLLM 쪽 기본값은 확인하지 못했습니다. 기본값이 더 높다면 Spark 쪽 초안이 더 흩어지는 원인 중 하나일 수 있습니다 (확인 안 됨). 실제 서비스는 temperature 0으로 돕니다.

스크래치 폴더(저장소 밖): `/Users/yunwesth/LearningCommonsRAG-scratch/vllm-check-2026-12-06/prompt/` (`candidate_a_system.txt`, `candidate_a_tail.txt`, `c3_candidate.py`, `count_tokens.py`, `show_evidence.py`, 초안과 로그).
