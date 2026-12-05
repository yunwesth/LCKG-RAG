"""StudentTools: the student-data questions the orchestrator may ask, over any SqlReader.

Rules proven in POC A2-A6 (docs/studentAnalytics/POC*-result.md):
- a class name repeats, so a lookup returns one match per class, never a pick; a co-taught class is one match whose
  data lives on one of its rows (source_id up to ':T<teacher>'; rows without that suffix are their own class);
- a student is found by id, exact full name or word prefixes; never completed or corrected; over `cap` matches the
  caller must ask for a fuller name;
- answers are read with `answer_kind`, so full, partial, wrong and no response are counted side by side.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any

from common.protocols import ReadResult, SqlReader
from student_tools.answers import answer_kind
from student_tools.models import (
    MissedQuestions,
    QuestionStat,
    SectionMatch,
    SectionSummary,
    Snapshot,
    StandardScores,
    StandardTrend,
    StudentLookup,
    StudentMatch,
    StudentTrend,
    TrendPoint,
)
from student_tools.queries import load_sql

_TEACHER_SUFFIX = re.compile(r"^(.+):T[0-9]+$")
_LIKE_SPECIAL = re.compile(r"([\\%_])")
MAX_DB_ID_DIGITS = 9  # longer numbers could overflow the int4 database id, so they are SIS ids only


def class_key(row: dict[str, Any]) -> str:
    """The class a section row belongs to. Without a ':T<teacher>' suffix the row is its own class (3.4 fallback)."""
    m = _TEACHER_SUFFIX.match(row.get("source_id") or "")
    return m.group(1) if m else f"row:{row['id']}"


def _teacher(row: dict[str, Any]) -> str:
    return " ".join(x for x in (row.get("teacher_first"), row.get("teacher_last")) if x)


def _teacher_matches(row: dict[str, Any], teacher: str) -> bool:
    wanted = " ".join(teacher.split()).lower()
    return wanted in {(row.get("teacher_last") or "").lower(), _teacher(row).lower()}


def _student(r: dict[str, Any]) -> StudentMatch:
    return StudentMatch(id=r["id"], first_name=r["first_name"], last_name=r["last_name"], grade_level=r.get("grade_level"))


class StudentTools:
    """Implements the orchestrator's StudentData port. Unit-tested with a fake reader."""

    def __init__(self, reader: SqlReader) -> None:
        self._reader = reader

    def _read(self, name: str, params: dict[str, Any] | None = None) -> ReadResult:
        return self._reader.read(load_sql(name), params or {})

    def snapshots(self) -> list[Snapshot]:
        return [Snapshot(name=r["name"], date=r["date"]) for r in self._read("snapshots").rows]

    def find_sections(self, name: str, *, teacher: str | None = None) -> list[SectionMatch]:
        wanted = " ".join(name.split())
        rows = self._read("section_rows_by_name", {"name": wanted}).rows
        classes: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in rows:
            classes[class_key(r)].append(r)
        out = []
        # one match per class; the teacher filter keeps a class if any of its teachers matches
        for key, members in classes.items():
            if not any((r.get("name") or "").lower() == wanted.lower() for r in members):
                continue
            if teacher and not any(_teacher_matches(r, teacher) for r in members):
                continue
            members.sort(key=lambda r: r["id"])
            data = next((r["id"] for r in members if r.get("has_mastery")), None)
            # the name the user asked for: a co-teacher's row may carry another spelling
            label = next(r["name"] for r in members if (r.get("name") or "").lower() == wanted.lower())
            out.append(SectionMatch(class_key=key, name=label,
                                    teachers=[_teacher(r) for r in members], data_section_id=data))
        return sorted(out, key=lambda m: (m.data_section_id is None, m.data_section_id or 0, m.class_key))

    def find_students(self, text: str, *, cap: int) -> StudentLookup:
        t = " ".join(text.split())
        if not t:
            return StudentLookup(outcome="none")
        # step 1: a number is an id (database id or SIS id), never a name
        if t.isascii() and t.isdigit():  # "²" or "①" pass isdigit() but are not ids
            n = int(t) if len(t) <= MAX_DB_ID_DIGITS else -1
            rows = self._read("students_by_id", {"n": n, "t": t}).rows
            return self._outcome([_student(r) for r in rows], len(rows), cap)
        # step 2: exact full name, any case
        rows = self._read("students_by_full_name", {"t": t}).rows
        if rows:
            return self._outcome([_student(r) for r in rows], len(rows), cap)
        # step 3: word prefixes of the first or last name; LIKE wildcards in the input are literal
        words = [_LIKE_SPECIAL.sub(r"\\\1", w.lower()) for w in t.split()]
        rows = self._read("students_by_part", {"words": words, "cap": cap}).rows
        total = int(rows[0]["total"]) if rows else 0
        return self._outcome([_student(r) for r in rows], total, cap)

    @staticmethod
    def _outcome(matches: list[StudentMatch], total: int, cap: int) -> StudentLookup:
        if total == 0:
            return StudentLookup(outcome="none")
        if total == 1:
            return StudentLookup(outcome="one", matches=matches[:1], total=1)
        if total > cap:
            return StudentLookup(outcome="too_many", total=total)  # listing 5 of 960 would look like candidates
        return StudentLookup(outcome="several", matches=matches[:cap], total=total)

    def section_summary(self, data_section_id: int, *, snapshot: str) -> SectionSummary:
        result = self._read("section_scores", {"section_id": data_section_id, "snapshot": snapshot})
        by_code: dict[str, StandardScores] = {}
        # rows arrive per (student, standard); collect each standard's scores once
        for r in result.rows:
            s = by_code.get(r["code"])
            if s is None:
                s = by_code[r["code"]] = StandardScores(code=r["code"], description=r.get("description"), scores=[],
                                                        questions=int(r["questions"]), last_assessed=r.get("last_assessed"))
            s.scores.append(r["score"])
        standards = list(by_code.values())
        if result.truncated and standards:
            standards.pop()  # rows are ordered by code: the cap cut through the last one, so its average is wrong
        return SectionSummary(standards=standards, truncated=result.truncated)

    def student_trend(self, student_id: int) -> StudentTrend:
        result = self._read("student_trend", {"student_id": student_id})
        by_key: dict[tuple[str, int], StandardTrend] = {}
        # one trend per (standard, class): a standard taught in two classes is shown once per class
        for r in result.rows:
            key = (r["code"], r["section_id"])
            t = by_key.get(key)
            if t is None:
                t = by_key[key] = StandardTrend(
                    code=r["code"], description=r.get("description"), section_id=r["section_id"],
                    section_name=r["section_name"], teacher=r.get("teacher_last"), points=[],
                    questions=int(r["questions"]), last_assessed=r.get("last_assessed"))
            t.points.append(TrendPoint(snapshot=Snapshot(name=r["snapshot"], date=r["snapshot_date"]), score=r["score"]))
        trends = list(by_key.values())
        if result.truncated and trends:
            trends.pop()  # rows are ordered by code and class: the cap cut through the last trend
        for t in trends:
            t.points.sort(key=lambda p: p.snapshot.date)
        return StudentTrend(standards=trends, truncated=result.truncated)

    def missed_questions(self, data_section_id: int, code: str, *, snapshot: str, limit: int) -> MissedQuestions:
        result = self._read("missed_answers", {"section_id": data_section_id, "code": code, "snapshot": snapshot})
        return _tally(code, result.rows, limit, result.truncated)

    def student_missed_questions(self, student_id: int, section_id: int, code: str, *, snapshot: str,
                                 limit: int) -> MissedQuestions:
        params = {"student_id": student_id, "section_id": section_id, "code": code, "snapshot": snapshot}
        result = self._read("student_missed_answers", params)
        return _tally(code, result.rows, limit, result.truncated)


def _tally(code: str, rows: list[dict[str, Any]], limit: int, cut: bool) -> MissedQuestions:
    """Counts each answer kind per question; keeps the questions not everyone got fully right, lowest share first."""
    stats: dict[tuple[str, int], QuestionStat] = {}
    wrongs: dict[tuple[str, int], Counter] = defaultdict(Counter)
    # each row is (question, one distinct answer, how many gave it)
    for r in rows:
        key = (r["assessment"], r["question_index"])
        q = stats.get(key)
        if q is None:
            q = stats[key] = QuestionStat(assessment=r["assessment"], assessment_date=r["assessment_date"],
                                          question=r["question_index"], key=r["correct_answer"], students=0)
        # add this answer's count to its kind; wrong letters are also kept to find the most common one
        n = int(r["n"])
        q.students += n
        kind = answer_kind(r.get("answer"), r["correct_answer"])
        if kind == "full":
            q.full += n
        elif kind == "partial":
            q.partial += n
        elif kind == "no_response":
            q.no_response += n
        else:
            q.wrong += n
            if kind == "wrong":
                wrongs[key][r["answer"]] += n
    # most common wrong answer per question, ties broken by the answer text (stable output)
    for key, counter in wrongs.items():
        stats[key].top_wrong = min(counter.items(), key=lambda kv: (-kv[1], kv[0]))[0]
    missed = sorted((q for q in stats.values() if q.full < q.students),
                    key=lambda q: (q.full / q.students, q.assessment_date, q.question))
    return MissedQuestions(code=code, items=missed[:limit], questions=len(stats), truncated=cut or len(missed) > limit)
