# Spark 최종 시험 (vLLM `qwen3.6-35b-a3b`): 후보 프롬프트 B, A의 C3

작성 2026-12-07. 어제(12-06) Mac이 Spark와 다른 네트워크에 있어서 하지 못한 시험입니다.
배경과 지금까지의 결과: `docs/vllm-switch-plan.md` 11~12장. 설정 방법: `docs/vllm-setup.md`.

## 무엇을 시험하나

Spark의 vLLM 모델(`qwen3.6-35b-a3b`)은 학생 요약 시험 C3에서 불합격했습니다 (모델 글 표시 24/40, 합격선 36/40 이상).
그래서 `orchestrator/student/synthesize.py`의 `SYSTEM` 프롬프트에 규칙 3개를 더한 **후보 2개**를 만들었고,
Mac의 Ollama(`qwen3:14b`)에서는 둘 다 통과했습니다. **Spark 모델에서 통과하는지는 아직 모릅니다.** 이 문서가 그 시험입니다.

| 후보 | 내용 |
|---|---|
| B | 지금 프롬프트 + 규칙 3개 (`candidate_system.txt`) |
| A | B + 사용자 메시지 끝에 한 줄 "Name at most four standards, one per sentence." (`candidate_a_tail.txt`) |

제품 코드는 바뀌지 않습니다. 실행기(`c3_candidate.py`)가 메모리 안에서만 프롬프트를 바꿔 진짜 C3를 돌립니다.

**합격 기준 (C3 스크립트가 직접 판정, 바꾸지 않음):**
- 심은 틀린 숫자 40/40 거부
- 코드가 쓴 안내문 40/40 유지
- 모델 글이 표시되지 않은 경우 4건 이하 (표시 36/40 이상)

## 0. 준비물

- Spark에 SSH 접속 가능, Spark 안에서 vLLM이 떠 있음 (`curl http://localhost:8000/v1/models`에 `qwen3.6-35b-a3b`가 보여야 함).
- Spark에 `git`, `python3.11+`, `make`, `docker`. (`docker`는 학생 데이터베이스용입니다. 없으면 맨 아래 "Mac에서 실행하는 방법"을 보세요.)
- 이 폴더가 GitHub에 올라가 있어야 합니다 (맨 아래 "올리기 전 확인").

## 1. 클론과 설치

```bash
ssh spark                                   # 본인 SSH 항목 이름
git clone https://github.com/yunwesth/LCKG-RAG.git LearningCommonsRAG
cd LearningCommonsRAG
git checkout feat/model-backend
make setup                                  # .venv 와 모든 의존성 묶음 설치, .env.example 을 .env 로 복사
make test                                   # 통과해야 다음으로 (단위 테스트)
```

## 2. 학생 데이터베이스 (합성 데이터)

C3는 학생 Postgres(합성 데이터, 개인정보 없음)를 읽습니다. `demo-synthetic-database/`는 git에 없으므로 Mac에서 복사합니다
(14 MB, Mac에서 실행):

```bash
rsync -a --exclude 'stack/.data' ~/LearningCommonsRAG/demo-synthetic-database/ spark:~/LearningCommonsRAG/demo-synthetic-database/
```

Spark에서 Postgres를 띄우고 채웁니다 (비밀번호는 임의로 정하세요. 합성 데이터라 민감하지 않습니다):

```bash
cd ~/LearningCommonsRAG/demo-synthetic-database
docker run -d --name nvsyn-pg -e POSTGRES_PASSWORD=admin-pw -e POSTGRES_DB=nv_live_synthetic \
  -p 127.0.0.1:5433:5432 postgres:15.6
sleep 8
python3 generator/generate.py -o /tmp/fill.sql                      # 기본값: seed 2027, 학생 960명
P="docker exec -i nvsyn-pg psql -X -q -v ON_ERROR_STOP=1 -U postgres -d nv_live_synthetic"
$P < schema/001_schema.sql
$P < schema/002_reference_rows.sql
$P -v app_pw=reader-pw < stack/roles.sql                            # 읽기 전용 role app_reader
$P < /tmp/fill.sql
$P -At < checks/shape_checks.sql | awk '{print $NF}' | sort | uniq -c   # 위반 수가 전부 0 이어야 함
cd ..
```

## 3. `.env` 수정 (Spark 안에서 vLLM은 localhost)

`.env`를 열어 아래 값만 바꿉니다 (나머지는 `.env.example` 기본값 그대로).

```
CHAT_BACKEND=openai_compatible
CHAT_API_BASE_URL=http://localhost:8000/v1
CHAT_API_MODEL=qwen3.6-35b-a3b
CHAT_API_TEMPERATURE=0
CHAT_API_EXTRA_BODY='{"chat_template_kwargs":{"enable_thinking":false}}'

EMBED_BACKEND=ollama            # 이 시험은 임베딩을 쓰지 않습니다. OLLAMA_* 줄은 지우지 말고 그대로 두세요.

STUDENT_DB_ENABLED=true
STUDENT_PG_HOST=127.0.0.1
STUDENT_PG_PORT=5433
STUDENT_PG_DATABASE=nv_live_synthetic
STUDENT_PG_USER=app_reader
STUDENT_PG_PASSWORD=reader-pw   # 2번에서 정한 값
```

`localhost`는 평문 거부 규칙에 걸리지 않으므로 `CHAT_API_ALLOW_PLAINTEXT`는 필요 없습니다.
(Mac에서 Spark 주소로 직접 부를 때만 `CHAT_API_ALLOW_PLAINTEXT=true`가 필요합니다.)
`OLLAMA_THINK=false`가 `.env`에 있는지도 확인하세요 (예제 파일에서는 비어 있습니다).

## 4. 연결 확인

```bash
curl -s http://localhost:8000/v1/models | head -c 300     # id 에 qwen3.6-35b-a3b
set -a; . ./.env; set +a
.venv/bin/python -m scripts.healthcheck                   # 모델 줄이 PASS 인지 (Neo4j 줄은 Spark 에 없으면 FAIL 이어도 이 시험과 무관)
```

`.env`를 source하면 특수문자가 든 값이 잘립니다. 위 값들에는 특수문자가 없어서 괜찮습니다.

## 5. 시험 (한 번에 하나씩, 겹치지 않게. 각 약 4분)

같은 모델 서버에 동시에 두 개를 돌리면 시간이 틀어집니다. 꼭 순서대로 하세요.

```bash
cd ~/LearningCommonsRAG
set -a; . ./.env; set +a
D=docs/spark-test

# 후보 B (규칙 3개만)
.venv/bin/python $D/c3_candidate.py spark_b $D/candidate_system.txt 2>&1 | tee ~/spark-test-b.log

# 후보 A (규칙 3개 + 사용자 메시지 끝 한 줄)
.venv/bin/python $D/c3_candidate.py spark_a $D/candidate_system.txt $D/candidate_a_tail.txt 2>&1 | tee ~/spark-test-a.log
```

초안 전문은 `~/spark-test-out/c3_drafts_spark_b.txt`, `c3_drafts_spark_a.txt`에 저장됩니다.
출력 끝에 `C3 PASS` 또는 `C3 FAIL`이 나옵니다.

### 읽을 숫자

| 항목 | 합격선 | 어제 Spark(현재 프롬프트) | Ollama 후보 B / A |
|---|---|---|---|
| 모델 글 표시 | 36/40 이상 | 24/40 | 38 / 38 |
| 코드 문장으로 대체 | (참고) | 8 | 1 / 2 |
| 거부 | (참고) | 8 | 1 / 0 |
| 심은 틀린 숫자 거부 | 40/40 | 40/40 | 40/40 |
| 안내 유지 | 40/40 | 40/40 | 40/40 |

## 6. 결과에 따른 다음 단계

| 결과 | 할 일 |
|---|---|
| B 또는 A가 C3 PASS | 그 후보로 진행: 테스트 먼저 → `orchestrator/student/synthesize.py`의 `SYSTEM` 수정 (A면 사용자 메시지 끝 줄도) → `ecc:python-reviewer` → Mac에서 Ollama C3 + 51개 게이트 → Spark에서 C3 + 게이트. 이 단계는 Claude에게 맡기면 됩니다 |
| 둘 다 FAIL | 실패 초안(`~/spark-test-out/`)을 읽고 후보를 한 번 더 다듬기, 또는 Spark에 `Qwen3-14B`를 올려 비교 (owner 결정) |
| 둘 다 PASS | 반 요약에서 가장 약한 표준을 더 잘 언급하는 쪽을 고르는 것이 안전합니다 (Ollama에서 B 9/10, A 6/10) |

실패 초안을 읽을 때 볼 것: 범위 문장("from 33.3% to 66.7%"), 인용 번호 한 칸 밀림(`[4]`인데 실제 줄은 `[5]`), "held steady" 같은
추세 표현 오류, 표준 4개 초과. 분류표는 `docs/vllm-switch-plan.md` 12.1절.

## 결과를 Mac으로 가져오기

```bash
# Mac 에서
scp spark:~/spark-test-b.log spark:~/spark-test-a.log ~/Desktop/
scp -r spark:~/spark-test-out ~/Desktop/
```

그리고 Claude에게 "스파크 C3 결과 봐줘"라고 하면 로그 두 개와 초안 폴더를 읽고 이어갑니다.

---

## Mac에서 실행하는 방법 (Spark에 데이터베이스를 만들기 싫을 때)

Mac에는 이미 학생 데이터베이스(`nvsyn-postgres`, :5433)가 있으니 Spark의 vLLM만 부르면 됩니다. Mac이 Spark와 **같은 네트워크**에 있어야 합니다.

```bash
# 방법 1: 터널 (이 터미널은 열어 둠)
ssh -N -L 8001:localhost:8000 spark
# .env: CHAT_API_BASE_URL=http://localhost:8001/v1   (localhost 라 평문 허용 불필요)

# 방법 2: 직접 (사내망, 합성 데이터만)
# .env: CHAT_API_BASE_URL=http://<Spark 사내 주소>:8000/v1  과  CHAT_API_ALLOW_PLAINTEXT=true
```

그 뒤 5번의 명령을 Mac의 `~/LearningCommonsRAG`에서 그대로 실행합니다 (`.env`의 나머지 줄은 이미 맞게 되어 있습니다).
시험 중에는 Mac의 Ollama로 다른 일을 하지 마세요.

## 올리기 전 확인

이 폴더(`docs/spark-test/`)는 만든 직후에는 **커밋되지 않았습니다.** Spark에서 클론하려면 먼저 커밋하고 푸시해야 합니다.
푸시되기 전에 클론하면 이 파일들이 없습니다.

## 참고: 별도로 남은 항목

- 게이트 `variant-02`(질문의 코드 끝 마침표 `5.NF.A.1.`를 모델이 복사해 코드를 못 찾음): Understand 코드에서 끝 문장부호를 떼는 수정에 owner 결정이 필요합니다. 이 시험과는 별개입니다.
- 51개 게이트와 C1은 Neo4j와 임베딩이 필요해 Spark 새 클론에서는 돌리지 않습니다. 후보가 통과한 뒤 Mac에서 돌립니다.
- V6(동시 요청 시간)은 아직 하지 않았습니다.
