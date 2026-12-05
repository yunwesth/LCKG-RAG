"""Fixed replies of the student path. They skip Verify, so any name from the data or the user passes an allowlist
first (letters, digits, space and ( ) ' . - ,); anything else becomes a neutral word."""
from __future__ import annotations

import re
from collections.abc import Sequence

from student_tools.models import SectionMatch, StudentMatch

_SAFE = re.compile(r"[A-Za-z0-9 ()'.,\-]{1,80}")
# a bare web address passes _SAFE ('.' is allowed) but may be turned into a link by the chat client (security review L1)
_WEBLIKE = re.compile(r"www\.|\b[\w-]+\.(?:com|net|org|io|edu|gov|ly|co|me|app|dev)\b", re.IGNORECASE)


def safe(text: str | None, fallback: str) -> str:
    flat = " ".join((text or "").split())
    return flat if flat and _SAFE.fullmatch(flat) and not _WEBLIKE.search(flat) else fallback


def class_label(m: SectionMatch) -> str:
    teachers = [safe(t, "a teacher") for t in m.teachers]
    who = (f"teachers {' and '.join(teachers)}" if len(teachers) > 1 else f"teacher {teachers[0]}") if teachers else "no teacher"
    return f"{safe(m.name, 'that class')}, {who}"


def student_label(s: StudentMatch) -> str:
    name = safe(f"{s.first_name} {s.last_name}", "a student")
    grade = f", grade {s.grade_level}" if s.grade_level is not None else ""
    return f"{name} (id {s.id}{grade})"


def not_connected() -> str:
    return "Student data is not connected, so I can only answer curriculum questions right now."


def which_subject() -> str:
    return ("Which class (with its teacher) or which student do you mean? For example: "
            "how is Algebra 1 (3) with Smith0010 doing, or how is Jane0241 Doe0241 doing?")


def class_not_found(name: str | None) -> str:
    return f'I could not find a class named "{safe(name, "that class")}". Please check the exact class name.'


def which_class(matches: Sequence[SectionMatch]) -> str:
    listed = "\n".join(f"{i}. {class_label(m)}" for i, m in enumerate(matches, start=1))
    return f"Several classes have that name. Which one do you mean?\n{listed}\n\nAsk again with the teacher's name."


def student_not_found(text: str | None) -> str:
    return (f'No student matches "{safe(text, "that name")}". '
            "Please give the full name or the student id (I never guess a student).")


def which_student(matches: Sequence[StudentMatch]) -> str:
    listed = "\n".join(f"{i}. {student_label(m)}" for i, m in enumerate(matches, start=1))
    return f"Several students match. Which one do you mean?\n{listed}\n\nAsk again with the full name or the id."


def too_many_students(total: int) -> str:
    return f"{total} students match; please give the full name or the student id."


def no_assessments(m: SectionMatch) -> str:
    return f"No assessments are recorded for {class_label(m)}."


def class_too_small(m: SectionMatch, minimum: int) -> str:
    """Owner decision 2026-12-04: a class this small could identify students, so no class summary at all."""
    return (f"{class_label(m)} has fewer than {minimum} students with mastery data, so I do not show a class summary "
            "for it, to protect student privacy.")


def no_student_data(s: StudentMatch) -> str:
    return f"No mastery data is recorded for {student_label(s)}."


def no_snapshot(name: str) -> str:
    return f'The student data has no snapshot named "{safe(name, "current")}", so I cannot report scores.'


def refused() -> str:
    return "I couldn't write a summary that matches the student data exactly, so I won't guess. Asking again usually works."
