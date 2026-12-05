# POC 3 (A4 + A5) result: finding a student and their trend

[English](#english) · [한국어](#한국어)

Checklist: [student-analytics-poc.md](student-analytics-poc.md) (A4, A5) · Script: [scripts/poc_a4_a5.py](scripts/poc_a4_a5.py)

---

## English

**Result: PASS** (2026-12-04), with points the answer wording must handle (below).

### Pass criteria (plan)
- **A4:** full name, part of a name, student id, a misspelled name. Exactly one match, a "which one?" list (capped, e.g. 5), or "not found"; never a guessed student.
- **A5:** one student, one standard, all 3 snapshots. In date order with dates; labelled cumulative; a standard in two classes is shown once per class (class named).

### Setup
Read-only as `app_reader` ([POC 1](POC1-result.md)), Python `psycopg` 3. Rerun from `scripts/`:
`PGPASSWORD='<app_reader password>' python poc_a4_a5.py`.

Names in this data are placeholders such as `Jane0003 Doe0003`. All 960 full names are unique.

### A4 result: student lookup
The lookup runs in this order:
1. **A number** is an id: the database id or the SIS id (`source_id` `gen:<id>`). A number is never treated as a name.
2. **An exact full name**, in any letter case, with extra spaces ignored.
3. **Part of a name:** every word typed must be the start of the first or last name. The list is capped at 5 and gives the total.

Nothing is corrected or completed beyond that, so a misspelling gives "not found". LIKE wildcards in the input are matched literally.

| Typed | Outcome |
|---|---|
| `Jane0003 Doe0003` | one: id 3, grade 9 |
| `jane0003   DOE0003` | one: id 3 |
| `Doe0003` (last name only) | one: id 3 |
| `3` (database id) | one: id 3 |
| `20300003` (SIS id) | one: id 3 |
| `Jane000` | which one? 9 matches, first 5 listed, "4 more" |
| `Jane` | which one? 960 matches, first 5 listed, "955 more" |
| `Jane0003 Deo0003` (misspelled) | not found |
| `Jane0003 D%` (wildcard) | not found |
| `99999999` (unknown id) | not found |

### A5 result: trend over marking periods
The snapshots are `2026-27 MP1` (2026-11-13), `2026-27 MP2` (2027-01-29) and `Current` (2027-02-12). Each one is **cumulative** from the first school day.

| Student | Standard | Class | MP1 | MP2 | Current |
|---|---|---|---|---|---|
| 3 (Jane0003 Doe0003) | A.CED.A.1 | Algebra 1 (3), section 25 | 0.857 | 0.917 | 0.917 |
| 241 | HS-ETS1-2 | Engineering Design (4), section 111 | 0.600 | 0.846 | 0.846 |
| 241 | HS-ETS1-2 | Physics (5), section 57 | 0.857 | 0.667 | 0.667 |

- Every class's points are in date order with no repeated snapshot.
- Student 241's standard appears in two classes and is shown once per class, with the class named.

**Check:** the stored mastery of section 25 was recomputed from the raw answers for **every** snapshot, not only `Current`, using the same rule as [POC 2](POC2-result.md). This proves each point of the trend is right, not just the last one.

| Snapshot | Stored | Recomputed | Differ |
|---|---|---|---|
| 2026-27 MP1 | 142 | 142 | 0 |
| 2026-27 MP2 | 167 | 167 | 0 |
| Current | 167 | 167 | 0 |

MP1 has fewer rows because some standards had not been assessed yet by 2026-11-13.

### Points the answer must handle
1. **A cumulative score can go down** (Physics 0.857 -> 0.667). It means "so far this year", not "this period alone". The answer must say cumulative and give the snapshot date, as the plan says.
2. **`Current` often equals `MP2`** when nothing on that standard was assessed after 2027-01-29. The answer should not read this as "no progress" without saying nothing new was assessed.
3. **A very broad partial name** (`Jane`, 960 matches) should not list 5 random students as if they were candidates. Above a small number of matches, ask for a fuller name instead. Proposed cut-off: more than 5 matches -> "N students match; please give the full name or id". Not an owner decision yet.
4. **No "did you mean" for misspellings.** That is safe (never a guessed student) but strict. Suggestions could be added later as a "which one?" list; that would need an owner decision.
5. **The duplicate full-name case cannot be tested on this data.** The code path is the same as several partial matches (a "which one?" list), which is tested.

### Next
POC 4 (A6): question analysis for one assessment, and the most-missed questions for one standard in one section.

---

## 한국어

**결과: 통과** (2026-12-04). 단, 답변 문구가 처리해야 할 점이 있습니다 (아래).

### 통과 기준 (계획)
- **A4:** 전체 이름, 이름 일부, 학생 ID, 철자가 틀린 이름. 정확히 한 명, "누구인가요?" 목록(최대 예: 5명), 또는 "찾을 수 없음"; 학생을 추측하지 않음.
- **A5:** 학생 한 명, 성취기준 하나, 스냅샷 3개 모두. 날짜와 함께 날짜순; 누적으로 표시; 두 수업에 있는 성취기준은 수업마다 한 번씩 (수업 이름 표시).

### 준비
`app_reader`로 읽기 전용 ([POC 1](POC1-result.md)), Python `psycopg` 3. `scripts/`에서 다시 실행:
`PGPASSWORD='<app_reader 비밀번호>' python poc_a4_a5.py`.

이 데이터의 이름은 `Jane0003 Doe0003` 같은 자리표시자입니다. 전체 이름 960개는 모두 다릅니다.

### A4 결과: 학생 찾기
찾는 순서:
1. **숫자**는 ID입니다: 데이터베이스 ID 또는 SIS ID (`source_id` `gen:<id>`). 숫자를 이름으로 취급하지 않습니다.
2. **정확한 전체 이름**, 대소문자 무관, 여분의 공백은 무시합니다.
3. **이름 일부:** 입력한 각 단어가 이름이나 성의 시작이어야 합니다. 목록은 최대 5명이며 전체 수를 함께 알려줍니다.

그 이상은 고치거나 자동 완성하지 않으므로, 철자가 틀리면 "찾을 수 없음"입니다. 입력의 LIKE 와일드카드는 글자 그대로 비교합니다.

| 입력 | 결과 |
|---|---|
| `Jane0003 Doe0003` | 한 명: ID 3, 9학년 |
| `jane0003   DOE0003` | 한 명: ID 3 |
| `Doe0003` (성만) | 한 명: ID 3 |
| `3` (데이터베이스 ID) | 한 명: ID 3 |
| `20300003` (SIS ID) | 한 명: ID 3 |
| `Jane000` | 누구인가요? 9명 일치, 처음 5명 표시, "4명 더" |
| `Jane` | 누구인가요? 960명 일치, 처음 5명 표시, "955명 더" |
| `Jane0003 Deo0003` (철자 틀림) | 찾을 수 없음 |
| `Jane0003 D%` (와일드카드) | 찾을 수 없음 |
| `99999999` (없는 ID) | 찾을 수 없음 |

### A5 결과: 학기 구간별 추이
스냅샷은 `2026-27 MP1` (2026-11-13), `2026-27 MP2` (2027-01-29), `Current` (2027-02-12)입니다. 각 스냅샷은 첫 등교일부터의 **누적**입니다.

| 학생 | 성취기준 | 수업 | MP1 | MP2 | Current |
|---|---|---|---|---|---|
| 3 (Jane0003 Doe0003) | A.CED.A.1 | Algebra 1 (3), 반 25 | 0.857 | 0.917 | 0.917 |
| 241 | HS-ETS1-2 | Engineering Design (4), 반 111 | 0.600 | 0.846 | 0.846 |
| 241 | HS-ETS1-2 | Physics (5), 반 57 | 0.857 | 0.667 | 0.667 |

- 모든 수업의 값이 날짜순이며 같은 스냅샷이 반복되지 않습니다.
- 학생 241의 성취기준은 두 수업에 있으며, 수업 이름과 함께 수업마다 한 번씩 표시됩니다.

**검증:** 반 25의 저장된 숙달도를 `Current`뿐 아니라 **모든** 스냅샷에 대해 원본 답안에서 다시 계산했습니다 ([POC 2](POC2-result.md)와 같은 규칙). 추이의 마지막 값만이 아니라 각 지점이 맞다는 것을 보여줍니다.

| 스냅샷 | 저장 | 재계산 | 차이 |
|---|---|---|---|
| 2026-27 MP1 | 142 | 142 | 0 |
| 2026-27 MP2 | 167 | 167 | 0 |
| Current | 167 | 167 | 0 |

MP1은 행이 더 적습니다. 2026-11-13까지 아직 평가되지 않은 성취기준이 있었기 때문입니다.

### 답변이 처리해야 할 점
1. **누적 점수는 내려갈 수 있습니다** (Physics 0.857 -> 0.667). "이번 구간만"이 아니라 "올해 지금까지"라는 뜻입니다. 계획대로 답변은 누적이라고 밝히고 스냅샷 날짜를 알려야 합니다.
2. **`Current`가 `MP2`와 같은 경우가 많습니다.** 2027-01-29 이후 그 성취기준이 평가되지 않았을 때입니다. 새로 평가된 것이 없다고 말하지 않고 이를 "진전 없음"으로 읽으면 안 됩니다.
3. **아주 넓은 이름 일부**(`Jane`, 960명)는 임의의 5명을 후보처럼 보여주면 안 됩니다. 일치하는 수가 적지 않으면 더 정확한 이름을 요청합니다. 제안 기준: 5명 초과 -> "N명이 일치합니다. 전체 이름이나 ID를 알려주세요". 아직 오너 결정 아님.
4. **철자 오류에 "혹시 이 학생인가요?" 제안이 없습니다.** 안전하지만(학생을 추측하지 않음) 엄격합니다. 나중에 "누구인가요?" 목록으로 제안을 추가할 수 있으며, 오너 결정이 필요합니다.
5. **동명이인 전체 이름은 이 데이터로 확인할 수 없습니다.** 코드 경로는 여러 명이 일치하는 이름 일부와 같으며("누구인가요?" 목록), 이는 확인했습니다.

### 다음
POC 4 (A6): 평가 하나의 문항 분석, 그리고 한 반에서 한 성취기준의 가장 많이 틀린 문항.
