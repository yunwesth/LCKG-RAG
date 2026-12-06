"""Code-written evidence for student answers (C2 design 3.2; concerns 2.1-2.8 in POC-A-concerns-plan.md).

Every number is formatted here, once (`pct`, counts, ISO dates), and every warning the answer must carry is a fixed
note written here. The model only writes a short summary on top; it never computes, rounds or drops anything,
because the notes go in the preamble and the full table goes in the appendix (same pattern as the aligned-standard
note on the KG path). Pure functions: unit-tested without a database or a model.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from orchestrator.sanitize import defang
from orchestrator.student import claims
from orchestrator.student.messages import class_label, student_label
from orchestrator.student.models import Analytics, PathPoint, StudentRow, StudentRules
from student_tools.models import (
    MissedQuestions,
    QuestionStat,
    SectionMatch,
    SectionSummary,
    Snapshot,
    StandardScores,
    StandardTrend,
    StudentMatch,
    StudentTrend,
)

EARLIER = "(earlier code)"
NO_QUESTION_TEXT = ("Question texts are not stored in this data, so questions are named by their test and number; "
                    "what a standard covers comes from its description.")
TITLE_CHARS = 160
NAME_CHARS = 80      # class, teacher and assessment names
ANSWER_CHARS = 20    # a stored wrong answer (free text in real data)
# database text is typed by people (teachers, the SIS, vendors, students): it reaches the screen after Verify, so links,
# images and markdown/HTML control characters are removed (security review H1)
_URLISH = re.compile(r"\S*(?:://|www\.|//)\S*|\b(?:data|javascript):\S*|\b[\w-]+\.(?:com|net|org|io|edu|gov|ly|co|me|app|dev)\b\S*",
                     re.IGNORECASE)
_TRAILING = ".,;:!?)"
# in a code a domain-like part is followed by a cluster letter and a number (G.CO.B.6); "EVIL.COM.9", "G.CO.A.1.COM"
# are hosts in capitals (security review of decision 1)
_TLD_OUTSIDE_CODE = re.compile(r"(?:^|[.\-])(?:COM|NET|ORG|IO|EDU|GOV|LY|CO|ME|APP|DEV)(?=[.\-]|$)(?![.\-][A-Z]+[.\-]\d)")


def is_code_token(token: str) -> bool:
    """A whole standard code written in capitals (G.CO.B.6, HS-ETS1-2, 6.1.12.GEOGI.12.A), punctuation after it
    allowed. Such a token is never a link, although "G.CO" looks like a domain (falsification S1); "evil.com.9" is
    code-shaped but has lower-case letters (owner decision 1, 2026-12-05). All 121 codes in the data are capitals."""
    core = token.rstrip(_TRAILING)
    return (bool(claims.CODE.fullmatch(core)) and not any(c.islower() for c in core)
            and not _TLD_OUTSIDE_CODE.search(core))


def _unlink(m: re.Match[str]) -> str:
    return m.group(0) if is_code_token(m.group(0)) else " "
_MARKUP = re.compile(r"[\[\]!*_`<>|#\\~{}]")


def plain_data(text: str | None, cap: int) -> str:
    """Any text that came from the database, made safe to show and to put in a prompt: one line, no URL-like
    text, no markdown or HTML control characters, at most `cap` characters. Parentheses stay ("Algebra 1 (3)")."""
    flat = _MARKUP.sub(" ", _URLISH.sub(_unlink, " ".join((text or "").split())))
    return " ".join(flat.split())[:cap].rstrip()


# --- numbers -----------------------------------------------------------------------------------------
def _percent(value: Decimal | float) -> Decimal:
    return (Decimal(str(value)) * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def pct(value: Decimal | float) -> str:
    """0.7826 -> "78.3%": half-up, one decimal. The only way a score is ever written."""
    return f"{_percent(value)}%"


def band(value: Decimal | float, rules: StudentRules) -> str:
    """Owner decision D1. Uses the rounded value, so "80.0%" is never labelled "near"."""
    v = _percent(value)
    if v >= _percent(rules.band_mastered):
        return "mastered"
    if v >= _percent(rules.band_near):
        return "near"
    return "not yet"


def bands_note(rules: StudentRules) -> str:
    return (f"Bands: mastered {pct(rules.band_mastered)} or more, near {pct(rules.band_near)} up to "
            f"{pct(rules.band_mastered)}, not yet below {pct(rules.band_near)}.")


def mean(scores: Sequence[Decimal]) -> Decimal:
    return sum(scores, Decimal(0)) / len(scores)


def snap_label(s: Snapshot) -> str:
    return f"{s.name} ({s.date.isoformat()})"


def cumulative_note(current: Snapshot) -> str:
    """Concern 2.1: a score is "so far this year", so a later one can be lower."""
    return f"Scores are cumulative since the first school day, up to {snap_label(current)}."


def count(n: int, singular: str, plural: str | None = None) -> str:
    return f"{n} {singular if n == 1 else plural or singular + 's'}"


def evidence_facts(questions: int, rules: StudentRules) -> tuple[list[str], list[str]]:
    """Concern 2.3 / D4: how many questions a score rests on; too few adds a fixed note."""
    few = questions < rules.little_evidence_min
    notes = [f"little evidence: fewer than {rules.little_evidence_min} questions"] if few else []
    return [f"based on {count(questions, 'question')}"], notes


def nothing_new(last_assessed: date | None, snapshots: Sequence[Snapshot], current: Snapshot) -> str | None:
    """Concern 2.2: when nothing on the standard was assessed after the previous snapshot, the latest score equals the
    previous one. Say so, so it is not read as "no progress"."""
    earlier = [s for s in snapshots if s.date < current.date]
    if last_assessed is None or not earlier:
        return None
    previous = max(earlier, key=lambda s: s.date)
    if last_assessed <= previous.date:
        return f"nothing new assessed on this standard since {previous.date.isoformat()}"
    return None


def earlier_code_notes(standards: Sequence[StandardScores | StandardTrend]) -> list[str]:
    """Concern 2.6 / D3: one skill under two codes. The data marks the old one with "(earlier code)" in its
    description; its twin has the same description without the mark. Both rows stay; merging is B1, after the demo."""
    by_desc = {(s.description or "").strip(): s.code for s in standards if not (s.description or "").endswith(EARLIER)}
    notes: list[str] = []
    done: set[str] = set()
    # one note per marked code (a student can have the same code in two classes)
    for s in standards:
        desc = (s.description or "").strip()
        if not desc.endswith(EARLIER) or s.code in done:
            continue
        done.add(s.code)
        twin = by_desc.get(desc.removesuffix(EARLIER).strip())
        notes.append(f"{s.code} is the earlier code of {twin}; both are shown as recorded." if twin
                     else f"{s.code} is marked as an earlier code in the data.")
    return notes


def _roles(*pairs: tuple[str, str]) -> dict[str, list[str]]:
    """Number -> roles, for the claim check: what each number written in a fact means."""
    out: dict[str, list[str]] = {}
    for number, role in pairs:
        out.setdefault(number, []).append(role)
    return out


# --- question facts (concerns 2.4, 2.5) ---------------------------------------------------------------
def _key_fact(q: QuestionStat) -> str:
    return "point-scored question" if q.key == "Full credit" else f"answer key {q.key}"


def question_facts(q: QuestionStat) -> list[str]:
    """A class's answers to one question: full and partial side by side, never "% right" alone."""
    facts = [f"{q.full} full, {q.partial} partial, {q.wrong} wrong, {q.no_response} no response of {q.students}",
             f"{pct(Decimal(q.full) / q.students)} of students fully right", _key_fact(q)]
    if q.top_wrong:
        facts.append(f"most common wrong answer {plain_data(q.top_wrong, ANSWER_CHARS)}")
    return facts


def student_question_facts(q: QuestionStat) -> list[str]:
    """One student's own answer to a question they did not get fully right."""
    if q.partial:
        what = "partial credit"
    elif q.no_response:
        what = "no response"
    elif q.top_wrong:
        what = f"answered {plain_data(q.top_wrong, ANSWER_CHARS)}"
    else:
        what = "no credit"
    return [what, _key_fact(q)]


# --- rows ----------------------------------------------------------------------------------------------
def _flat(text: str | None) -> str:
    return plain_data(text, NAME_CHARS)


def standard_title(code: str, description: str | None) -> str:
    """Concern 2.5: what a standard covers comes from its description (question texts are placeholders)."""
    desc = plain_data(description, TITLE_CHARS)
    return f"{plain_data(code, 40)} — {desc}" if desc else plain_data(code, 40)


def _class_of_trend(t: StandardTrend) -> str:
    return f"class {_flat(t.section_name)}" + (f", teacher {_flat(t.teacher)}" if t.teacher else "")


def class_size(summary: SectionSummary) -> int:
    """Students with mastery data in the class: the most students on any one standard (the subject row says the same)."""
    return max((len(s.scores) for s in summary.standards), default=0)


def reportable(summary: SectionSummary, rules: StudentRules) -> tuple[SectionSummary, int]:
    """Owner decision 2026-12-04 (after review): a standard scored for fewer students than the class minimum could
    identify them, so it is left out like a small class. Returns the kept standards and how many were left out."""
    kept = [s for s in summary.standards if len(s.scores) >= rules.min_class_size]
    return summary.model_copy(update={"standards": kept}), len(summary.standards) - len(kept)


def _small_standards_note(hidden: int, rules: StudentRules) -> str:
    verb = "is" if hidden == 1 else "are"
    return f"{count(hidden, 'standard')} with fewer than {rules.min_class_size} scored students {verb} not shown."


def _summary_row(ref: int, section_id: int, s: StandardScores, rules: StudentRules,
                 snapshots: Sequence[Snapshot] = (), current: Snapshot | None = None) -> StudentRow:
    avg = mean(s.scores)
    bands = {b: 0 for b in ("mastered", "near", "not yet")}
    for v in s.scores:
        bands[band(v, rules)] += 1
    based, notes = evidence_facts(s.questions, rules)
    # owner decision 2026-12-04: class rows say when nothing new was assessed, like a student's trend rows
    if current is not None and (note := nothing_new(s.last_assessed, snapshots, current)):
        notes = [note, *notes]
    n = len(s.scores)
    # each label says what its number means (claim-wording-plan.md step 1): an average is a score, not a share.
    # No lowest score: it is one student's own score (owner, 2026-12-04).
    facts = [f"class average score {pct(avg)} ({band(avg, rules)})", count(n, "student"),
             f"students by band: {bands['mastered']} mastered, {bands['near']} near, {bands['not yet']} not yet (of {n})",
             # the share who mastered, computed here, so the model never has to derive it from the average (owner)
             f"{pct(Decimal(bands['mastered']) / n)} of students mastered ({bands['mastered']} of {n})",
             *based]
    roles = _roles((pct(avg), "score"), (str(n), "student_count"),
                   (pct(Decimal(bands["mastered"]) / n), "share_mastered"),
                   (str(s.questions), "question_count"), *[(str(c), f"band_count:{b}") for b, c in bands.items()])
    return StudentRow(ref=ref, kind="standard", cite_id=f"section:{section_id}/std:{s.code}",
                      title=standard_title(s.code, s.description), facts=facts, notes=notes, roles=roles,
                      bands={pct(avg): band(avg, rules)})


def _trend_row(ref: int, student_id: int, t: StandardTrend, snapshots: Sequence[Snapshot], current: Snapshot,
               rules: StudentRules) -> StudentRow:
    path = " -> ".join(f"{snap_label(p.snapshot)} {pct(p.score)}" for p in t.points)
    latest, first = t.points[-1], t.points[0]
    facts = [_class_of_trend(t), path, f"latest score {pct(latest.score)} ({band(latest.score, rules)})"]
    roles = _roles(*[(pct(p.score), "score") for p in t.points], (str(t.questions), "question_count"))
    word = None
    # the change is taken from the rounded values shown, so it always agrees with them
    if len(t.points) > 1:
        diff = _percent(latest.score) - _percent(first.score)
        word = "up" if diff > 0 else "down" if diff < 0 else "no change"
        facts.append(f"change since {first.snapshot.name}: {word}" + (f" {abs(diff)} points" if diff else ""))
        if diff:
            roles.setdefault(str(abs(diff)), []).append("points")
    based, notes = evidence_facts(t.questions, rules)
    facts += based
    if latest.snapshot.name == current.name and (note := nothing_new(t.last_assessed, snapshots, current)):
        notes = [note, *notes]
    return StudentRow(ref=ref, kind="trend", cite_id=f"student:{student_id}/section:{t.section_id}/std:{t.code}",
                      title=standard_title(t.code, t.description), facts=facts, notes=notes, roles=roles,
                      bands={pct(p.score): band(p.score, rules) for p in t.points}, change=word,
                      points=[PathPoint(name=p.snapshot.name, date=p.snapshot.date.isoformat(), score=pct(p.score))
                              for p in t.points])


def _question_roles(q: QuestionStat) -> dict[str, list[str]]:
    return _roles((pct(Decimal(q.full) / q.students), "share_of_students"), (str(q.students), "student_count"),
                  *[(str(n), "answer_count") for n in (q.full, q.partial, q.wrong, q.no_response)])


def _question_row(ref: int, prefix: str, code: str, q: QuestionStat, facts: list[str], *,
                  share: bool = True) -> StudentRow:
    return StudentRow(ref=ref, kind="question", cite_id=f"{prefix}/std:{code}/q:{_flat(q.assessment)}#{q.question}",
                      title=f"{_flat(q.assessment)}, question {q.question}", facts=[*facts, f"tagged {code}"],
                      roles=_question_roles(q) if share else {})


def _section_subject(section: SectionMatch, summary: SectionSummary, current: Snapshot) -> StudentRow:
    students = class_size(summary)
    return StudentRow(ref=1, kind="subject", cite_id=f"section:{section.data_section_id}", title=class_label(section),
                      facts=[f"snapshot {snap_label(current)}", count(students, "student"),
                             count(len(summary.standards), "standard")])


def _student_subject(student: StudentMatch, trend: StudentTrend, current: Snapshot) -> StudentRow:
    classes = {t.section_id for t in trend.standards}
    return StudentRow(ref=1, kind="subject", cite_id=f"student:{student.id}", title=student_label(student),
                      facts=[f"{count(len(trend.standards), 'standard')} in {count(len(classes), 'class', 'classes')}",
                             f"latest snapshot {snap_label(current)}"])


def _common_notes(current: Snapshot, rules: StudentRules, shown: Sequence[StandardScores | StandardTrend],
                  hidden: int, truncated: bool) -> list[str]:
    notes = [cumulative_note(current), bands_note(rules), *earlier_code_notes(shown)]
    if hidden:
        notes.append(f"{count(hidden, 'more standard')} not shown.")
    if truncated:
        notes.append("The data was cut at the row limit, so some results may be missing.")
    return notes


# --- builders: one per intent (a new question type adds a builder, not an edit) ----------------------
def _reteach_order(rows: Sequence[StudentRow], label: str) -> str:
    """Owner 2026-12-05 (A): which standard sits on which line, in the order to reteach. Without it the model put [1]
    (the class) after one standard and gave "this standard" the next line's numbers (C3, 5 of 10 class reteach)."""
    listed = [r for r in rows if r.kind in ("standard", "trend")]
    codes = [r.title.split(" — ")[0] for r in listed]
    names = []
    for r, code in zip(listed, codes, strict=True):
        if r.title.endswith("(earlier code)"):          # the twin of a new code: same standard (rag review)
            code += " (earlier code)"
        elif codes.count(code) > 1 and r.facts:         # one standard in two of a student's classes (python review)
            code += f" in {r.facts[0].split(', teacher')[0]}"
        names.append(f"{code} [{r.ref}]")
    return f"standards to reteach, {label}: {', '.join(names)}"


def _weakest_classes(summary: SectionSummary) -> list[StandardScores]:
    return sorted(summary.standards, key=lambda s: (mean(s.scores), s.code))


def _weakest_trends(trend: StudentTrend) -> list[StandardTrend]:
    return sorted(trend.standards, key=lambda t: (t.points[-1].score, t.code, t.section_id))


def weakest_trends(trend: StudentTrend, n: int) -> list[StandardTrend]:
    return _weakest_trends(trend)[:n]


def weakest_standards(summary: SectionSummary, n: int) -> list[StandardScores]:
    return _weakest_classes(summary)[:n]


def build_section_summary(intent: str, section: SectionMatch, summary: SectionSummary, current: Snapshot,
                          rules: StudentRules, *, snapshots: Sequence[Snapshot] = ()) -> Analytics:
    """How a class is doing: one row per standard, weakest average first. Aggregates only, no student names."""
    full = summary
    summary, small = reportable(summary, rules)
    ordered = _weakest_classes(summary)
    shown = ordered[:rules.max_rows]
    rows = [_section_subject(section, full, current)]
    rows += [_summary_row(i, section.data_section_id or 0, s, rules, snapshots, current)
             for i, s in enumerate(shown, start=2)]
    notes = _common_notes(current, rules, shown, len(ordered) - len(shown), summary.truncated)
    if small:
        notes.append(_small_standards_note(small, rules))
    return Analytics(intent=intent, section=section, snapshot=current, rows=rows, truncated=summary.truncated,
                     notes=notes)


def build_student_progress(intent: str, student: StudentMatch, trend: StudentTrend, snapshots: Sequence[Snapshot],
                           current: Snapshot, rules: StudentRules) -> Analytics:
    """How one student is doing: one cumulative trend per standard and class, lowest latest score first."""
    ordered = _weakest_trends(trend)
    shown = ordered[:rules.max_rows]
    rows = [_student_subject(student, trend, current)]
    rows += [_trend_row(i, student.id, t, snapshots, current, rules) for i, t in enumerate(shown, start=2)]
    return Analytics(intent=intent, student=student, snapshot=current, rows=rows, truncated=trend.truncated,
                     notes=_common_notes(current, rules, shown, len(ordered) - len(shown), trend.truncated))


def build_section_reteach(intent: str, section: SectionMatch, summary: SectionSummary,
                          missed: dict[str, MissedQuestions], current: Snapshot, rules: StudentRules, *,
                          snapshots: Sequence[Snapshot] = ()) -> Analytics:
    """What to reteach a class: its weakest standards, each with its most-missed questions. Standards and questions
    with fewer students than the class minimum are left out (owner, 2026-12-04)."""
    full = summary
    summary, small = reportable(summary, rules)
    weakest = weakest_standards(summary, rules.reteach_standards)
    rows = [_section_subject(section, full, current)]
    few_answers = False
    prefix = f"section:{section.data_section_id}"
    # each weak standard is followed by its most-missed questions, so the table reads top to bottom
    for s in weakest:
        row = _summary_row(len(rows) + 1, section.data_section_id or 0, s, rules, snapshots, current)
        items = missed.get(s.code, MissedQuestions(code=s.code, items=[], questions=0)).items
        kept = [q for q in items if q.students >= rules.min_class_size]
        few_answers = few_answers or len(kept) < len(items)
        items = kept
        if not items:
            row.notes.append("no question on it was missed in this class")
        rows.append(row)
        rows += [_question_row(len(rows) + 1 + i, prefix, s.code, q, question_facts(q)) for i, q in enumerate(items)]
    rows[0].facts.append(_reteach_order(rows, "weakest first"))
    notes = [*_common_notes(current, rules, weakest, 0, summary.truncated), NO_QUESTION_TEXT]
    if small:
        notes.append(_small_standards_note(small, rules))
    if few_answers:
        notes.append(f"Questions answered by fewer than {rules.min_class_size} students are not shown.")
    return Analytics(intent=intent, section=section, snapshot=current, rows=rows, notes=notes, truncated=summary.truncated)


def build_student_reteach(intent: str, student: StudentMatch, trend: StudentTrend,
                          missed: dict[tuple[str, int], MissedQuestions], snapshots: Sequence[Snapshot],
                          current: Snapshot, rules: StudentRules) -> Analytics:
    """What to reteach one student (owner decision 1): their weakest standards, each with their own missed answers."""
    weakest = weakest_trends(trend, rules.reteach_standards)
    rows = [_student_subject(student, trend, current)]
    prefix = f"student:{student.id}"
    # the standards first ([2], [3], [4]), then each one's missed questions in the same order: with the questions in
    # between, the model numbered the standards [2][3][4] anyway and cited question lines (C3 run 9, 4 refusals)
    questions: list[tuple[StandardTrend, list[QuestionStat]]] = []
    for t in weakest:
        row = _trend_row(len(rows) + 1, student.id, t, snapshots, current, rules)
        items = missed.get((t.code, t.section_id), MissedQuestions(code=t.code, items=[], questions=0)).items
        if not items:
            row.notes.append("no question on it was missed by this student")
        rows.append(row)
        questions.append((t, items))
    for t, items in questions:
        rows += [_question_row(len(rows) + 1 + i, f"{prefix}/section:{t.section_id}", t.code, q,
                               student_question_facts(q), share=False) for i, q in enumerate(items)]
    rows[0].facts.append(_reteach_order(rows, "lowest latest score first"))
    notes = [*_common_notes(current, rules, weakest, 0, trend.truncated), NO_QUESTION_TEXT]
    return Analytics(intent=intent, student=student, snapshot=current, rows=rows, notes=notes, truncated=trend.truncated)


# --- rendering ----------------------------------------------------------------------------------------
def _kg_lines(row: StudentRow) -> list[str]:
    return [f"KG: {_flat(k.code)} {_flat(k.title)}" for k in row.kg]


def render_evidence(a: Analytics) -> str:
    """The numbered evidence the model sees. Data text is defanged; numbers are already strings."""
    lines = []
    for r in a.rows:
        kind = ("class" if a.section else "student") if r.kind == "subject" else r.kind  # no internal labels
        lines.append(f"[{r.ref}] ({kind}) {defang(r.title)}")
        lines += [f"    {defang(f)}" for f in r.facts]
        lines += [f"    note: {defang(n)}" for n in r.notes]
        lines += [f"    {defang(k)}" for k in _kg_lines(r)]
    if a.notes:
        lines += ["Notes shown to the teacher:", *[f"- {defang(n)}" for n in a.notes]]
    return "\n".join(lines)


def render_table(a: Analytics) -> str:
    """The appendix: every row with its numbers and notes, so they reach the screen whatever the model writes."""
    lines = ["Details from the student data:"]
    for r in a.rows:
        extra = "; ".join([*r.facts, *[f"note: {n}" for n in r.notes], *_kg_lines(r)])
        lines.append(f"- [{r.ref}] {r.title}" + (f": {extra}" if extra else ""))
    return "\n".join(lines)


def render_notes(a: Analytics) -> str | None:
    """The preamble: the global notes, verbatim, before the model's text."""
    return note_lines(a.notes)


def note_lines(notes: list[str]) -> str | None:
    """Global notes as shown: one "Note: ..." line each."""
    return "\n".join(f"Note: {n}" for n in notes) or None


# the notes that hide rows of small groups (owner decision 2026-12-04); they stay visible when an answer is folded
_PRIVACY = re.compile(r"\bfewer than \d+ (?:scored )?students\b.* not shown\.$")


def is_privacy_note(note: str) -> bool:
    return bool(_PRIVACY.search(note))


# notes that change how every number reads stay visible when the answer is folded (owner decision 2026-12-05)
_VISIBLE_STARTS = ("Scores are cumulative since", "The data was cut at the row limit")


def is_visible_note(note: str) -> bool:
    return is_privacy_note(note) or note.startswith(_VISIBLE_STARTS)


def evidence_text(a: Analytics) -> str:
    """Everything a number or code in the answer may come from (Verify)."""
    parts: list[str] = [*a.notes]
    if a.snapshot:
        parts.append(snap_label(a.snapshot))
    for r in a.rows:
        parts += [r.title, *r.facts, *r.notes, *_kg_lines(r)]
    return "\n".join(parts)
