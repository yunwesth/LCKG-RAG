# NVAI 브랜딩 플랜

상태: 소유자와 질문으로 정한 초안 (2026-12-05). 오늘 안에 끝내는 것이 목표입니다.
데모 준비(답변 문장 다듬기, 정확성 올리기, 부스 운영)는 별도 플랜에서 다룹니다. 이 문서는 브랜딩만 다룹니다.

## 0. 진행 상황 (2026-12-05)
- 단계 0 완료: Open WebUI 0.13.4를 digest까지 고정(`docker-compose.yml`), 볼륨 백업 `~/LearningCommonsRAG-backups/open-webui-volume-2026-12-05.tgz`(1.0 GB, 저장소 밖), 질문 하나 답변 확인.
- 단계 1 완료: 소유자 로고 `branding/assets/source/NVAILogo.svg`(navy `#103579` 마크 + gold `#CDAA54`, 글자 `#091631`). 변형 SVG 3개(`branding/assets/svg/`: 원본 복사본, 다크용(navy→흰색, gold 유지), 흰 둥근 타일 위 마크만)에서 `sh branding/assets/build.sh`가 `branding/assets/out/`에 파비콘(32/96/512, ico, svg), apple-touch-icon, 매니페스트 아이콘, splash(라이트/다크), logo.png, 모델 아바타 `nvai-avatar.png`(256)를 만듭니다(Chrome headless만 사용). 10개 파일을 `/app/build/static/`에 읽기 전용 마운트, 서빙 파일과 해시 일치 확인. 로그인 화면 왼쪽 위 마크 교체 확인(`branding/screenshots/after-step1-login.png`). 아바타는 관리자 화면에서 올림(소유자).
- 단계 2 일부 완료: `WEBUI_NAME`, `DEFAULT_MODELS`, `DEFAULT_PROMPT_SUGGESTIONS`, `custom.css`(`branding/assets/custom.css`) 적용. 로그인 화면 "Sign in to NVAI (Open WebUI)" 확인. 남은 것: 로고·파비콘 마운트, 모델 아바타·설명, `lcrag` 모델 숨김(관리자 화면, 소유자 로그인 필요), 로그인 후 화면 라이트/다크 캡처.
  - 알아낸 것: 시작할 때 Open WebUI가 `/app/backend/open_webui/static`을 지우고 `/app/build/static`에서 다시 복사합니다. 그래서 파일은 **`/app/build/static/`** 쪽에 읽기 전용으로 마운트합니다.
  - 알아낸 것: 기본 모델·추천 질문은 DB 값이 환경 변수를 이깁니다. DB에 `null`로 저장돼 있어서 소유자 승인 후 두 줄(`ui.default_models`, `ui.prompt_suggestions`)을 지웠고, 재시작 때 compose 값으로 다시 채워졌습니다.
  - 라이선스(v0.13.4 LICENSE 4조): 30일 동안 사용자 50명 이하면 브랜딩 변경 허용. 저작권 표시는 남겨야 함. 부스 한 대라 조건 안.
- 결정(소유자): 색상 제안값 사용, 탭 제목 " (Open WebUI)" 수용, 4절 문구 그대로. 단 선수 학습 버튼은 주를 묻지 않도록 "... before 8.EE.C.8 in Multi-State?"로 변경(안내 문구 예시도 같게).
- 단계 3 완료: 안내 문구 예시를 추천 질문과 같게 맞춤(`Jane0241 Doe0241`, `in Multi-State`). 화면에 보이는 "lcrag"는 없음(로거 이름, `.env`가 덮어쓰는 코드 기본값, 평가용 meta 키만 남음, 그대로 둠). "Who are you?", "hi" 실제 확인.
- 단계 4: 검토표 `branding/fixed-texts-review.md` 작성, 소유자 검토 대기. `unsupported()` 문구가 틀린 안내(선수 학습만 지원한다고 함)인 것을 발견(A1).
- 추천 질문 실제 확인: 반 요약·학생·선수 학습(Multi-State) 답변 정상. reteach는 첫 시도 거절(숫자 검사), 재시도 답변 → 데모 준비 플랜의 정확성 항목.

## 1. 확정된 결정 (소유자, 2026-12-05)

| # | 항목 | 결정 |
|---|------|------|
| B1 | 범위 | Open WebUI 화면, 답변 말투, 이름·소개 문구. 포스터·배너·영상 인트로 같은 부스 자료는 이번 범위에서 뺍니다 |
| B2 | 이름 | **NVAI**만 씁니다. 풀네임이나 슬로건은 쓰지 않습니다. 자기소개는 지금처럼 "NVAI, built by the NVRHS AI Team"입니다 |
| B3 | 말투 | **동료 교사처럼**: 친근하지만 군더더기는 없게 씁니다. 숫자와 근거를 먼저 말하고, 다음에 할 일은 짧게 제안합니다 |
| B4 | 색상 | **Navy + Vegas gold** (Old Tappan Golden Knights 색). 기본은 navy, 강조에만 gold를 씁니다 |
| B5 | 로고 | **소유자가 로고 파일을 직접 줍니다** (2026-12-05 변경; 처음에는 새 글자 로고를 만들기로 했음). 받는 형식: SVG가 가장 좋고, 없으면 투명 배경 PNG 1024px 이상. 이 파일로 파비콘과 모델 아바타를 만듭니다 |
| B6 | UI 수정 깊이 | **설정만** 바꿉니다: 환경 변수, 관리자 설정, 파일 마운트. Open WebUI 소스는 고치지 않습니다. 그래서 탭 제목에 붙는 " (Open WebUI)"는 그대로 남습니다 |
| B7 | 첫 화면 | 추천 질문 버튼 4개를 둡니다: 반 요약, 학생 진도, 다시 가르칠 내용, 선수 학습 |
| B8 | 언어 | 화면에 보이는 문구는 모두 영어입니다(사용자는 영어 사용자, 메모리 `end-users-english`) |

색상 출처: Old Tappan은 navy blue + Vegas gold입니다(학교 athletics 페이지, Wikipedia). 참고로 Demarest는 royal blue + 흰색입니다.

## 2. 색상 팔레트 (제안: 단계 1에서 확정)

공식 색상 코드가 공개되어 있지 않아서 아래 값은 제안입니다. 학교에서 쓰는 정확한 코드를 받으면 그 값으로 바꿉니다.

| 역할 | 이름 | 값(제안) | 쓰는 곳 |
|------|------|----------|---------|
| Primary | Navy | `#103579` (로고 색, 2026-12-05 확정) | 로고 글자, 헤더, 사용자 말풍선, 주요 버튼 |
| Accent | Vegas gold | `#CDAA54` (로고 색, 2026-12-05 확정) | 로고 강조점, 다크 모드의 링크·포커스 테두리·보내기 버튼 (넓은 면적에는 쓰지 않음; 라이트 모드 포커스 테두리는 대비 2.05:1이라 navy) |
| Surface | Off-white | `#F7F6F1` | 라이트 모드 배경 |
| Text | Ink | `#1B1B1F` | 본문 글자 |

- 대비 기준(WCAG AA)을 지킵니다. gold는 흰 배경 위의 글자색으로 쓰지 않습니다(대비 부족). navy 배경 위에서는 gold 글자를 써도 됩니다.
- 다크 모드도 확인합니다. navy 배경에서 gold는 강조 요소에만 씁니다.

## 3. 작업 단계

각 단계 끝에 "확인" 항목이 있습니다. 확인을 통과해야 다음 단계로 갑니다.

### 단계 0. 준비 (15분)
- Docker Desktop, Ollama, `scripts.serve`, Open WebUI를 켭니다. 2026-12-05 현재 Docker 데몬이 꺼져 있습니다.
- **Open WebUI 이미지를 지금 돌고 있는 버전으로 고정합니다.** `docker-compose.yml`이 `:main`을 쓰고 있어서, 업데이트되면 로고 경로나 CSS 선택자가 바뀔 수 있습니다. 기록상 버전은 0.13.4이고, 실제 버전은 컨테이너 안에서 확인합니다.
- Open WebUI 볼륨을 백업합니다(`open-webui`, 관리자 계정과 설정이 들어 있음). 설정을 잘못 바꿨을 때 되돌리기 위해서입니다.
- 지금 화면을 캡처해 둡니다(전후 비교용).
- 확인: 버전이 고정됨, 백업 파일이 있음, 질문 하나에 답이 나옴.

### 단계 1. 받은 로고로 파비콘·아바타 만들기 (30분)
- 소유자가 준 원본을 `branding/assets/source/`에 그대로 보관합니다.
  - 원본: SVG가 가장 좋음. 없으면 투명 배경 PNG, 긴 변 1024px 이상.
  - 있으면 같이: 정사각형 아이콘 버전(파비콘·아바타용), 어두운 배경용 버전(흰색/밝은 색).
- 원본에서 만드는 파일(`branding/assets/`): `favicon.png` (32/96px), `favicon.ico`, `favicon.svg`, `apple-touch-icon.png` (180px), `logo.png`, `splash.png`, 모델 아바타 `nvai-avatar.png` (256px).
- 정사각형 버전이 없으면 로고에서 잘라 쓰거나 navy 정사각형 위에 올린 시안을 만들어 소유자가 고르게 합니다.
- 확인: 32px에서도 알아볼 수 있음. 라이트/다크 배경 둘 다에서 보임.

### 단계 2. Open WebUI 화면 브랜딩 (1시간)
설정만 사용합니다(B6). 바꾸는 곳은 세 군데입니다.

1. **환경 변수** (`docker-compose.yml`의 open-webui 항목)
   - `WEBUI_NAME: "NVAI"`: 화면 이름. 탭 제목에는 " (Open WebUI)"가 붙습니다.
   - `DEFAULT_MODELS: "NVAI"`: 새 채팅이 NVAI 모델로 시작하게 합니다. 지금은 예전 채팅이 `lcrag`를 가리키고 있습니다.
   - `DEFAULT_PROMPT_SUGGESTIONS`: 추천 질문 4개(아래 4절).
   - 주의: 이 값들 상당수는 처음 시작할 때 Open WebUI DB에 저장되고, 그 뒤로는 환경 변수가 무시됩니다(API 키 때 겪은 문제와 같음). 그래서 **관리자 설정 화면에서도 똑같이 바꿉니다**. 어느 값이 이렇게 동작하는지는 고정한 버전의 문서에서 확인합니다.
2. **파일 마운트** (로고, 파비콘, `custom.css`)
   - 단계 1의 파일을 컨테이너의 static 경로에 읽기 전용으로 마운트합니다. 정확한 경로는 고정한 버전의 이미지 안에서 `find`로 확인한 뒤에 정합니다(버전마다 다름).
   - `custom.css`: navy/gold 색, 사용자 말풍선 색, 버튼 색, 포커스 테두리만 바꿉니다. 레이아웃은 건드리지 않습니다. 선택자가 깨질 위험을 줄이기 위해 규칙은 20줄 안팎으로 둡니다.
3. **관리자 설정 > 모델(NVAI)**
   - 표시 이름 `NVAI`, 아바타 `nvai-avatar.png`, 설명 한 줄(아래 4절), 추천 질문(모델별 설정을 쓰면 이쪽에 넣음).
   - 예전 `lcrag` 모델 항목은 숨깁니다.
- 라이선스 메모: Open WebUI 라이선스는 사용자 50명 이하 배포에서 브랜딩 변경을 허용합니다(기록상 0.13.4 기준). 부스는 한 대의 로컬 컴퓨터라 조건 안에 듭니다. 고정한 버전의 LICENSE를 다시 확인하고 결과를 이 문서에 적습니다.
- 확인: 로그인 화면, 첫 화면, 채팅 화면, 탭 아이콘을 캡처해서 Open WebUI 로고나 이름이 어디에 남았는지 목록으로 적습니다(" (Open WebUI)" 탭 제목은 예상된 예외). 라이트/다크 둘 다 확인합니다.

### 단계 3. 이름·소개 문구 정리 (30분)
코드가 쓰는 고정 문구입니다. 모델은 이 문구를 바꾸지 못합니다.
- 자기소개는 이미 완료(`orchestrator/chat.py`, 설정 `ORCH_ASSISTANT_NAME`, `ORCH_ASSISTANT_MAKER`). 바꾸지 않습니다.
- 안내 문구 `orchestrator/messages.py` `guidance()`: B3 말투에 맞게 한 번 다듬습니다. 예시 질문은 4절의 추천 질문과 똑같게 맞춥니다.
- 사용자 화면에 남은 "lcrag" 표기를 찾아 정리합니다: `evals/client.py`, `ChatRequest.model` 기본값 등. 단, API meta 키 `lcrag`는 평가가 읽으므로 그대로 둡니다(내부용, 화면에 안 보임).
- 확인: `make test`, `ruff`. "Who are you?"와 "hi"를 실제로 물어 문구를 확인합니다.

### 단계 4. 답변 말투 (1시간)
말투는 두 종류로 나뉘고, 바꿀 때의 위험이 다릅니다.

| 종류 | 위치 | 바꿀 때 위험 | 이번에 할 일 |
|------|------|--------------|--------------|
| 코드가 쓰는 고정 문구 | `orchestrator/messages.py`, `orchestrator/student/` 의 메모·거절·되묻기 문구 | 낮음. 단위 테스트로 확인 | B3 말투로 다듬기 |
| 모델에게 주는 프롬프트 | `orchestrator/synthesize.py`, `orchestrator/student/synthesize.py`, `orchestrator/chat.py`, `orchestrator/followup.py` 의 `SYSTEM` | **높음.** 숫자 검사(C3)와 51개 평가 게이트 결과가 바뀔 수 있음 | 이미 "helpful colleague"라서 B3에 가깝습니다. **이번에는 바꾸지 않고** 필요하면 데모 준비 플랜에서 C3와 게이트를 다시 돌리며 함께 바꿉니다 |

- 할 일: 고정 문구 전체를 표로 뽑아(문구, 언제 나오는지, 새 문구) 소유자가 한 번에 검토하게 합니다. 승인된 것만 바꿉니다.
- 말투 규칙(B3)을 이 문서 5절에 적어 두고, 이후 새 문구는 이 규칙을 따릅니다.
- 확인: `make test`, `ruff`. 되묻기("어느 반인가요?"), 찾지 못함, 거절 문구를 실제로 한 번씩 띄워 봅니다.

### 단계 5. 마무리 (30분)
- 전후 캡처를 나란히 놓은 확인 페이지를 만듭니다(선택).
- `.env.example`, `docker-compose.yml` 주석, `CLAUDE.md` 진행 기록, `docs/progress.md`를 갱신합니다.
- 코드 변경이 있으면 `ecc:python-reviewer`로 리뷰합니다. 커밋은 소유자가 말할 때 합니다.

## 4. 화면 문구 초안 (영어, 소유자 검토용)

**모델 설명** (소유자가 관리자 화면에 입력, 2026-12-05 확정. "Numbers into Value"는 NV를 풀어 쓴 표현)
> NVAI is a teaching assistant built by the NVRHS AI Team to turn Numbers into Value. It reads class and student results standard by standard, suggests what to reteach, and traces the prerequisites behind each standard. It answers only from records it can check, lists its sources, and says so when it does not know.

모델 아바타는 따로 올리지 않았습니다: 그림이 없으면 Open WebUI가 `/static/favicon.png`를 쓰고, 그 파일이 NVAI 마크입니다. `lcrag` 모델은 서버가 더 이상 알려 주지 않아 목록에 없습니다. NVAI는 "Private"(관리자만 보임)라서 선생님용 계정을 따로 만들면 Public으로 바꿔야 합니다.

**추천 질문 3개** (2026-12-05 소유자: Open WebUI가 4개 중 3개를 무작위로 보여 주므로 "What to reteach"를 빼고 3개로 고정. reteach는 숫자 검사에 가끔 걸림)
| 버튼 제목 | 실제 질문 |
|-----------|-----------|
| Class summary | How is Algebra 1 (3) with Smith0010 doing? |
| One student | How is Jane0241 Doe0241 doing? |
| Prerequisites | What should students know before 8.EE.C.8? |

## 5. 말투 규칙 (B3: 동료 교사처럼)
1. 숫자와 근거를 먼저 말합니다. 칭찬이나 인사로 시작하지 않습니다.
2. 짧은 문장을 씁니다. 한 문장에 한 가지만 말합니다.
3. 선생님을 판단하지 않습니다. "you should"보다 "you could"를 씁니다.
4. 다음에 할 수 있는 일을 한 문장으로 제안합니다(예: 다음에 물어볼 질문).
5. 모르면 모른다고 말하고, 대신 무엇을 물으면 되는지 알려 줍니다.
6. 이모지, 느낌표, 과장된 말("amazing", "great job")은 쓰지 않습니다.
7. 학생 이름은 꼭 필요할 때만 쓰고, 학생에 대한 평가 대신 데이터에 대해 말합니다.

## 6. 범위 밖 (이번 플랜에서 하지 않음)
- 부스 자료(포스터, 배너, 안내지, QR), 영상 인트로·아웃트로
- Open WebUI 소스 수정(" (Open WebUI)" 표기 제거 포함)
- 모델 프롬프트 말투 변경(데모 준비 플랜에서 C3·게이트와 함께)
- 답변 정확성 개선, 데모 질문 확정(D2), 부스 운영

## 7. 위험과 대응
| 위험 | 대응 |
|------|------|
| `:main` 이미지가 업데이트되어 경로·선택자가 바뀜 | 단계 0에서 버전 고정 |
| 환경 변수를 바꿨는데 화면이 그대로임(DB에 저장된 값이 이김) | 관리자 설정에서도 똑같이 바꿈. 단계 2 확인에서 캡처로 검증 |
| 설정을 잘못 바꿔 관리자 계정·연결이 꼬임 | 단계 0의 볼륨 백업으로 복원 |
| gold 글자가 흰 배경에서 안 읽힘 | gold는 강조 요소에만 씀. 대비 검사 |
| 고정 문구 변경이 테스트를 깨뜨림 | 문구 테스트를 함께 갱신. 모델 프롬프트는 건드리지 않음 |
| 학교 상표 문제 | 학교 로고 사용 안 함(B5). 색상만 참고 |

## 8. 소유자에게 남은 질문
1. 2절의 색상 코드 제안을 그대로 쓸까요, 학교에서 쓰는 정확한 코드를 받아 올까요?
2. 탭 제목의 " (Open WebUI)"가 남는 것을 받아들일까요? (B6 그대로면 남습니다)
3. 4절의 추천 질문과 모델 설명 문구가 괜찮을까요?

출처: [NV Old Tappan athletics](https://nvot.nvnet.org/o/nvot/page/athletics-home), [Wikipedia: NVRHS at Old Tappan](https://en.wikipedia.org/wiki/Northern_Valley_Regional_High_School_at_Old_Tappan), [Wikipedia: NVRHS at Demarest](https://en.wikipedia.org/wiki/Northern_Valley_Regional_High_School_at_Demarest)
