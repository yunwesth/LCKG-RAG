# Concerns from POC reports 1-4 and the plan to fix them

[English](#english) · [한국어](#한국어)

Sources: [POC 1](POC1-result.md) (A1), [POC 2](POC2-result.md) (A2+A3), [POC 3](POC3-result.md) (A4+A5),
[POC 4](POC4-result.md) (A6). Checklist: [student-analytics-poc.md](student-analytics-poc.md).
상태: **결정됨** (2026-12-04): 오너가 D1-D4를 추천대로 승인; 체크리스트에 기록. 1.1은 반영함; 나머지는 C2 설계, C3, 4단계에서 구현.
Status: **decided** (2026-12-04): the owner accepted D1-D4 as recommended; recorded in the checklist. Fix 1.1 is applied; the rest is built in the C2 design, C3 and step 4.

---

## English

### Summary
All A POCs passed: the numbers are right (every stored mastery value was recomputed from the raw answers with
0 differences). The concerns are about **how answers present the numbers**, **how lookups behave at the edges**,
and a few **settings and tests** for the real build. One concern is an error in the plan itself.

Main idea of the fix: the warnings an answer must carry (cumulative, evidence count, earlier code, no data) are
**written by code into the evidence**, the same way the existing "aligned standard" note is, so the model cannot
leave them out. Verify then checks that every number in the answer appears in the evidence.

### 1. Error in the plan (fix now, docs only)
| # | From | Concern | Fix |
|---|---|---|---|
| 1.1 | POC 2 | The plan says "122 of 248 section rows share a name". Wrong: 122 is the number of distinct names, and **all 248 rows** share their name with another class. | Correct the "Data facts" row in the checklist (EN + KO). |

### 2. What the answer must say (code-written notes; C2 design, tested in C3)
| # | From | Concern | Fix |
|---|---|---|---|
| 2.1 | POC 3 | Snapshots are cumulative, so a score can go **down** (0.857 -> 0.667). Read as "this period" it misleads. | Every trend row carries the snapshot name and date; a fixed note says "cumulative since the first school day". |
| 2.2 | POC 3 | `Current` often equals `MP2` when nothing new was assessed. Reads like "no progress". | If no assessment on that standard is dated after the MP2 snapshot, add "nothing new assessed since 2027-01-29". |
| 2.3 | POC 4 | Weak evidence: S.ID.B.6 is the weakest standard but rests on **one** question. | Each standard row carries "based on N questions"; fewer than 3 adds a fixed "little evidence" note. |
| 2.4 | POC 4 | Partial credit is common on point-scored questions; "% fully right" alone looks harsh. | Show full and partial side by side ("16 full, 8 partial of 24"). |
| 2.5 | POC 4 | Questions have **no text** (all placeholders), so the reteach answer cannot say what a question asks. | Reteach content comes from the standard's description in `mastery.standards` (present, e.g. S.ID.B.6 "Represent data on two quantitative variables..."); questions are named only by test and number. |
| 2.6 | POC 2, 4 | One skill under two codes: `A.REI.3` and `A.REI.B.3`. The data marks it: A.REI.3's description ends with "(earlier code)". | Keep both rows and numbers; add a note "A.REI.3 is the earlier code of A.REI.B.3" when both appear (found from the description, no KG). Real merging stays in B1, after the demo. |
| 2.7 | POC 2 | 18 of 248 sections have no mastery: 14 are Studio Art / Concert Band (no assessments), 4 are co-teacher rows (fixed by the mapping). | An empty class gets a fixed reply "no assessments are recorded for this class", never an empty table. |
| 2.8 | POC 2-4 | Scores are fractions (0.7826); the model may round them differently. | Code formats every number once (e.g. `78.3%`) and the model must copy it (already in C3). |

### 3. Lookup behaviour (step 4 build)
| # | From | Concern | Fix |
|---|---|---|---|
| 3.1 | POC 3 | A very broad name (`Jane`, 960 matches) lists 5 random students as candidates. | More than 5 matches: "N students match; please give the full name or id" instead of a list. |
| 3.2 | POC 3 | No "did you mean" for misspellings (safe but strict). | Keep for the demo; the demo script uses correct names. Later option, not now. |
| 3.3 | POC 2 | Every name-only section question triggers "which one?" (all names repeat). | Already in the plan: demo questions name the teacher, plus one deliberate "which one?" moment. |
| 3.4 | POC 2 | The co-taught mapping parses the `:T<teacher>` suffix of `source_id`, a format of the synthetic generator that real nv-live may not share. | Keep it in one query behind the student-data Protocol and note it as a demo assumption; fallback rule if the format is missing: treat the row as its own class. |

### 4. Settings and safety (step 4 build)
| # | From | Concern | Fix |
|---|---|---|---|
| 4.1 | POC 1 | `app_reader` uses the `run.sh` default password. | Connection settings and password in `.env` (git-ignored); `.env.example` lists the names only. |
| 4.2 | POC 1 | Read-only is enforced by the database, but nothing limits query time or size. | Per connection: `default_transaction_read_only = on`, `statement_timeout` (e.g. 5 s) and a row cap, both from `.env`. |
| 4.3 | POC 1 | `psycopg` is only in a scratch venv. | Add `psycopg[binary]` to `pyproject.toml` (decided). |

### 5. Paths the data cannot test (step 4 unit tests with fakes)
| # | From | Concern | Fix |
|---|---|---|---|
| 5.1 | POC 3 | No two students share a full name. | Unit test with a fake student list holding a duplicate name -> "which one?". |
| 5.2 | POC 4 | No `(no credit)` value exists in the data. | Unit test for the answer reader with `(no credit)` and unknown values. |

### Owner decisions (decided 2026-12-04, as recommended)
| # | Question | Decision |
|---|---|---|
| D1 | Mastery bands for "weak". POC 2 used "below 0.8" only as an illustration. | Three bands: mastered at or above 0.8, near 0.6 to 0.8, not yet below 0.6. Weakest-first order does not depend on this; only the labels do. |
| D2 | Broad-name cut-off (3.1). | More than 5 matches -> ask for the full name or id. |
| D3 | Two codes for one skill (2.6). | Note only for the demo; merge in B1 later. |
| D4 | Little-evidence threshold (2.3). | Fewer than 3 questions. |

### Order
1. **Now (docs):** fix 1.1 in the checklist; link this file from it.
2. **C2 design draft:** a "notes written by code" part covering 2.1-2.8, plus the lookup rules 3.1-3.4 and the
   settings 4.1-4.2.
3. **C3 (scratch prompt test):** feed the model evidence that contains these notes and formatted numbers; pass if
   every note survives and every number is copied unchanged in 10 runs.
4. **Step 4 (build):** lookup rules, settings, `pyproject.toml`, and the unit tests 5.1-5.2.
5. **D2 (demo script):** include S.ID.B.6 (shows the little-evidence note) and the "which one?" moment.

---

## 한국어

### 요약
A POC는 모두 통과했습니다. 숫자는 맞습니다 (저장된 숙달도를 모두 원본 답안으로 다시 계산해 차이 0). 우려되는 점은
**답변이 숫자를 어떻게 보여 주는지**, **찾기 기능이 경계 상황에서 어떻게 동작하는지**, 그리고 실제 구현의 **설정과
테스트** 몇 가지입니다. 하나는 계획 문서 자체의 오류입니다.

해결의 핵심: 답변에 꼭 들어가야 하는 경고(누적, 근거 문항 수, 예전 코드, 데이터 없음)는 기존의 "정렬된 성취기준"
안내처럼 **코드가 근거에 직접 써 넣습니다**. 그래서 모델이 빼먹을 수 없습니다. Verify는 답변의 모든 숫자가 근거에
있는지 확인합니다.

### 1. 계획 문서의 오류 (지금 수정, 문서만)
| # | 출처 | 우려 | 해결 |
|---|---|---|---|
| 1.1 | POC 2 | 계획에 "반 248행 중 122행이 이름이 겹친다"고 적혀 있음. 틀림: 122는 서로 다른 이름의 수이고, **248행 모두** 다른 수업과 이름이 겹침. | 체크리스트의 "데이터 사실" 행을 고침 (영어 + 한국어). |

### 2. 답변이 말해야 하는 것 (코드가 쓰는 안내; C2 설계, C3에서 확인)
| # | 출처 | 우려 | 해결 |
|---|---|---|---|
| 2.1 | POC 3 | 스냅샷이 누적이라 점수가 **내려갈** 수 있음 (0.857 -> 0.667). "이번 구간"으로 읽으면 오해. | 추이의 각 행에 스냅샷 이름과 날짜; "학년 첫날부터 누적"이라는 고정 안내. |
| 2.2 | POC 3 | 새 평가가 없으면 `Current`가 `MP2`와 같음. "진전 없음"처럼 읽힘. | MP2 이후 그 성취기준의 평가가 없으면 "2027-01-29 이후 새 평가 없음"을 추가. |
| 2.3 | POC 4 | 약한 근거: S.ID.B.6은 가장 약한 성취기준이지만 문항 **하나**에 근거함. | 성취기준 행마다 "N개 문항 근거"; 3개 미만이면 "근거 적음" 고정 안내. |
| 2.4 | POC 4 | 점수형 문항은 부분 점수가 흔함; "완전 정답 %"만 보면 가혹해 보임. | 완전 정답과 부분 점수를 나란히 ("24명 중 완전 16, 부분 8"). |
| 2.5 | POC 4 | 문항에 **본문이 없음** (모두 자리표시자). 재지도 답변이 문항 내용을 말할 수 없음. | 재지도 내용은 `mastery.standards`의 성취기준 설명에서 가져옴 (있음, 예: S.ID.B.6 "Represent data on two quantitative variables..."); 문항은 시험 이름과 번호로만 표시. |
| 2.6 | POC 2, 4 | 한 기술이 두 코드로: `A.REI.3`과 `A.REI.B.3`. 데이터가 표시해 둠: A.REI.3 설명 끝이 "(earlier code)". | 두 행과 숫자는 그대로 두고, 둘 다 나오면 "A.REI.3은 A.REI.B.3의 예전 코드" 안내 추가 (설명에서 찾음, KG 불필요). 실제 합치기는 데모 후 B1. |
| 2.7 | POC 2 | 248개 반 중 18개에 숙달도가 없음: 14개는 Studio Art / Concert Band (평가 없음), 4개는 공동 교사 행 (연결 규칙으로 해결). | 빈 반은 빈 표 대신 "이 반에는 기록된 평가가 없습니다" 고정 답변. |
| 2.8 | POC 2-4 | 점수가 소수 (0.7826); 모델이 제각각 반올림할 수 있음. | 코드가 숫자 형식을 한 번 정하고 (예: `78.3%`) 모델은 그대로 복사 (C3에 이미 있음). |

### 3. 찾기 동작 (4단계 구현)
| # | 출처 | 우려 | 해결 |
|---|---|---|---|
| 3.1 | POC 3 | 아주 넓은 이름 (`Jane`, 960명 일치)이 아무 학생 5명을 후보처럼 보여 줌. | 5명 초과 일치: 목록 대신 "N명이 일치합니다. 전체 이름이나 ID를 알려 주세요". |
| 3.2 | POC 3 | 철자 오류에 "혹시 이 학생?" 제안 없음 (안전하지만 엄격). | 데모에서는 그대로; 데모 대본은 정확한 이름 사용. 나중 선택지. |
| 3.3 | POC 2 | 이름만 있는 반 질문은 항상 "어느 반인가요?" (모든 이름이 겹침). | 이미 계획에 있음: 데모 질문에 교사 이름을 넣고, 일부러 "어느 반인가요?" 장면 하나. |
| 3.4 | POC 2 | 공동 수업 연결이 `source_id`의 `:T<교사>` 접미사를 해석함. 합성 데이터 생성기의 형식이라 실제 nv-live는 다를 수 있음. | 학생 데이터 Protocol 뒤의 쿼리 하나에만 두고 데모 가정으로 표시; 형식이 없으면 그 행을 독립된 수업으로 취급. |

### 4. 설정과 안전 (4단계 구현)
| # | 출처 | 우려 | 해결 |
|---|---|---|---|
| 4.1 | POC 1 | `app_reader`가 `run.sh` 기본 비밀번호를 사용. | 연결 설정과 비밀번호는 `.env` (git 제외); `.env.example`에는 이름만. |
| 4.2 | POC 1 | 읽기 전용은 데이터베이스가 지키지만, 쿼리 시간과 크기 제한은 없음. | 연결마다 `default_transaction_read_only = on`, `statement_timeout` (예: 5초), 행 수 제한, 값은 `.env`에서. |
| 4.3 | POC 1 | `psycopg`가 일회용 venv에만 있음. | `pyproject.toml`에 `psycopg[binary]` 추가 (결정됨). |

### 5. 데이터로 확인할 수 없는 경로 (4단계, 가짜 객체로 단위 테스트)
| # | 출처 | 우려 | 해결 |
|---|---|---|---|
| 5.1 | POC 3 | 전체 이름이 같은 학생이 없음. | 동명이인이 있는 가짜 학생 목록으로 단위 테스트 -> "누구인가요?". |
| 5.2 | POC 4 | 데이터에 `(no credit)` 값이 없음. | `(no credit)`과 알 수 없는 값으로 답안 판독 단위 테스트. |

### 오너 결정 사항 (2026-12-04, 추천대로 결정)
| # | 질문 | 결정 |
|---|---|---|
| D1 | "약함"의 숙달도 구간. POC 2의 "0.8 미만"은 예시일 뿐. | 세 구간: 0.8 이상 숙달, 0.6-0.8 근접, 0.6 미만 미달. 약한 순 정렬은 이 값과 무관하고 이름표만 달라짐. |
| D2 | 넓은 이름의 기준 (3.1). | 5명 초과 -> 전체 이름이나 ID 요청. |
| D3 | 한 기술의 두 코드 (2.6). | 데모에서는 안내만; 합치기는 나중 B1. |
| D4 | "근거 적음" 기준 (2.3). | 문항 3개 미만. |

### 순서
1. **지금 (문서):** 체크리스트의 1.1을 고치고 이 파일을 링크.
2. **C2 설계 초안:** 2.1-2.8을 다루는 "코드가 쓰는 안내" 부분, 찾기 규칙 3.1-3.4, 설정 4.1-4.2.
3. **C3 (일회용 프롬프트 테스트):** 이 안내와 형식을 맞춘 숫자가 든 근거를 모델에 줌; 10회 실행에서 모든 안내가
   남고 모든 숫자가 그대로 복사되면 통과.
4. **4단계 (구현):** 찾기 규칙, 설정, `pyproject.toml`, 단위 테스트 5.1-5.2.
5. **D2 (데모 대본):** S.ID.B.6 (근거 적음 안내를 보여 줌)과 "어느 반인가요?" 장면 포함.
