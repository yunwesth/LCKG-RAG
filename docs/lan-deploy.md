# 다른 컴퓨터에서 NVAI를 LAN으로 열기

작성 2026-12-07. 목표: 새 컴퓨터(서버)에 클론해서 전체 시스템(KG 경로 + 학생 경로 + 채팅 화면)을 띄우고,
같은 LAN의 다른 컴퓨터 브라우저에서 `http://<서버 IP>:3000`으로 쓰기.

Spark에서 모델만 시험하는 문서는 따로 있습니다: `docs/spark-test/README.md`. 모델 서버를 vLLM으로 바꾸는 방법: `docs/vllm-setup.md`.

## 0. 구성

```
브라우저(LAN) ──http──> Open WebUI :3000 (Docker) ──> NVAI 서버 :8000 (scripts.serve, 호스트에서 실행)
                                                        ├─> Neo4j :7688   (Docker, 이 컴퓨터 안에서만)
                                                        ├─> Postgres :5433 (Docker, 학생 합성 데이터, 이 컴퓨터 안에서만)
                                                        └─> 모델: Ollama :11434 (기본) 또는 vLLM
```

LAN에 열리는 것은 **Open WebUI 3000 하나**입니다 (Linux에서는 8000도 열릴 수 있음, 아래 5번). Neo4j와 Postgres는 이 컴퓨터 밖으로 나가지 않습니다.

## 1. git에 있는 것 / 없는 것

| 필요한 것 | git | 어떻게 얻나 |
|---|---|---|
| 코드, `docker-compose.yml`, 로고·CSS(`branding/`), `.env.example` | 있음 (`master`) | `git clone` |
| 학생 합성 DB의 스키마·생성기·검사·읽기 전용 role (`demo-synthetic-database/`의 파일 6개) | 있음 | 클론 후 생성 (2번) |
| Neo4j 그래프 (덤프 2.9 GB) | **없음** (공개 리포, GitHub 100 MB 제한) | `scp`로 복사 (3번) |
| `.env` (비밀번호, API 키) | **없음** (비밀) | `.env.example`을 복사해 새로 채움 (4번) |
| Open WebUI 계정과 설정 | **없음** (Docker 볼륨) | 새로 만들거나 백업 복원 (6번) |
| Ollama 모델 | **없음** | `ollama pull` (1번) |

## 1. 설치 (서버에서)

```bash
git clone https://github.com/yunwesth/LCKG-RAG.git LearningCommonsRAG && cd LearningCommonsRAG
make setup                  # .venv(python3.12) + 모든 의존성, .env 생성
make test                   # 통과해야 다음으로
# Ollama가 없으면 설치한 뒤:
ollama pull qwen3:14b
ollama pull qwen3-embedding:0.6b
```

Docker가 필요합니다. 모델을 vLLM으로 쓸 거면 Ollama의 `qwen3:14b`는 건너뛰어도 되지만, 임베딩 모델(`qwen3-embedding:0.6b`)은 Ollama에 있어야 합니다.

## 2. 학생 합성 DB

개인정보 없는 합성 데이터입니다. 같은 seed(2027)면 항상 같은 데이터가 나옵니다. 비밀번호 두 개는 임의로 정하고, **특수문자는 쓰지 마세요** (`.env`를 source할 때 잘립니다).

```bash
cd demo-synthetic-database
docker run -d --name nvsyn-postgres -e POSTGRES_PASSWORD=<관리자 비밀번호> -e POSTGRES_DB=nv_live_synthetic \
  -p 127.0.0.1:5433:5432 postgres:15.6
sleep 8
python3 generator/generate.py -o /tmp/fill.sql
P="docker exec -i nvsyn-postgres psql -X -q -v ON_ERROR_STOP=1 -U postgres -d nv_live_synthetic"
$P < schema/001_schema.sql
$P < schema/002_reference_rows.sql
$P -v app_pw=<읽기 전용 비밀번호> < stack/roles.sql
$P < /tmp/fill.sql
$P -At < checks/shape_checks.sql | awk '{print $NF}' | sort | uniq -c    # 위반 수가 모두 0
cd ..
```

git에는 이 절차에 필요한 파일만 올라가 있습니다 (스키마, 생성기, 검사, `stack/roles.sql`). 폴더의 나머지(README, 대시보드용 `stack/`)는 올리지 않았습니다.
비밀번호가 명령줄에 남습니다 (셸 기록, `ps`, `docker inspect`). 합성 데이터라 괜찮지만, 신경 쓰이면 `--env-file`을 쓰거나 이 터미널에서 `unset HISTFILE` 후 실행하세요.

## 3. Neo4j 그래프

덤프는 Mac의 `~/lcrag-dump/neo4j.dump` (2026-11-21, 2.9 GB)에 있습니다. SHA-256은 `b506afd605b4b5634b962774a0732b799a1fdb2f2e770b76a65ecf46bb848aed`입니다.

```bash
# Mac에서
scp ~/lcrag-dump/neo4j.dump <서버>:~/lcrag-dump/neo4j.dump
# 서버에서
mkdir -p ~/lcrag-dump && sha256sum ~/lcrag-dump/neo4j.dump      # 위 값과 같아야 함 (macOS는 shasum -a 256)
```

복원 (`.env`에 `NEO4J_ADMIN_PASSWORD`를 먼저 정해 두세요. 덤프에는 사용자 정보가 없으므로 새 비밀번호가 쓰입니다):

```bash
docker compose up -d neo4j && sleep 20 && docker compose stop neo4j      # 데이터 폴더를 한 번 만들기
docker run --rm -v "$PWD/neo4j/data":/data -v ~/lcrag-dump:/dump neo4j:5-community \
  neo4j-admin database load neo4j --from-path=/dump --overwrite-destination=true
docker compose up -d neo4j
set -a; . ./.env; set +a
.venv/bin/python -m scripts.ingest --validate-only        # 2026-11-21 기준 315,434 노드, 551,058 관계, VALIDATION PASS
.venv/bin/python -m scripts.ingest --indexes-only         # 덤프에 없는 jurisdiction 인덱스 (12-02에 추가됨)
```

## 4. `.env`

`make setup`이 `.env`를 만들어 둡니다. 아래 값을 채우세요 (나머지는 기본값 그대로).

```
NEO4J_ADMIN_PASSWORD=<새 비밀번호>        # NEO4J_PASSWORD 도 같은 값으로 (특수문자 없이)
OLLAMA_THINK=false                        # 비워 두면 qwen3가 추론을 켜서 120초 제한에 걸립니다

STUDENT_DB_ENABLED=true
STUDENT_PG_DATABASE=nv_live_synthetic
STUDENT_PG_USER=app_reader
STUDENT_PG_PASSWORD=<2번의 읽기 전용 비밀번호>

ORCH_API_KEY=<openssl rand -hex 24 의 결과>
ORCH_MODEL_ID=NVAI
ORCH_CHARTS=true                          # 원 그래프. 기본은 꺼짐
# Linux 서버만: 컨테이너가 호스트의 8000에 닿으려면 127.0.0.1로는 안 됩니다 (5번 참고).
# ORCH_HOST=0.0.0.0                       # 이 값이면 ORCH_API_KEY가 없을 때 서버가 시작을 거부합니다
```

**`WEBUI_BIND`는 아직 넣지 마세요.** 채팅 화면을 LAN에 여는 것은 첫 계정을 만든 뒤(7번)입니다.

모델을 vLLM으로 바꾸려면 `docs/vllm-setup.md`의 `.env` 블록을 더합니다 (현재 Spark 모델은 품질 검사 미통과, `docs/spark-test/README.md`).

## 5. 시작

```bash
set -a; . ./.env; set +a
.venv/bin/python -m scripts.healthcheck                       # Neo4j, Ollama(또는 vLLM) PASS
OLLAMA_THINK=false .venv/bin/python -m scripts.serve &        # NVAI 서버 :8000 (별도 터미널/tmux 권장)
curl -s localhost:8000/readyz                                  # ready
docker compose --profile ui up -d open-webui                   # 채팅 화면 :3000
```

- 위 `serve`는 터미널을 닫으면 죽습니다. 오래 켜 둘 거면 `tmux`나 systemd 서비스로 돌리세요 (이 문서는 만들지 않았습니다).
- **Linux:** 컨테이너(Open WebUI)가 호스트의 `host.docker.internal:8000`에 닿으려면 서버가 `127.0.0.1`이 아니라 `0.0.0.0`(또는 docker 브리지 주소)에 열려야 합니다. 그래서 `.env`에 `ORCH_HOST=0.0.0.0`을 넣으면 8000도 LAN에 열립니다. API 키는 `/v1/*`만 막고, `/healthz`, `/readyz`, `/docs`는 키 없이 열립니다. 8000은 호스트 프로세스라 `ufw`/`iptables`가 적용되니 이 컴퓨터와 docker 브리지에서만 허용하세요. (`ORCH_HOST`를 브리지 주소, 예 `172.17.0.1`로 두면 0.0.0.0이 필요 없습니다. compose가 만든 네트워크에서 `host-gateway`가 어느 브리지인지는 확인하지 못했습니다.) 반대로 Docker가 공개한 포트(3000)는 `ufw`를 우회합니다(`DOCKER-USER` 체인). 3000은 원래 열려는 포트지만, `ufw`로 특정 컴퓨터만 허용하려는 계획은 먹히지 않습니다.
- **Mac/Windows(Docker Desktop):** `ORCH_HOST=127.0.0.1`(기본)로도 컨테이너가 닿습니다 (확인된 것은 Mac 쪽만). 이 경우 8000은 LAN에 열리지 않습니다.

## 6. Open WebUI 첫 설정 (아직 이 컴퓨터에서만 열린 상태로)

설정(관리자 계정, 모델 연결, 제목·태그 생성 끄기)은 Docker 볼륨에 저장되고, 새 서버에는 없습니다. **이 단계는 `WEBUI_BIND`가 없는 상태로** 하세요. LAN에 먼저 열면 같은 망의 누군가가 첫 계정(= 관리자)을 먼저 만들 수 있습니다. 다른 컴퓨터에서 하려면 터널을 씁니다: `ssh -L 3000:127.0.0.1:3000 <서버>` 후 `http://localhost:3000`.

- compose의 환경변수가 처음 시작할 때 연결 주소·API 키·모델 이름(NVAI)·기본 질문 3개·도우미 끄기를 넣어 줍니다.
- **관리자 계정은 확인하지 못했습니다.** compose가 `ENABLE_SIGNUP=false`라서 새 볼륨에서 첫 계정을 만들 수 있는지 시험한 적이 없습니다. 로그인 화면에 가입이 없으면 둘 중 하나를 쓰세요.
  - (a) Mac의 볼륨 백업 `~/LearningCommonsRAG-backups/open-webui-volume-2026-12-05.tgz`를 서버 볼륨에 풀기. 계정과 설정이 그대로 오지만 이 파일은 **비밀**입니다: 비밀번호 해시, 대화 기록, **예전 `ORCH_API_KEY`가 평문으로** 들어 있습니다. `scp`나 `ssh`로만 옮기고 공유 폴더나 GitHub에 두지 마세요. 복원한 뒤 `ORCH_API_KEY`를 새로 만들어 `.env`와 Admin Settings > Connections에 다시 넣으세요.
  - (b) 처음 한 번만 compose의 `ENABLE_SIGNUP`을 `"true"`로 바꿔 계정을 만든 뒤 `"false"`로 되돌리기 (이 컴퓨터에서만 열린 상태에서).
  - Open WebUI v0.13.4에 첫 관리자만 가입을 허용하는 설정(`ENABLE_INITIAL_ADMIN_SIGNUP`)이 있는지는 확인하지 못했습니다.
- 키를 바꾼 뒤에는 Open WebUI의 Admin Settings > Connections에도 `ORCH_API_KEY`를 붙여 넣어야 합니다 (볼륨에 저장된 값이 환경변수보다 우선).

## 7. LAN에 열기와 확인

첫 계정을 만든 뒤에 `.env`에 `WEBUI_BIND=0.0.0.0`을 추가(또는 `.env.example`의 주석을 풀기)하고 채팅 화면만 다시 만듭니다:

```bash
docker compose --profile ui up -d open-webui          # 포트 설정이 바뀌어 컨테이너가 다시 만들어짐 (볼륨은 그대로)
docker ps --format '{{.Names}}\t{{.Ports}}'            # open-webui 는 0.0.0.0:3000, neo4j 와 postgres 는 127.0.0.1 로만
# 다른 컴퓨터에서
curl -sI http://<서버 IP>:3000 | head -1              # HTTP/1.1 200 (또는 302)
```

브라우저에서 `http://<서버 IP>:3000` → 로그인 → "How is Algebra 1 (3) with Smith0010 doing?" 같은 질문을 해 봅니다.

## 8. 보안 메모 (LAN에 열기 전에)

- 로그인과 대화가 **평문 http**로 LAN을 지나갑니다. 신뢰하는 망, 합성 데이터만일 때만 쓰세요. 진짜 학생 데이터 전에는 HTTPS(역방향 프록시)와 접근 제어가 필요합니다 (`CLAUDE.md`의 "Before real student data").
- `ORCH_API_KEY` 없이 `ORCH_HOST`를 loopback이 아닌 값으로 두면 서버가 시작을 거부합니다.
- `WEBUI_BIND`를 비워 두면 채팅 화면은 이 컴퓨터에서만 열립니다 (`tests/test_compose_binds.py`가 기본값, 모든 compose 파일의 포트, `.env.example`의 주석 처리를 지킵니다).
- Neo4j는 읽기 전용 사용자가 없어 읽기 전용을 코드에서 강제합니다. 그래서 Neo4j 포트는 설정으로도 LAN에 열 수 없게 해 두었습니다.
