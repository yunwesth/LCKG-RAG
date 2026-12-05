"""Claim check (docs/studentAnalytics/claim-wording-plan.md): a copied number must also keep its meaning.

Offline: replays the student data POC C3 read (tests/fixtures/c3_student_data.json, synthetic) through the real
evidence builders. Owner decision 2 (c): a draft that fails a claim check is replaced by one code-written sentence;
the notes and the table stay.
"""
import json
from pathlib import Path

import pytest

from orchestrator.state import Intent, State, Status
from orchestrator.student import evidence as ev
from orchestrator.student.fetch import BUILDERS
from orchestrator.student.models import Analytics, StudentRules
from orchestrator.student.synthesize import SYSTEM
from orchestrator.student.verify import verify_student
from student_tools.models import (
    MissedQuestions,
    SectionMatch,
    SectionSummary,
    Snapshot,
    StudentLookup,
    StudentTrend,
)

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "c3_student_data.json").read_text())
MODELS = {"snapshots": Snapshot, "find_sections": SectionMatch, "find_students": StudentLookup,
          "section_summary": SectionSummary, "student_trend": StudentTrend, "missed_questions": MissedQuestions,
          "student_missed_questions": MissedQuestions}


class Replay:
    """StudentData that answers every call with what the live database answered during C3."""

    def __getattr__(self, method):
        def call(*args, **kwargs):
            for c in FIXTURE["calls"]:
                if c["method"] == method and c["args"] == list(args) and c["kwargs"] == kwargs:
                    model, out = MODELS[method], c["result"]
                    return [model.model_validate(o) for o in out] if isinstance(out, list) else model.model_validate(out)
            raise AssertionError(f"not recorded: {method}{args}{kwargs}")
        return call


def build(label: str) -> Analytics:
    data, rules = Replay(), StudentRules()
    snaps = data.snapshots()
    current = next(s for s in snaps if s.name == rules.snapshot_current)
    cls = data.find_sections("Algebra 1 (3)", teacher="Smith0010")[0]
    jane = data.find_students("Jane0241 Doe0241", cap=5).matches[0]
    intent, kind, subject = {
        "class summary": (Intent.SECTION_SUMMARY, "section", cls), "class reteach": (Intent.RETEACH, "section", cls),
        "student progress": (Intent.STUDENT_PROGRESS, "student", jane), "student reteach": (Intent.RETEACH, "student", jane),
    }[label]
    a = Analytics(intent=intent.value, **{kind: subject})
    return BUILDERS[(intent.value, kind)](data, a, snaps, current, rules)


def verify(label: str, draft: str) -> dict:
    a = build(label)
    state = State(messages=[{"role": "user", "content": "q"}], analytics=a, draft=draft,
                  preamble=ev.render_notes(a), appendix=ev.render_table(a))
    return verify_student(state)


# --- must pass: C3 run 4 drafts with no misreading (false-refusal guard) -------------------------------------
GOOD = [
    ("class summary", "Algebra 1 (3) with Smith0010 has 24 students and is tracking 7 standards as of 2027-02-12 [1]. The standard S.ID.B.6 has an average of 78.3% with 18 students mastered, 0 near, and 5 not yet, based on 1 question, and has a note indicating little evidence [2]. A.REI.B.3 has an average of 87.7% with 18 students mastered, 5 near, and 1 not yet, based on 11 questions [3]. A.REI.3 (earlier code) has an average of 87.7% with 17 mastered, 7 near, and 0 not yet, based on 17 questions [4]. F.IF.B.4 has an average of 89.6% with 21 mastered, 3 near, and 0 not yet, based on 11 questions [5]."),
    ("class summary", "Algebra 1 (3) with Smith0010 has 24 students and is tracking 7 standards as of 2027-02-12 [1]. The standard S.ID.B.6 shows an average of 78.3% with 18 students mastered, 0 near, and 5 not yet, based on 1 question, and has a note of \"little evidence: fewer than 3 questions\" [2]. A.REI.B.3 has an average of 87.7% (mastered) with 18 students mastered, 5 near, and 1 not yet, based on 11 questions [3]. A.REI.3 (earlier code) has an average of 87.7% (mastered) with 17 mastered, 7 near, and 0 not yet, based on 17 questions [4]. F.IF.B.4 has an average of 89.6% (mastered) with 21 mastered, 3 near, and 0 not yet, based on 11 questions [5]."),
    ("class summary", "Algebra 1 (3) with Smith0010 has 24 students and is tracking 7 standards as of 2027-02-12 [1]. The class is performing best on A.SSE.A.1 with an average of 92.5% [7], F.LE.A.1 with 93.8% [8], and A.CED.A.1 with 91.1% [6], all marked as mastered. Performance on S.ID.B.6 is near mastery with an average of 78.3% [2], but this standard has little evidence due to fewer than 3 questions. A.REI.B.3 is mastered with an average of 87.7% [3], and A.REI.3 (earlier code) also shows mastery with 87.7% [4]."),
    ("class summary", "Algebra 1 (3) with Smith0010 has 24 students and is tracking 7 standards as of 2027-02-12 [1]. The standard with the lowest mastery is S.ID.B.6, which has an average of 78.3% and is marked as \"near,\" with a note that there is \"little evidence\" due to fewer than 3 questions [2]. A.REI.B.3 has an average of 87.7% and is marked as \"mastered,\" based on 11 questions [3]. A.REI.3 (earlier code) also has an average of 87.7% and is marked as \"mastered,\" based on 17 questions [4]. F.IF.B.4 has an average of 89.6% and is marked as \"mastered,\" based on 11 questions [5]."),
    ("student progress", "Jane0241 Doe0241 is showing mixed progress across several standards, with some areas showing improvement and others remaining stable or declining [1]. The most notable standards are F.BF.B.3 — Identify the effect on a graph of replacing f(x) by f(x) + k, k f(x), f(kx) and f(x + k) (42.9%, down 57.1 points since 2026-27 MP1) [4], 6.1.12.GEOGI.12.A — Analyze the impact of Cold War policies around the world (42.9%, down 7.1 points since 2026-27 MP1) [3], F.IF.C.7.B — Graph square root, cube root and piecewise-defined functions (33.3%, up 8.3 points since 2026-27 MP1) [2], and A.REI.A.2 — Solve rational and radical equations in one variable (46.7%, up 26.7 points since 2026-27 MP1) [6]. The latest snapshot is dated 2027-02-12 [1]."),
    ("student progress", "Jane0241 Doe0241 is currently showing mixed progress across various standards, with some areas showing improvement and others showing decline, as indicated by the latest snapshot on 2027-02-12 [1]. The standard F.IF.C.7.B — Graph square root, cube root and piecewise-defined functions has shown an increase from 25.0% to 33.3% [2], while F.BF.B.3 — Identify the effect on a graph of replacing f(x) by f(x) + k, k f(x), f(kx) and f(x + k) has dropped from 100.0% to 42.9% [3]. The standard 6.1.12.GEOGI.12.A — Analyze the impact of Cold War policies around the world has decreased from 50.0% to 42.9% [4], and A.REI.A.2 — Solve rational and radical equations in one variable has improved from 20.0% to 46.7% [5]."),
    ("student progress", "Jane0241 Doe0241 is showing mixed progress across multiple standards, with some areas improving and others declining [1]. The most relevant standards are F.BF.B.3 (42.9%, down 57.1 points since 2026-27 MP1) [4], 6.1.12.GEOGI.12.A (42.9%, down 7.1 points since 2026-27 MP1) [3], F.LE.A.4 (43.8%, up 18.8 points since 2026-27 MP1) [5], and A.REI.A.2 (46.7%, up 26.7 points since 2026-27 MP1) [6]. The latest snapshot is Current (2027-02-12) [1], and no new assessments have been recorded on these standards since 2027-01-29 [4]."),
    ("student progress", "Jane0241 Doe0241 is a grade 11 student with 33 standards across 6 classes, and the latest data is from 2027-02-12 [1]. The most relevant standards include F.BF.B.3, which shows a significant drop from 100.0% to 42.9% [4], F.IF.C.7.B, which has improved from 25.0% to 33.3% [2], A.REI.A.2, which increased from 20.0% to 46.7% [6], and 6.1.12.GEOGI.12.A, which decreased from 50.0% to 42.9% [3]. The scores are cumulative since the first school day, and no new assessments have been added since 2027-01-29 for these standards."),
    ("student reteach", "Jane0241 Doe0241 should review standards related to graphing functions and analyzing Cold War policies, as these areas show the most need for improvement [1]. The standard F.IF.C.7.B — Graph square root, cube root and piecewise-defined functions has a current score of 33.3% [2], and F.BF.B.3 — Identify the effect on a graph of replacing f(x) by f(x) + k, k f(x), f(kx) and f(x + k) has a current score of 42.9% [3]. Additionally, the standard 6.1.12.GEOGI.12.A — Analyze the impact of Cold War policies around the world has a current score of 42.9% [4]. The scores for these standards have not changed since 2027-01-29 [2], indicating a need for focused review and practice."),
    ("student reteach", "Jane0241 Doe0241 should review standards related to graphing functions and analyzing the impact of Cold War policies, as these are areas where her performance is not yet mastered [1]. She should focus on F.IF.C.7.B — Graph square root, cube root and piecewise-defined functions [2], 6.1.12.GEOGI.12.A — Analyze the impact of Cold War policies around the world [6], and F.BF.B.3 — Identify the effect on a graph of replacing f(x) by f(x) + k, k f(x), f(kx) and f(x + k) [10]. Her scores on F.IF.C.7.B are 33.3% [2], on 6.1.12.GEOGI.12.A are 42.9% [6], and on F.BF.B.3 are 42.9% [10], with no new assessments since 2027-01-29 on all three standards."),
]


@pytest.mark.parametrize(("label", "draft"), GOOD)
def test_good_c3_drafts_are_still_answered_with_the_model_text(label, draft):
    out = verify(label, draft)
    assert out["status"] is Status.ANSWERED and out["verify_reason"].startswith("passed"), out["verify_reason"]
    assert draft in out["reply"]


# --- must refuse: the plan's table, one draft per kind, plus real C3 misreadings ---------------------------------
BAD = [
    ("class reteach", "Reteach A.REI.B.3, as only 87.7% of students mastered it [4].",
     "share of students"),                                                     # 87.7% is the average; 18 of 24 = 75.0%
    ("class reteach", "A.REI.B.3 is mastered by 87.7% of students, with 5 near and 1 not yet [4].", "share of students"),
    # (S.ID.B.6's 78.3% is now a true share: one all-or-nothing question, 18 of 23; so the wrong one is A.REI.B.3's)
    ("class reteach", ("This standard is tagged to question Algebra 1 Quiz 2 (Unit 2), question 13, where 87.7% of "
                       "students fully answered correctly [4][5]."), "share of students"),
    ("class summary", "Reteach S.ID.B.6 first: its average is 78.3% (mastered) [2].", "band word"),
    ("class summary", "S.ID.B.6 has 5 students mastered, so it needs attention [2].", "band count"),
    ("class summary", "A.REI.B.3 has an average above 87.7%, which is strong [3].", "comparative"),
    ("student progress", "Jane0241 Doe0241 has improved on 6.1.12.GEOGI.12.A, now at 42.9% [1].", "direction"),
    ("student progress", ("Several standards, including 6.1.12.GEOGI.12.A [3] and 6.1.12.HISTORYUP.11.A [7], have "
                          "shown recent gains, but most standards have not had new assessments since 2027-01-29."),
     "direction"),
]


@pytest.mark.parametrize(("label", "draft", "check"), BAD)
def test_a_misread_number_drops_the_model_text_for_a_code_written_sentence(label, draft, check):
    out = verify(label, draft)
    assert out["status"] is Status.ANSWERED                                  # decision (c): no refusal on screen
    assert out["verify_reason"].startswith("fallback: claim check failed") and check in out["verify_reason"]
    assert draft not in out["reply"] and "Here are the details from the student data for" in out["reply"]
    assert "Details from the student data:" in out["reply"]                  # the code-written table stays
    assert out["citations"][0] == build(label).rows[0].cite_id and "The weakest standard is" in out["reply"]


def test_a_draft_with_an_invented_number_is_still_refused_not_replaced():
    out = verify("class summary", "S.ID.B.6 has an average of 74.0% [2].")
    assert out["status"] is Status.REFUSED


# --- step 1: prevention (labels and prompt) --------------------------------------------------------------------
def test_fact_labels_say_what_each_number_means():
    summary = build("class summary").rows[1].facts
    assert "class average score 78.3% (near)" in summary
    assert any(f.startswith("students by band: 18 mastered, 0 near, 5 not yet (of ") for f in summary)
    question = next(r for r in build("class reteach").rows if r.kind == "question").facts
    assert any(f.endswith("% of students fully right") for f in question)
    trend = build("student progress").rows[1].facts
    assert any(f.startswith("latest score ") for f in trend)


def test_rows_record_the_role_of_each_number():
    row = build("class summary").rows[1]
    assert "score" in row.roles["78.3%"] and "band_count:not yet" in row.roles["5"]
    assert row.bands["78.3%"] == "near"
    q = next(r for r in build("class reteach").rows if r.kind == "question")
    assert any("share_of_students" in roles for roles in q.roles.values())
    t = next(r for r in build("student progress").rows if "GEOGI" in r.title)
    assert t.change == "down"


def test_prompt_says_a_percent_is_a_score_unless_its_line_says_of_students():
    assert "A percent is a score unless its line says 'of students'" in SYSTEM


# --- review fixes (rag-pipeline review of the claim check) -------------------------------------------------------
GOOD_MORE = [
    # contrast sentences: one direction word per code (review 1)
    ("student progress", "She improved on F.IF.C.7.B [2] but dropped on F.BF.B.3 [4]."),
    ("student progress", "There was a decline on F.BF.B.3 [4] and an increase on A.REI.A.2 [6]."),
    ("student progress", "After a gain on F.IF.C.7.B [2], F.BF.B.3 dropped to 42.9% [4]."),
    # copying the new "(of N)" label (review 2)
    ("class summary", "On S.ID.B.6, 18 of 23 students mastered it, with an average of 78.3% [2]."),
    ("class summary", "On S.ID.B.6, 18 out of 23 students have mastered it [2]."),
    # "about" before a code that starts with a digit is not a comparative (review 6)
    ("student reteach", "Jane0241 Doe0241 should review the questions about 6.1.12.GEOGI.12.A [1]."),
]


@pytest.mark.parametrize(("label", "draft"), GOOD_MORE)
def test_correct_phrasings_found_by_the_review_keep_the_model_text(label, draft):
    out = verify(label, draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]


BAD_MORE = [
    ("class reteach", "A.REI.B.3 has a mastery rate of 87.7% [4].", "share of students"),
    ("class reteach", "Only 87.7% of its students mastered A.REI.B.3 [4].", "share of students"),
    ("class reteach", "A.REI.B.3 was mastered by only 87.7% [4].", "share of students"),
    ("class summary", "A.REI.B.3 has an average of at least 87.7% [3].", "comparative"),
    ("student progress", "Her F.BF.B.3 score has improved to 42.9% [4].", "direction"),
]


@pytest.mark.parametrize(("label", "draft", "check"), BAD_MORE)
def test_more_misreadings_found_by_the_review_fall_back(label, draft, check):
    out = verify(label, draft)
    assert out["verify_reason"].startswith("fallback") and check in out["verify_reason"], out["verify_reason"]


def test_the_fallback_sentence_names_the_weakest_line_and_sources_list_the_table_rows():
    """Review 4: a reteach fallback must still say what to reteach, written by code."""
    out = verify("class reteach", BAD[0][1])
    assert "The weakest standard is S.ID.B.6" in out["reply"] and "[2]" in out["reply"]
    sources = out["reply"].split("Sources:")[1]
    assert "[1]" in sources and "[2]" in sources


# --- python review probes (true sentences must keep the model text) ----------------------------------------------
GOOD_PROBES = [
    ("student progress", "Jane0241 Doe0241 improved on A.REI.A.2 but declined on F.BF.B.3 [1][6][4]."),
    ("student progress", "Unlike F.BF.B.3 [4], A.REI.A.2 improved [6]."),
    ("student progress", "F.BF.B.3 dropped to 42.9% [4], a larger decline than F.LE.A.4, which improved [5]."),
    ("student reteach", "She needs to improve on F.BF.B.3 [3] and 6.1.12.GEOGI.12.A [4]."),
    ("student reteach", "These standards need improvement: F.BF.B.3 [3] and 6.1.12.GEOGI.12.A [4]."),
    ("class summary", "On A.REI.B.3, 18 of 24 students mastered the standard [3]."),
    ("class summary", "S.ID.B.6 averages 78.3%, below the 80.0% mastered cut-off, so it is near [2]."),
    ("class summary", "S.ID.B.6 rests on fewer than 3 questions [2]."),
    ("class summary", "S.ID.B.6 has an average of 78.3%, mastered by 18 students [2]."),
    # C3 run 6, student reteach run 2: ", and" starts a new clause, so "dropped" is about F.BF.B.3 only
    ("student reteach", ("Her scores on F.IF.C.7.B were based on 12 questions [2], and her score on F.BF.B.3 "
                         "dropped significantly from 100.0% to 42.9% [10].")),
]


@pytest.mark.parametrize(("label", "draft"), GOOD_PROBES)
def test_review_probes_that_are_true_keep_the_model_text(label, draft):
    out = verify(label, draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]


BAD_PROBES = [
    ("class reteach", "Reteach A.REI.B.3 [1]. Only 87.7% of students mastered A.REI.B.3 [4][5].", "share of students"),
    ("class summary", "A.REI.B.3 has 17 students mastered [3][4].", "band count"),
    ("class reteach", "Only ８７.７％ of students mastered A.REI.B.3 [4].", "share of students"),
    ("class summary", "A.REI.B.3 is at 87.7% — near mastery [3].", "band word"),
    ("student progress", "F.IF.C.7.B went down to 33.3% [2].", "direction"),
]


@pytest.mark.parametrize(("label", "draft", "check"), BAD_PROBES)
def test_review_probes_that_misread_fall_back(label, draft, check):
    out = verify(label, draft)
    assert out["verify_reason"].startswith("fallback") and check in out["verify_reason"], out["verify_reason"]


# --- share of students who mastered, computed by code (owner, 2026-12-04) ------------------------------------------
def test_the_share_of_students_who_mastered_is_a_code_written_fact():
    row = build("class summary").rows[1]                      # S.ID.B.6: 18 of 23 mastered
    assert "78.3% of students mastered (18 of 23)" in row.facts and "share_mastered" in row.roles["78.3%"]
    reteach = next(r for r in build("class reteach").rows if "A.REI.B.3" in r.title)
    assert "75.0% of students mastered (18 of 24)" in reteach.facts


@pytest.mark.parametrize("draft", [
    "Reteach S.ID.B.6, as only 78.3% of students mastered it [2].",             # true: one all-or-nothing question
    "Reteach S.ID.B.6, as only 78.3% of students mastered it with little evidence from one question [1].",
    "A.REI.B.3 was mastered by 75.0% of students [4].",
])
def test_a_true_share_of_students_who_mastered_keeps_the_model_text(draft):
    out = verify("class reteach", draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]
