"""Claim check (docs/studentAnalytics/claim-wording-plan.md): a copied number must also keep its meaning.

Offline: replays the student data POC C3 read (tests/fixtures/c3_student_data.json, synthetic) through the real
evidence builders. Owner decision 2 (c): a draft that fails a claim check is replaced by one code-written sentence;
the notes and the table stay.
"""
import json
from pathlib import Path

import pytest

from orchestrator.state import Intent, State, Status
from orchestrator.student import claims
from orchestrator.student import evidence as ev
from orchestrator.student.fetch import BUILDERS
from orchestrator.student.models import Analytics, StudentRow, StudentRules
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
    ("student progress", "Jane0241 Doe0241 is showing mixed progress across multiple standards, with some areas improving and others declining [1]. The most relevant standards are F.BF.B.3 (42.9%, down 57.1 points since 2026-27 MP1) [4], 6.1.12.GEOGI.12.A (42.9%, down 7.1 points since 2026-27 MP1) [3], F.LE.A.4 (43.8%, up 18.8 points since 2026-27 MP1) [5], and A.REI.A.2 (46.7%, up 26.7 points since 2026-27 MP1) [6]. The latest snapshot is Current (2027-02-12) [1], and no new assessments have been recorded on these standards since 2027-01-29 [4]."),
    ("student progress", "Jane0241 Doe0241 is a grade 11 student with 33 standards across 6 classes, and the latest data is from 2027-02-12 [1]. The most relevant standards include F.BF.B.3, which shows a significant drop from 100.0% to 42.9% [4], F.IF.C.7.B, which has improved from 25.0% to 33.3% [2], A.REI.A.2, which increased from 20.0% to 46.7% [6], and 6.1.12.GEOGI.12.A, which decreased from 50.0% to 42.9% [3]. The scores are cumulative since the first school day, and no new assessments have been added since 2027-01-29 for these standards."),
    ("student reteach", "Jane0241 Doe0241 should review standards related to graphing functions and analyzing Cold War policies, as these areas show the most need for improvement [1]. The standard F.IF.C.7.B — Graph square root, cube root and piecewise-defined functions has a current score of 33.3% [2], and F.BF.B.3 — Identify the effect on a graph of replacing f(x) by f(x) + k, k f(x), f(kx) and f(x + k) has a current score of 42.9% [4]. Additionally, the standard 6.1.12.GEOGI.12.A — Analyze the impact of Cold War policies around the world has a current score of 42.9% [3]. The scores for these standards have not changed since 2027-01-29 [2], indicating a need for focused review and practice."),
    ("student reteach", "Jane0241 Doe0241 should review standards related to graphing functions and analyzing the impact of Cold War policies, as these are areas where her performance is not yet mastered [1]. She should focus on F.IF.C.7.B — Graph square root, cube root and piecewise-defined functions [2], 6.1.12.GEOGI.12.A — Analyze the impact of Cold War policies around the world [3], and F.BF.B.3 — Identify the effect on a graph of replacing f(x) by f(x) + k, k f(x), f(kx) and f(x + k) [4]. Her scores on F.IF.C.7.B are 33.3% [2], on 6.1.12.GEOGI.12.A are 42.9% [3], and on F.BF.B.3 are 42.9% [4], with no new assessments since 2027-01-29 on all three standards."),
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
    ("student reteach", "She needs to improve on F.BF.B.3 [4] and 6.1.12.GEOGI.12.A [3]."),
    ("student reteach", "These standards need improvement: F.BF.B.3 [4] and 6.1.12.GEOGI.12.A [3]."),
    ("class summary", "On A.REI.B.3, 18 of 24 students mastered the standard [3]."),
    ("class summary", "S.ID.B.6 averages 78.3%, below the 80.0% mastered cut-off, so it is near [2]."),
    ("class summary", "S.ID.B.6 rests on fewer than 3 questions [2]."),
    ("class summary", "S.ID.B.6 has an average of 78.3%, mastered by 18 students [2]."),
    # C3 run 6, student reteach run 2: ", and" starts a new clause, so "dropped" is about F.BF.B.3 only
    ("student reteach", ("Her scores on F.IF.C.7.B were based on 12 questions [2], and her score on F.BF.B.3 "
                         "dropped significantly from 100.0% to 42.9% [4].")),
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


# --- claim-check-gaps-plan.md (2026-12-04): negation, step changes, band word first, counts as words -------------
# fixture trends used: F.BF.B.3 [4] 100.0 -> 42.9 -> 42.9 (down, then no change); 6.1.12.HISTORYUP.11.A [7]
# 37.5 -> 36.4 -> 50.0 (overall up: down, then up); 6.1.12.HISTORYCC.8.A [14] 66.7 -> 65.0 -> 66.7 (overall no change)
GAPS_BAD = [
    # gap 1b: a negated base verb is a claim too
    ("student progress", "F.BF.B.3 did not drop [4].", "direction"),
    ("student progress", "F.BF.B.3 didn't decline over the year [4].", "direction"),
    ("student progress", "6.1.12.HISTORYCC.8.A has not stayed the same [14].", "direction"),
    ("student progress", "F.BF.B.3 stayed the same [4].", "direction"),
    # gap 2: a named step is compared with that step
    ("student progress", "F.BF.B.3 improved since 2026-27 MP2 [4].", "direction"),
    ("student progress", "F.BF.B.3 dropped since MP2 [4].", "direction"),
    ("student progress", "6.1.12.HISTORYUP.11.A improved between 2026-27 MP1 and 2026-27 MP2 [7].", "direction"),
    ("student progress", "6.1.12.HISTORYUP.11.A dropped since 2027-01-29 [7].", "direction"),
    # gap 3a: band word before the number
    ("class summary", "S.ID.B.6 is in the mastered range at 78.3% [2].", "band word"),
    ("class summary", "S.ID.B.6 was mastered at 78.3% [2].", "band word"),
    ("class summary", "Its 78.3% puts it in the mastered band [2].", "band word"),
    # gap 3b: a count written as a word
    ("class summary", "Seven students mastered S.ID.B.6 [2].", "band count"),
    ("class summary", "On S.ID.B.6, five students mastered it [2].", "band count"),
]


@pytest.mark.parametrize(("label", "draft", "check"), GAPS_BAD)
def test_gap_misreadings_fall_back(label, draft, check):
    out = verify(label, draft)
    assert out["verify_reason"].startswith("fallback") and check in out["verify_reason"], out["verify_reason"]


GAPS_GOOD = [
    # gap 1a: a negated claim that is true
    ("student progress", "6.1.12.HISTORYCC.8.A has not improved over the year [14]."),
    ("student progress", "F.BF.B.3 has not improved [4]."),
    ("student progress", "F.BF.B.3 did not rise [4]."),
    ("student progress", "6.1.12.HISTORYCC.8.A stayed the same overall [14]."),
    ("student progress", "6.1.12.HISTORYCC.8.A is unchanged since 2026-27 MP1 [14]."),
    ("student reteach", "She needs to improve on F.BF.B.3 [4] and should not fall behind on F.IF.C.7.B [2]."),
    ("student progress", "F.IF.C.7.B has not only improved but is still rising [2]."),
    # gap 2: a true step claim, and the overall change when no step is named
    ("student progress", "6.1.12.HISTORYUP.11.A rose to 50.0% since 2026-27 MP2 [7]."),
    ("student progress", "6.1.12.HISTORYUP.11.A dropped between 2026-27 MP1 and 2026-27 MP2, then rose to 50.0% [7]."),
    ("student progress", "6.1.12.HISTORYUP.11.A improved from 37.5% to 50.0% [7]."),
    ("student progress", "F.BF.B.3 dropped [4] and has not changed since 2026-27 MP2 [4]."),
    ("student progress", "F.BF.B.3 dropped at MP2 [4]."),
    ("student reteach", "The score on F.IF.C.7.B has not changed since 2027-01-29 [2]."),
    # gap 3a: a true band word before the number
    ("class summary", "S.ID.B.6 is in the near range at 78.3% [2]."),
    ("class summary", "A.REI.B.3 is mastered at 87.7% [3]."),
    # gap 3b: true counts as words, and number words that are not counts
    ("class summary", "On S.ID.B.6, 18 of 23 students mastered it [2]."),
    ("class summary", "S.ID.B.6 is based on one question [2]."),
    ("class summary", "On S.ID.B.6, five students are not yet [2]."),
    ("class summary", "S.ID.B.6 is one of the weakest standards [2]."),
]


@pytest.mark.parametrize(("label", "draft"), GAPS_GOOD)
def test_gap_true_sentences_keep_the_model_text(label, draft):
    out = verify(label, draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]


def test_a_wrong_count_of_students_in_words_never_keeps_the_model_text():
    out = verify("class summary", "Nine students mastered S.ID.B.6 [2].")
    assert not out["verify_reason"].startswith("passed"), out["verify_reason"]


def test_the_model_text_shown_keeps_the_words_as_written():
    draft = "S.ID.B.6 is based on one question [2]."
    assert draft in verify("class summary", draft)["reply"]


def test_trend_rows_record_every_point_for_step_checks():
    row = next(r for r in build("student progress").rows if "HISTORYUP" in r.title)
    assert [(p.name, p.date, p.score) for p in row.points] == [
        ("2026-27 MP1", "2026-11-13", "37.5%"), ("2026-27 MP2", "2027-01-29", "36.4%"), ("Current", "2027-02-12", "50.0%")]


def test_prompt_asks_to_name_the_marking_period_of_a_step():
    assert "name both snapshots right after the verb" in SYSTEM


# --- python review of the gap fix (BLOCK): wrong claims that must not pass ------------------------------------------
REVIEW_BAD = [
    # C1: the note's date is not an anchor for an overall claim
    ("student progress", "F.IF.C.7.B has not improved, with nothing new assessed on this standard since 2027-01-29 [2]."),
    ("student progress", "F.BF.B.3 is unchanged over the year, with nothing new assessed since 2027-01-29 [4]."),
    ("student progress", "F.BF.B.3 has not dropped overall, with nothing new assessed since 2027-01-29 [4]."),
    # C2: a step that cannot be read never turns the check off
    ("student progress", "F.BF.B.3 rose from 100.0% at MP1 to 42.9% at MP2 [4]."),
    ("student progress", "6.1.12.HISTORYUP.11.A rose from 37.5% at MP1 to 36.4% at MP2 [7]."),
    ("student progress", "F.BF.B.3 improved, starting at 100.0% in MP1 [4]."),
    ("student progress", "F.IF.C.7.B dropped, after the score of 25.0% at MP1 [2]."),
    ("student progress", "F.BF.B.3 improved between MP2 and MP1 [4]."),
    ("student progress", "F.BF.B.3 improved from MP2 to MP2 [4]."),
    ("student progress", "F.BF.B.3 improved since Current [4]."),
    # C3: an anchor in a describing phrase does not turn an overall claim into a step claim
    ("student progress", "6.1.12.HISTORYUP.11.A declined over the year, scoring 36.4% in MP2 [7]."),
    ("student progress", "6.1.12.HISTORYUP.11.A has dropped since the start of the year, with its lowest score in 2026-27 MP2 [7]."),
    ("student progress", "6.1.12.HISTORYCC.8.A improved over the year, reaching 66.7% at Current [14]."),
    ("student progress", "6.1.12.HISTORYCC.8.A improved over the year and is at 66.7% in the Current snapshot [14]."),
    # C4: a "not" in an earlier phrase does not negate the next verb
    ("student progress", "F.BF.B.3 is not strong and improved over the year [4]."),
    ("student progress", "F.BF.B.3 was not mastered and rose over the year [4]."),
    # H1: "no" before a noun
    ("student progress", "F.BF.B.3 saw no drop [4]."),
    ("student progress", "F.BF.B.3 showed no decline over the year [4]."),
    ("student progress", "6.1.12.HISTORYUP.11.A showed no improvement [7]."),
    ("student progress", "6.1.12.HISTORYUP.11.A made no gains [7]."),
    ("class summary", "No students mastered S.ID.B.6 [2]."),
    ("class summary", "None of the students mastered S.ID.B.6 [2]."),
    # H2: common band-before wordings
    ("class summary", "S.ID.B.6 is mastered with an average of 78.3% [2]."),
    ("class summary", "A.REI.B.3 is near mastery at 87.7% [3]."),
    ("class summary", "Performance on A.REI.B.3 is near mastery with an average of 87.7% [3]."),
    ("class summary", "S.ID.B.6 is mastered, at 78.3% [2]."),
    ("class summary", "S.ID.B.6 is already mastered at 78.3% [2]."),
    ("class summary", "S.ID.B.6 is considered mastered at 78.3% [2]."),
    ("class summary", "S.ID.B.6 counts as mastered at 78.3% [2]."),
    ("class summary", "S.ID.B.6 is in the mastered band, at 78.3% [2]."),
    ("class summary", "Its 78.3% puts S.ID.B.6 in the mastered band [2]."),
    # H3: other "no change" wordings
    ("student progress", "F.IF.C.7.B was steady [2]."),
    ("student progress", "F.IF.C.7.B has been flat [2]."),
    ("student progress", "6.1.12.HISTORYCC.8.A did not stay the same [14]."),
]


@pytest.mark.parametrize(("label", "draft"), REVIEW_BAD)
def test_review_wrong_claims_never_keep_the_model_text(label, draft):
    out = verify(label, draft)
    assert not out["verify_reason"].startswith("passed"), out["verify_reason"]


REVIEW_GOOD = [
    ("student progress", "F.BF.B.3 dropped, with nothing new assessed on this standard since 2027-01-29 [4]."),
    ("student progress", "6.1.12.HISTORYUP.11.A rose overall, despite dropping at MP2 [7]."),
    ("student progress", "After dropping in MP2, 6.1.12.HISTORYUP.11.A improved [7]."),
    ("student progress", "6.1.12.HISTORYUP.11.A dropped from 37.5% at MP1 to 36.4% at MP2 [7]."),
    ("student progress", "F.BF.B.3 dropped between MP2 and MP1 [4]."),
    ("class summary", "A.REI.B.3 has one near-miss question [3]."),
    ("class summary", "No students are near on S.ID.B.6 [2]."),
    ("class summary", "S.ID.B.6 is near mastery with an average of 78.3% [2]."),
]


@pytest.mark.parametrize(("label", "draft"), REVIEW_GOOD)
def test_review_true_sentences_keep_the_model_text(label, draft):
    out = verify(label, draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]


def test_the_reason_quotes_the_negation():
    out = verify("student progress", "F.IF.C.7.B has not improved [2].")
    assert "has not improved" in out["verify_reason"]


# --- rag review of the gap fix (BLOCK) ----------------------------------------------------------------------------
@pytest.mark.parametrize(("label", "draft"), [
    ("student progress", "F.IF.C.7.B dropped from 25.0% in 2026-27 MP1 to 33.3% [2]."),
    ("student progress", "F.IF.C.7.B dropped in 2026-27 MP1 [2]."),
    ("student progress", "F.IF.C.7.B dropped from 25.0% at 2026-27 MP1 to 33.3% at Current [2]."),
    ("student progress", "F.IF.C.7.B dropped since Current [2]."),
])
def test_rag_review_wrong_claims_never_keep_the_model_text(label, draft):
    assert not verify(label, draft)["verify_reason"].startswith("passed")


@pytest.mark.parametrize(("label", "draft"), [
    ("student progress", "F.BF.B.3 dropped from 100.0% to 42.9% with no new assessments since 2027-01-29 [4]."),
    ("student progress", "F.BF.B.3 dropped from 100.0% to 42.9%, with nothing new assessed since 2027-01-29 [4]."),
    ("student progress", ("F.IF.C.7.B improved from 25.0% to 33.3%, although nothing new has been assessed since "
                          "2027-01-29 [2].")),
    ("student progress", "F.IF.C.7.B rose to 33.3% and has stayed there since 2027-01-29 [2]."),
    ("student progress", "F.IF.C.7.B improved to 33.3% in the current snapshot [2]."),
    ("student progress", "In the Current snapshot, F.BF.B.3 shows a drop from 100.0% to 42.9% [4]."),
    ("student progress", "F.IF.C.7.B improved to 33.3% by 2027-02-12 [2]."),
    ("student reteach", "On F.IF.C.7.B she missed three questions [2]."),
    ("student reteach", "She got partial credit on one question [7]."),
    ("class summary", "Two standards need attention, S.ID.B.6 [2] and A.REI.B.3 [3]."),
    ("student progress", "Jane0241 Doe0241 has one standard that is near mastery, HS-ETS1-2 [15]."),
    ("class summary", "On A.REI.B.3, only one student is not yet [3]."),
])
def test_rag_review_true_sentences_keep_the_model_text(label, draft):
    out = verify(label, draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]


# --- C3 run 9 (2026-12-04): the model numbered the standards [2][3][4] in order, but questions sat between them ------
def test_student_reteach_lists_the_standards_first_then_their_questions():
    a = build("student reteach")
    kinds = [r.kind for r in a.rows]
    assert kinds[:4] == ["subject", "trend", "trend", "trend"] and set(kinds[4:]) == {"question"}
    assert [r.ref for r in a.rows] == list(range(1, len(a.rows) + 1))
    weakest = [r.title.split(" — ")[0] for r in a.rows[1:4]]
    tagged = [next(f for f in r.facts if f.startswith("tagged ")).split()[1] for r in a.rows[4:]]
    assert tagged == sorted(tagged, key=weakest.index)            # questions keep the standards' order


def test_c3_run9_citation_slip_draft_is_now_answered():
    draft = ("The standard F.IF.C.7.B has a current score of 33.3% [2], and F.BF.B.3 has a current score of 42.9% [4]. "
             "Additionally, 6.1.12.GEOGI.12.A has a current score of 42.9% [3].")
    assert verify("student reteach", draft)["verify_reason"].startswith("passed")


# --- second review round (python + rag, 2026-12-04) ------------------------------------------------------------------
ROUND2_GOOD = [
    # regressions found in round 2: true text must keep the model text
    ("student progress", "There is no student data on HS-PS2-4 beyond what is shown, and Jane0241 Doe0241 scored 66.7% there [16]."),
    ("student progress", "Jane0241 Doe0241 has no mastered standards in this list; F.BF.B.3 is now at 42.9% [4]."),
    ("student progress", "Jane0241 Doe0241 is one student whose F.BF.B.3 score dropped to 42.9% [4]."),
    ("student progress", "Jane0241 Doe0241 has two near standards, 9.4.12.CI.1 at 62.5% and HS-PS3-2 at 64.0% [12][13]."),
    ("student progress", "She should work on F.BF.B.3 so that her score does not drop further [4]."),
    ("student progress", "To make sure F.BF.B.3 does not drop further, review it [4]."),
    ("class summary", ("S.ID.B.6 has 18 students who are mastered, 0 are near, and 5 are not yet, with an average of "
                       "78.3% (near) [2].")),
    ("class summary", "S.ID.B.6 has 5 students are not yet, at 78.3% average [2]."),
    ("class summary", "S.ID.B.6 is not yet mastered at 78.3% [2]."),
    ("student progress", "F.BF.B.3 hasn\u2019t improved [4]."),
    ("student progress", "F.BF.B.3 has not changed since the second marking period [4]."),
    ("student progress", "F.BF.B.3 has not changed since 2026-27  MP2 [4]."),
    ("student progress", "F.IF.C.7.B is improving [2]."),
    ("student progress", "F.BF.B.3 is a concern, but it has not improved [4]."),
]


@pytest.mark.parametrize(("label", "draft"), ROUND2_GOOD)
def test_round2_true_sentences_keep_the_model_text(label, draft):
    out = verify(label, draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]


ROUND2_BAD = [
    ("student progress", "F.BF.B.3 hasn\u2019t dropped [4]."),                       # curly apostrophe
    ("student progress", "F.BF.B.3 had no new tests, but it improved sharply since 2027-01-29 [4]."),
    ("student progress", "F.BF.B.3 dropped with no recovery since 2026-27 MP2 [4].".replace("dropped", "improved")),
    ("student progress", "F.BF.B.3 is improving [4]."),
    ("student progress", "F.BF.B.3 has been rising since 2026-27 MP1 [4]."),
    ("student progress", "F.IF.C.7.B is declining [2]."),
    ("student progress", "F.IF.C.7.B got worse [2]."),
    ("student progress", "F.IF.C.7.B regressed [2]."),
    ("student progress", "F.BF.B.3 is trending up [4]."),
    ("student progress", "F.BF.B.3 has been stable [4]."),
    ("student progress", "F.BF.B.3 has not gone down [4]."),
    ("student progress", "F.BF.B.3 is a concern, but it has improved [4]."),
    ("student progress", "F.BF.B.3 is at 42.9%; her score improved [4]."),
    ("student progress", "F.BF.B.3 is at 42.9%, and it rose since 2026-27 MP1 [4]."),
    ("class summary", "Seven students mastered S.ID.B.6 [2]."),
]


@pytest.mark.parametrize(("label", "draft"), ROUND2_BAD)
def test_round2_wrong_claims_never_keep_the_model_text(label, draft):
    assert not verify(label, draft)["verify_reason"].startswith("passed")


# "stable" / "steady" is looser than "unchanged": A.APR.B.3 54.5% -> 53.6% (C3 runs 5 and 9: "remains stable at 53.6%")
def test_stable_allows_a_small_change_but_not_a_large_one():
    assert verify("student progress", "A.APR.B.3 remains stable at 53.6% [8].")["verify_reason"].startswith("passed")
    assert verify("student progress", "F.BF.B.3 remained stable [4].")["verify_reason"].startswith("fallback")
    assert verify("student progress", "A.APR.B.3 is unchanged [8].")["verify_reason"].startswith("fallback")


# --- a number or a question credited to the wrong standard (rag review round 2, HIGH 1; owner 2026-12-04) ---------
ATTRIBUTION_BAD = [
    ("student progress", "F.BF.B.3 has a latest score of 33.3% [2]."),             # 33.3% is F.IF.C.7.B's
    ("class summary", "S.ID.B.6 has an average of 87.7% [3]."),                    # S.ID.B.6 is 78.3%
    ("student progress", "A.REI.A.2 is at 43.8% [5]."),                            # 43.8% is F.LE.A.4's
    ("student progress", "F.BF.B.3 is down 8.3 points [4]."),                      # 8.3 points is F.IF.C.7.B's change
    ("student reteach", "On F.BF.B.3 [4], Jane missed Algebra 2 Quiz 2 (Unit 2), question 1 [5]."),
    ("student reteach", "For F.BF.B.3, review U.S. History II Test 3 (Unit 3), question 2 [4][8]."),
]


@pytest.mark.parametrize(("label", "draft"), ATTRIBUTION_BAD)
def test_a_number_or_question_of_another_standard_never_keeps_the_model_text(label, draft):
    out = verify(label, draft)
    assert not out["verify_reason"].startswith("passed"), out["verify_reason"]


ATTRIBUTION_GOOD = [
    ("student progress", "F.IF.C.7.B is at 33.3% [2], and F.BF.B.3 is at 42.9% [4]."),
    ("student progress", "Her lowest scores are 33.3% on F.IF.C.7.B [2] and 42.9% on F.BF.B.3 [4]."),
    ("class summary", "S.ID.B.6 averages 78.3%, below the 80.0% mastered cut-off [2]."),
    ("student reteach", "On F.IF.C.7.B [2], she missed Algebra 2 Quiz 2 (Unit 2), questions 1 and 4 [5][6]."),
    ("student reteach", ("The questions tagged F.IF.C.7.B include Algebra 2 Quiz 2 (Unit 2), question 1 [5], and on "
                         "F.BF.B.3 she missed Algebra 2 Quiz 5 (Unit 2), question 1 [11].")),
]


@pytest.mark.parametrize(("label", "draft"), ATTRIBUTION_GOOD)
def test_numbers_and_questions_of_the_named_standard_keep_the_model_text(label, draft):
    out = verify(label, draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]


# from the replay of saved C3 drafts: true lists, ranges and asides keep the model text; real misattributions do not
@pytest.mark.parametrize(("label", "draft"), [
    ("class summary", ("F.IF.B.4, A.CED.A.1, A.SSE.A.1, and F.LE.A.1 all show mastery with averages of 89.6%, 91.1%, "
                       "92.5%, and 93.8%, respectively [5][6][7][8].")),
    ("class summary", ("Other standards, such as A.REI.B.3, A.REI.3 (earlier code), F.IF.B.4, A.CED.A.1, A.SSE.A.1, and "
                       "F.LE.A.1, are all mastered by most students, with averages ranging from 87.7% to 93.8% "
                       "[3][4][5][6][7][8].")),
    ("class reteach", ("The standard A.REI.3, which is the earlier code of A.REI.B.3, has a class average score of 87.7% "
                       "(mastered) with 70.8% of students mastered (17 of 24) [8].")),
])
def test_replayed_true_lists_ranges_and_asides_keep_the_model_text(label, draft):
    out = verify(label, draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]


@pytest.mark.parametrize(("label", "draft"), [
    ("class summary", ("However, S.ID.B.6 has a class average score of 78.3% (near) [2], and A.REI.B.3 has a lower class "
                       "average score of 78.3% (near) [3].")),                 # C3 run 6: A.REI.B.3 is 87.7%
    ("student progress", ("Scores for standards such as 6.1.12.GEOGI.12.A and 6.1.12.HISTORYUP.11.A show declines of 7.1 "
                          "and 2.1 points respectively since 2026-27 MP1 [3][7].")),   # C3 run 9: HISTORYUP rose
])
def test_replayed_misattributions_never_keep_the_model_text(label, draft):
    assert not verify(label, draft)["verify_reason"].startswith("passed")


# --- third review round (python BLOCK, rag approve with conditions) ------------------------------------------------
@pytest.mark.parametrize(("label", "draft"), [
    ("student reteach", "On F.IF.C.7.B [2] she answered D where the key is B. F.BF.B.3 is at 33.3% [4]."),
    ("student progress", "A.REI.A.2 rose [6], while her score improved on F.BF.B.3 [4]."),
    ("student progress", "A.REI.A.2 went up 26.7 points [6], and her score also rose on F.BF.B.3 [4]."),
    ("student progress", "F.BF.B.3 is the weakest, and F.IF.C.7.B is at 42.9% [2][4]."),
    ("student progress", "F.BF.B.3 has remained stable in recent weeks [4]."),
    ("student progress", "F.BF.B.3 is at 42.9% [4]; its score has stayed steady."),
])
def test_round3_wrong_claims_never_keep_the_model_text(label, draft):
    assert not verify(label, draft)["verify_reason"].startswith("passed")


@pytest.mark.parametrize(("label", "draft"), [
    ("student reteach", "On F.BF.B.3 [4] she answered C where the key is A. F.IF.C.7.B has improved [2]."),
    ("class reteach", ("On question 1 [3] the most common wrong answer was D, not the key C. A.REI.B.3 has 66.7% of "
                       "students fully right on question 13 [5].")),
    ("student progress", "Her score on F.BF.B.3 dropped [4], while her score improved on A.REI.A.2 [6]."),
    ("student progress", "Jane's score fell on F.BF.B.3 [4], but her score rose on A.REI.A.2 [6]."),
    ("student progress", "F.BF.B.3 dropped [4]; her score has improved on A.REI.A.2 [6]."),
    ("student progress", "F.BF.B.3 dropped [4], but the score improved on A.REI.A.2 [6]."),
    ("student reteach", "For F.BF.B.3, review U.S. History II Test 3 (Unit 3), question 2 [4][8].".replace(
        "F.BF.B.3", "6.1.12.GEOGI.12.A").replace("[4][8]", "[3][8]")),
])
def test_round3_true_sentences_keep_the_model_text(label, draft):
    out = verify(label, draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]


# --- falsification F3 (R3, R4): band words in quotes, and a band word before the count -----------------------
# class summary rows: S.ID.B.6 [2] 18 mastered / 0 near / 5 not yet; A.REI.B.3 [3] 18 / 5 / 1; A.REI.3 [4] 17 / 7 / 0
F3_BAD = [
    'A.REI.B.3 has 5 students in the "mastered" band [3].',
    "A.REI.B.3 has 5 students in the ‘not yet’ band [3].",
    "A.REI.B.3 has 5 students in the “not yet” band [3].",
    "A.REI.B.3 has 5 students in the 'mastered' band [3].",
    'A.REI.3 has six students in the "near" band [4].',
    'A.REI.3 has eight students in the "near" band and 0 in the "not yet" band [4].',
    "In the mastered band on S.ID.B.6 there are 0 students [2].",
    "In the near band on A.REI.B.3 there are 18 students [3].",
    "In the not yet band for A.REI.3, there are 7 students [4].",
    "The mastered band on A.REI.3 has 7 students [4].",
    "The near group for A.REI.B.3 has 1 student [3].",
    "In the near band on A.REI.B.3 there are 7 students, as on A.REI.3 [3][4].",     # 7 is A.REI.3's (review F3)
    "Near band on A.REI.B.3: 18 students [3].",
    "The near band on A.REI.B.3 now shows 18 students [3].",
]
F3_GOOD = [
    'A.REI.B.3 has 5 students in the "near" band and 1 student in the "not yet" band [3].',
    "A.REI.B.3 has 18 students in the “mastered” band [3].",
    'A.REI.3 has seven students in the "near" band [4].',
    "In the near band on A.REI.3 there are 7 students [4].",
    "In the not yet band for S.ID.B.6, there are 5 students [2].",
    "The mastered band on S.ID.B.6 has 18 students [2].",
    # review F3: a later count of another band or the class size is not tied to the band word
    "A.REI.B.3 has 5 students in the near band, and the mastered band on A.REI.3 has 17 students [3][4].",
    "The mastered band on S.ID.B.6 is large, while the class has 24 students [1][2].",
]


@pytest.mark.parametrize("draft", F3_BAD)
def test_f3_quoted_or_leading_band_word_with_a_wrong_count_falls_back(draft):
    out = verify("class summary", draft)
    assert out["verify_reason"].startswith("fallback: claim check failed"), out["verify_reason"]
    assert "band count" in out["verify_reason"]


@pytest.mark.parametrize("draft", F3_GOOD)
def test_f3_quoted_or_leading_band_word_with_the_true_count_passes(draft):
    out = verify("class summary", draft)
    assert out["status"] is Status.ANSWERED and out["verify_reason"].startswith("passed"), out["verify_reason"]


# --- falsification F4 (R5): "most / few students <band>" must fit the named standard's band counts -------------
# class summary rows: S.ID.B.6 [2] 18 mastered / 0 near / 5 not yet; A.REI.B.3 [3] 18 / 5 / 1; A.REI.3 [4] 17 / 7 / 0
F4_BAD = [
    "Most students are near mastery on A.REI.B.3 [3].",
    "Most students are not yet at S.ID.B.6 [2].",
    "The majority of students are near mastery on A.REI.3 [4].",
    "Almost all students are not yet at A.REI.B.3 [3].",
    "Only a few students have mastered A.REI.B.3 [3].",
    "A minority of students mastered S.ID.B.6 [2].",
    "Most students are close to mastery on A.REI.3 [4].",          # 7 of 24 near (python review F4)
    "Most students are working toward mastery on A.REI.3 [4].",
]
F4_GOOD = [
    "Most students have mastered S.ID.B.6 [2].",
    "The majority of students have mastered A.REI.B.3 [3].",
    "Only a few students are not yet at A.REI.B.3 [3].",
    "Few students are near mastery on S.ID.B.6 [2].",
    "Most students struggle with S.ID.B.6 [2].",              # F4-a (owner): no band word, left unchecked
    "Most standards are mastered by the class [1].",           # standards, not students
    # python review F4: negation, a band word in a relative clause, a relative clause itself
    "Most students are not near mastery on A.REI.3 [4].",
    "Few students lack mastery on A.REI.3 [4].",
    "Most students who were near last time have mastered A.REI.3 [4].",
    "Most students who have not yet mastered S.ID.B.6 [2] need practice.",
]


@pytest.mark.parametrize("draft", F4_BAD)
def test_f4_most_or_few_students_that_does_not_fit_the_band_counts_falls_back(draft):
    out = verify("class summary", draft)
    assert out["verify_reason"].startswith("fallback: claim check failed"), out["verify_reason"]
    assert "quantifier" in out["verify_reason"]


@pytest.mark.parametrize("draft", F4_GOOD)
def test_f4_most_or_few_students_that_fits_or_has_no_band_word_passes(draft):
    out = verify("class summary", draft)
    assert out["status"] is Status.ANSWERED and out["verify_reason"].startswith("passed"), out["verify_reason"]


# --- owner decision 2 (2026-12-05): "did not reach mastery" = near + not yet; a code between quantifier and band ---
# class summary rows: S.ID.B.6 [2] 18 mastered / 0 near / 5 not yet; A.REI.B.3 [3] 18 / 5 / 1; A.REI.3 [4] 17 / 7 / 0
F4B_BAD = [
    "Most students did not reach mastery on S.ID.B.6 [2].",          # 5 of 23 not mastered
    "Most students have not mastered A.REI.B.3 [3].",                # 6 of 24
    "Most students haven't mastered A.REI.3 [4].",                   # 7 of 24
    "The majority of students lack mastery of S.ID.B.6 [2].",
    "Most students did not master A.REI.B.3 [3].",
    "Most students on A.REI.B.3 are near mastery [3].",              # code between quantifier and band
    "Most students on S.ID.B.6 are not yet there [2].",
    "Only a few students on S.ID.B.6 have mastered it [2].",
    "Most students failed to reach mastery on S.ID.B.6 [2].",        # rag review: "failed to" is a negation
    "Most students were unable to master A.REI.B.3 [3].",
]
F4B_GOOD = [
    "Few students did not reach mastery on S.ID.B.6 [2].",
    "Only a few students have not mastered A.REI.B.3 [3].",
    "Most students on S.ID.B.6 have mastered it [2].",
    "Most students on A.REI.B.3 have mastered it [3].",
    "Most students are not near mastery on A.REI.3 [4].",            # negated near: still skipped
    "Most students who did not reach mastery on S.ID.B.6 [2] need practice.",   # relative clause
    "Few students failed to reach mastery on S.ID.B.6 [2].",          # rag review: true, was a fallback
    # python review: double negation and "not only" are not read; a negation of another verb is not about mastery
    "Most students did not fail to master S.ID.B.6 [2].",
    "Most students never failed to master S.ID.B.6 [2].",
    "Most students have not only mastered S.ID.B.6 [2] but excelled.",
    "Most students did not struggle with S.ID.B.6 mastery [2].",
]


@pytest.mark.parametrize("draft", F4B_BAD)
def test_f4b_negated_mastery_or_code_between_that_does_not_fit_falls_back(draft):
    out = verify("class summary", draft)
    assert out["verify_reason"].startswith("fallback: claim check failed"), out["verify_reason"]
    assert "quantifier" in out["verify_reason"]


@pytest.mark.parametrize("draft", F4B_GOOD)
def test_f4b_negated_mastery_or_code_between_that_fits_passes(draft):
    out = verify("class summary", draft)
    assert out["status"] is Status.ANSWERED and out["verify_reason"].startswith("passed"), out["verify_reason"]



# --- falsification F2 (R2, owner 2026-12-05): a number and a citation belong to their own standard's unit ----------
# A unit runs from a code to the next code in a clause. A clause whose units cannot be read (a list of codes with
# their numbers after it) keeps the old any-code rule (owner F2-a: loose). No alias for earlier codes: A.REI.3 and
# A.REI.B.3 are separate rows with different numbers (planner review).
F2_BAD = [
    ("class summary", ("The class has strong mastery in A.CED.A.1 (87.5% of students mastered [2]), F.LE.A.1 (95.8% of "
                       "students mastered [8]).")),                                  # S2 citation_moved
    ("class summary", "The standard S.ID.B.6 has 78.3% of students mastered [3]."),
    ("class summary", "A.REI.B.3 has 75.0% of students mastered [2]."),
    ("class summary", ("The class shows strong mastery on A.REI.B.3 (95.8% mastered) [7], F.LE.A.1 (95.8% mastered) "
                       "[8].")),                                                     # S2 number_on_other_standard
    ("class summary", "A.REI.B.3 has an average of 89.6% [3] and F.IF.B.4 has 87.7% [5]."),   # swap in one clause
    ("class summary", "A.REI.3 has 75.0% of students mastered [4]."),               # no alias leak
    ("class reteach", "The class should reteach A.REI.B.3, where 75.0% of students mastered it [2]."),
    ("student progress", "F.IF.C.7.B is at 33.3% [4], and F.BF.B.3 is at 42.9% [2]."),
]
F2_GOOD = [
    ("class summary", ("The class is performing best on A.SSE.A.1 with an average of 92.5% [7], F.LE.A.1 with 93.8% [8], "
                       "and A.CED.A.1 with 91.1% [6], all marked as mastered.")),
    ("class summary", "F.IF.B.4, A.CED.A.1, and F.LE.A.1 show 89.6%, 91.1% and 93.8% [5][6][8]."),
    ("class summary", "S.ID.B.6 and A.REI.B.3 have averages of 78.3% and 87.7%, respectively [2][3]."),
    ("class summary", "A.REI.3, the earlier code of A.REI.B.3, has 70.8% of students mastered [4]."),
    ("class summary", "A.REI.B.3 (87.7%) trails F.LE.A.1 (93.8%) [3][8]."),
    ("class summary", "Averages range from 89.6% to 93.8% across F.IF.B.4 and F.LE.A.1 [5][8]."),
    ("class summary", "S.ID.B.6 has 78.3% [2] against 93.8% for F.LE.A.1 [8]."),
    ("class summary", "A.CED.A.1 has 87.5% of students mastered [6], and 95.8% of students mastered F.LE.A.1 [8]."),
]


@pytest.mark.parametrize(("label", "draft"), F2_BAD)
def test_f2_a_number_or_citation_of_another_standards_row_never_keeps_the_model_text(label, draft):
    out = verify(label, draft)
    assert not out["verify_reason"].startswith("passed"), out["verify_reason"]


@pytest.mark.parametrize(("label", "draft"), F2_GOOD)
def test_f2_true_units_lists_and_ranges_keep_the_model_text(label, draft):
    out = verify(label, draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]


# --- owner decision 3 (b), 2026-12-05: a quantifier claim must fit EVERY standard it names, per clause -------------
def _row(ref: int, code: str, mastered: int, near: int, not_yet: int) -> StudentRow:
    roles: dict[str, list[str]] = {}
    for band, n in (("mastered", mastered), ("near", near), ("not yet", not_yet)):
        roles.setdefault(str(n), []).append(f"band_count:{band}")
    return StudentRow(ref=ref, kind="standard", cite_id=f"s:{code}", title=f"{code} — a standard", roles=roles)


MIXED = [StudentRow(ref=1, kind="subject", cite_id="s", title="A class"),
         _row(2, "X.AB.1", 20, 3, 1), _row(3, "Y.CD.2", 6, 8, 10)]


def _claim(sentence: str) -> str | None:
    return claims.check(MIXED, [(sentence, MIXED)])


@pytest.mark.parametrize("sentence", [
    "Most students mastered X.AB.1 and Y.CD.2 [2][3].",
    "Most students have mastered X.AB.1 [2] and Y.CD.2 [3].",
])
def test_decision3_a_quantifier_over_several_standards_must_fit_all_of_them(sentence):
    assert _claim(sentence) is not None


@pytest.mark.parametrize("sentence", [
    "Most students mastered X.AB.1 [2], while Y.CD.2 needs work [3].",
    "Unlike Y.CD.2, most students mastered X.AB.1 [2].",
    "Most students mastered X.AB.1 [2], but most on Y.CD.2 did not [3].",
])
def test_decision3_a_quantifier_is_scoped_to_its_own_clause(sentence):
    assert _claim(sentence) is None, _claim(sentence)


def test_decision3_most_on_a_second_code_did_not_is_checked():
    # rag review example: true for S.ID.B.6 (18 of 23 mastered), false for A.REI.B.3 (18 of 24 mastered)
    out = verify("class summary", "Most students on S.ID.B.6 mastered it [2], but most on A.REI.B.3 did not [3].")
    assert out["verify_reason"].startswith("fallback"), out["verify_reason"]


def test_decision3_a_list_of_mastered_codes_is_checked_whole():
    out = verify("class summary", "Most students mastered A.CED.A.1, F.LE.A.1, and A.SSE.A.1 [6][7][8].")
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]
    assert _claim("Most students mastered X.AB.1, and Y.CD.2 [2][3].") is not None


# C3 run 4 draft once kept as "good": it cites F.BF.B.3 as [3] and 6.1.12.GEOGI.12.A as [4], the other way round.
# Both rows hold 42.9%, so only F2's citation-per-unit rule sees it (falsification F2: a citation slip)
F2_CAUGHT_SLIP = [
    ("student progress", "Jane0241 Doe0241 is currently showing mixed progress across various standards, with some areas showing improvement and others showing decline, as indicated by the latest snapshot on 2027-02-12 [1]. The standard F.IF.C.7.B — Graph square root, cube root and piecewise-defined functions has shown an increase from 25.0% to 33.3% [2], while F.BF.B.3 — Identify the effect on a graph of replacing f(x) by f(x) + k, k f(x), f(kx) and f(x + k) has dropped from 100.0% to 42.9% [3]. The standard 6.1.12.GEOGI.12.A — Analyze the impact of Cold War policies around the world has decreased from 50.0% to 42.9% [4], and A.REI.A.2 — Solve rational and radical equations in one variable has improved from 20.0% to 46.7% [5]."),
]


@pytest.mark.parametrize(("label", "draft"), F2_CAUGHT_SLIP)
def test_f2_a_c3_draft_with_swapped_citations_no_longer_keeps_the_model_text(label, draft):
    out = verify(label, draft)
    assert "citation of another standard" in out["verify_reason"], out["verify_reason"]


# F2, from the S2 rerun: a code named again, an "earlier code of" aside, and a last list item with no code
F2_MORE_BAD = [
    ("class summary", ("Performance on A.REI.B.3 (75.0% mastered) [2] and S.ID.B.6 (78.3% mastered) [2] is slightly "
                       "lower, with little evidence due to fewer than 3 questions assessed for S.ID.B.6.")),
    ("class reteach", ("Additionally, the standard A.REI.3, which is the earlier code of A.REI.B.3, has a class average "
                       "score of 87.7% (mastered), with 70.8% of students mastered (17 of 24) [2].")),
    ("class reteach", "Additionally, S.ID.B.6, the earlier code of A.REI.B.3, has a class average score of 87.7% [8]."),
    ("student reteach", ("On 6.1.12.GEOGI.12.A, she answered incorrectly on U.S. History II Test 3 (Unit 3), question 2 "
                         "[8], question 8 [9], and Algebra 2 Quiz 2 (Unit 2), question 1 [5].")),
]
F2_MORE_GOOD = [
    ("class summary", ("Performance on A.REI.B.3 (75.0% mastered) [3] and S.ID.B.6 (78.3% mastered) [2] is slightly "
                       "lower, with little evidence due to fewer than 3 questions assessed for S.ID.B.6.")),
    ("class reteach", ("Additionally, the standard A.REI.3, which is the earlier code of A.REI.B.3, has a class average "
                       "score of 87.7% (mastered), with 70.8% of students mastered (17 of 24) [8].")),
    ("student reteach", ("On 6.1.12.GEOGI.12.A, she answered incorrectly on U.S. History II Test 3 (Unit 3), question 2 "
                         "[8], question 8 [9], and U.S. History II Test 6 (Unit 3), question 6 [10].")),
]


@pytest.mark.parametrize(("label", "draft"), F2_MORE_BAD)
def test_f2_repeated_codes_asides_and_list_tails_are_checked(label, draft):
    out = verify(label, draft)
    assert not out["verify_reason"].startswith("passed"), out["verify_reason"]


@pytest.mark.parametrize(("label", "draft"), F2_MORE_GOOD)
def test_f2_true_repeated_codes_asides_and_list_tails_keep_the_model_text(label, draft):
    out = verify(label, draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]


# rag review of F2 + decision 3: true phrasings that must keep the model text
@pytest.mark.parametrize(("label", "draft"), [
    ("student progress", "She scored 33.3% in the standard F.IF.C.7.B [2] and 42.9% in the standard F.BF.B.3 [4]."),
    ("student progress", "She scored 33.3% (not yet) on F.IF.C.7.B [2] and 42.9% (not yet) on F.BF.B.3 [4]."),
    ("student progress", "She is at 33.3% on F.IF.C.7.B [2], and at 42.9% on the standard F.BF.B.3 [4]."),
    ("class summary", "Most students are near or mastered on S.ID.B.6 [2] and A.REI.B.3 [3]."),
])
def test_rag_review_f2_true_phrasings_keep_the_model_text(label, draft):
    out = verify(label, draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]


def test_near_or_mastered_counts_both_bands():
    # 20 + 3 of 24 on X; 6 + 8 of 24 on Y: "most near or mastered" is true for X only
    assert _claim("Most students are near or mastered on X.AB.1 [2].") is None
    assert _claim("Most students are near or mastered on Y.CD.2 [3].") is None
    assert _claim("Few students are near or mastered on X.AB.1 [2].") is not None


# python review of F2 + decision 3: the ellipsis with a citation before the verb or several codes; numbers after the
# last code
@pytest.mark.parametrize("draft", [
    "Most students on S.ID.B.6 [2] mastered it, but most on A.REI.B.3 [3] did not.",
    "Most students on S.ID.B.6 [2] mastered it, but most on A.REI.B.3 [3] have not mastered it.",
    "Most students on S.ID.B.6 [2] mastered it, but most on A.REI.B.3 [3] have not.",
    "Most students on S.ID.B.6 [2] mastered it, but most on A.SSE.A.1 and A.REI.B.3 did not [7][3].",
])
def test_python_review_wrong_ellipsis_falls_back(draft):
    out = verify("class summary", draft)
    assert out["verify_reason"].startswith("fallback"), out["verify_reason"]


def test_python_review_numbers_after_the_last_code_are_a_list():
    out = verify("class summary", "A.REI.B.3 [3] and S.ID.B.6 [2] are at 87.7% and 78.3%.")
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]


# C3 rerun on F2 (class reteach run 7): a question of the earlier code (A.REI.3) cited next to the new code
# (A.REI.B.3) is the same standard by the code-written note; numbers stay strict per code (no alias for numbers)
def test_c3_question_of_the_earlier_code_may_be_cited_with_the_new_code():
    draft = ("The standard A.REI.B.3 has a class average score of 87.7% (mastered) [4], but specific questions show "
             "variability, such as Algebra 1 Quiz 2 (Unit 2), question 13 with 66.7% of students fully right [5], and "
             "Algebra 1 Quiz 8 (Unit 4), question 9 with 65.2% of students fully right [9].")
    out = verify("class reteach", draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]
    assert not verify("class reteach", "S.ID.B.6 is weak, see Algebra 1 Quiz 8 (Unit 4), question 9 [9].")[
        "verify_reason"].startswith("passed")


# --- Falsification F5 (R6, R7): "m of n" is a pair of the named standard's row; "from X to Y" is two of that row's
# points in time order (snapshot names, when written, must match too) ---
F5_COUNT_BAD = [
    ("class summary", "S.ID.B.6 has 18 of 24 students mastering it [2]."),              # S2 count_wrong: n is 23
    ("class summary", "A.REI.B.3 [3]: 18 out of 23 students mastered it."),
    ("class summary", "21 of 24 students mastered S.ID.B.6 [2]."),
    ("class summary", "F.LE.A.1 has 95.8% of students mastered (22 of 24) [8]."),
    ("class summary", "On A.REI.B.3, 19 of the 24 students have mastered it [3]."),
    ("class reteach", "On this question, 18 of 24 students were fully right [5]."),
]
F5_COUNT_GOOD = [
    ("class summary", "S.ID.B.6 has 78.3% of students mastered (18 of 23) [2]."),
    ("class summary", "A.REI.B.3 has a class average score of 87.7% with 18 of 24 students mastering it [3]."),
    ("class summary", "18 of 24 students mastered A.REI.B.3 and 5 of 24 are near [3]."),
    ("class summary", "21 of 24 students mastered F.IF.B.4 [5]."),
    ("class summary", "A.CED.A.1 [6] and F.IF.B.4 [5] both have 21 of 24 students mastered."),
    ("class summary", "A.REI.B.3 [3] is one of 7 standards, with 18 of 24 students mastered."),
    ("class reteach", "On this question, 16 of 24 students were fully right [5]."),
    ("class reteach", "Every student, 24 of 24, earned at least partial credit on this question [5]."),
]
F5_PATH_BAD = [
    ("student progress", "F.LE.A.4 went from 43.8% to 25.0% [5]."),                                  # order reversed
    ("student progress", "F.IF.C.7.B went from 25.0% in 2026-27 MP2 to 33.3% in Current [2]."),      # 25.0% was MP1
    ("student progress", "Her score on A.REI.A.2 went 46.7% -> 20.0% [6]."),
    ("student progress", "A.REI.A.2: 2026-27 MP1 46.7% -> Current 20.0% [6]."),
    ("student progress", "Her score went from 33.3% to 25.0% [2]."),
    ("student progress", "F.IF.C.7.B [2] went from 25.0% to 33.3%, and F.LE.A.4 went from 43.8% to 25.0% [5]."),
    ("student progress", "6.1.12.HISTORYUP.11.A moved from 36.4% in 2026-27 MP1 to 50.0% in Current [7]."),
]
F5_PATH_GOOD = [
    ("student progress", ("On F.IF.C.7.B, her score has improved from 25.0% in 2026-27 MP1 to 33.3% in the Current "
                          "snapshot [2].")),
    ("student progress", "F.BF.B.3 dropped from 100.0% in 2026-27 MP1 to 42.9% in 2026-27 MP2 and remained at 42.9% [4]."),
    ("student progress", "F.LE.A.4 rose from 25.0% in 2026-27 MP1 to 43.8% currently [5]."),
    ("student progress", "She improved on 6.1.12.HISTORYUP.11.A from 37.5% to 50.0% [7]."),
    ("student progress", "Her score on A.REI.A.2 went 2026-27 MP1 20.0% -> 2026-27 MP2 46.7% -> Current 46.7% [6]."),
    ("student progress", "F.BF.B.3 dropped from 100.0% to 42.9% [4]."),
    ("student progress", "Her scores range from 20.0% to 54.5% across A.REI.A.2 and A.APR.B.3 [6][8]."),
    ("class summary", "Class averages run from 78.3% to 93.8% across S.ID.B.6 and F.LE.A.1 [2][8]."),
]


@pytest.mark.parametrize(("label", "draft"), F5_COUNT_BAD + F5_PATH_BAD)
def test_f5_wrong_pair_or_path_falls_back(label, draft):
    out = verify(label, draft)
    assert not out["verify_reason"].startswith("passed"), out["verify_reason"]


@pytest.mark.parametrize(("label", "draft"), F5_COUNT_GOOD + F5_PATH_GOOD)
def test_f5_true_pair_or_path_passes(label, draft):
    out = verify(label, draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]


# python + rag review of F5: the band word after a pair, a pair at the end of a sentence, dates as snapshot names,
# "back to", and list subjects ("respectively")
F5_REVIEW_BAD = [
    ("class summary", "A.REI.B.3 has 1 of 24 students mastered [3]."),                  # 1 is the not-yet count
    ("class summary", "All 24 of 24 students mastered F.LE.A.1 [8]."),                  # the all-bands sum
    ("class summary", "S.ID.B.6 [2] has 5 of 23 students mastered."),
    ("class summary", "A.REI.B.3 [3] has 5 of 24 students mastered."),                  # 5 is the near count
    ("class summary", "A.REI.B.3 [3] has 18 of 24 students not yet at mastery."),
    ("class summary", "A.REI.B.3 [3] has 18 of 24 students mastered, and the next best is A.CED.A.1 [6] with 18 of 24."),
    ("class reteach", "On this question, 8 of 24 students were fully right [5]."),      # 8 is the partial count
    ("student progress", "F.LE.A.4 [5] rose from 43.8% on 2026-11-13 to 25.0% on 2027-01-29."),
    ("student progress", "F.LE.A.4 [5] rose from 25.0% in 2026-27 MP1 to 43.8% in 2026-27 MP2 (2027-02-12)."),
    ("student progress", "6.1.12.HISTORYUP.11.A [7] went from 50.0% in Current back to 37.5%."),
]
F5_REVIEW_GOOD = [
    ("class summary", "S.ID.B.6 [2] has 18 of 23 students mastered, and 5 of 23 not yet."),
    ("class summary", "A.REI.B.3 [3] has 5 of 24 students near mastery."),
    ("class summary", "A.REI.B.3 [3] has 1 of 24 students not yet at mastery."),
    ("class summary", "On A.REI.B.3 [3], 24 of 24 students were scored."),
    ("class summary", "A.SSE.A.1 [7] has 95.8% of students mastered (23 of 24)."),
    ("class reteach", "On this question, 8 of 24 students earned partial credit [5]."),
    ("class reteach", "On this question, 24 of 24 students earned at least partial credit [5]."),
    ("student progress", "F.LE.A.4 [5] rose from 25.0% on 2026-11-13 to 43.8% on 2027-01-29."),
    ("student progress", ("Her scores improved on F.IF.C.7.B [2] and F.LE.A.4 [5], from 25.0% to 33.3% and from 25.0% "
                          "to 43.8% respectively.")),
    ("student progress", "F.LE.A.4 [5] and F.IF.C.7.B [2] rose from 25.0% in 2026-27 MP1 to 43.8% and 33.3%."),
]


@pytest.mark.parametrize(("label", "draft"), F5_REVIEW_BAD)
def test_f5_review_wrong_pair_or_path_falls_back(label, draft):
    out = verify(label, draft)
    assert not out["verify_reason"].startswith("passed"), out["verify_reason"]


@pytest.mark.parametrize(("label", "draft"), F5_REVIEW_GOOD)
def test_f5_review_true_pair_or_path_passes(label, draft):
    out = verify(label, draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]


# Live find (class reteach, 2026-12-05; owner approved the fix): a clause or a "Its ..." sentence that names no code is
# about the code named just before it, so its numbers and citations must belong to that standard
CARRY_BAD = [
    "Focus on reteaching A.REI.B.3 [4], and the class average score of 78.3% [2] shows the need.",
    "Reteach A.REI.B.3 [4]; its class average score of 78.3% [2] shows the need.",
    "Reteach A.REI.B.3 [4]. Its class average score is 78.3% [2].",
    "Reteach A.REI.B.3 [4]. This standard has a class average score of 78.3%.",
    "Reteach A.REI.B.3 [4]. The class average score is 78.3% [2].",              # rag review round 2: no opener word
    "Reteach S.ID.B.6 [2]. The class average is 87.7% [4].",
]
CARRY_GOOD = [
    "Reteach A.REI.B.3 [4]. Its class average score is 87.7% [4].",
    "Reteach A.REI.B.3 [4]; the class has 24 students [1].",
    "Reteach A.REI.B.3 [4], and 66.7% of students were fully right on Algebra 1 Quiz 2 (Unit 2), question 13 [5].",
    "Reteach A.REI.B.3 [4]. The class also needs work on S.ID.B.6, with an average of 78.3% [2].",
    "Reteach A.REI.B.3 [4]. The class average on S.ID.B.6 is 78.3% [2].",
    "Reteach A.REI.B.3 [4]. The class average score is 87.7% [4].",
    "A.REI.B.3 has an average of 87.7% [4]. It is higher than the next standard, which has 78.3% [2].",  # python review
    ("A.REI.B.3 has an average of 87.7% [4]. It is hard to say why, but 78.3% of students were fully right on one "
     "question [3]."),
    "Reteach A.REI.B.3 [4]. Both are below mastery, at 87.7% [4] and 78.3% [2].",
]


@pytest.mark.parametrize("draft", CARRY_BAD)
def test_codeless_clause_number_of_another_standard_falls_back(draft):
    out = verify("class reteach", draft)
    assert not out["verify_reason"].startswith("passed"), out["verify_reason"]


@pytest.mark.parametrize("draft", CARRY_GOOD)
def test_codeless_clause_true_text_passes(draft):
    out = verify("class reteach", draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]


# Owner 2026-12-05 (A + B): in 5 of 10 class reteach drafts the model put [1] (the class) after A.REI.B.3 and then gave
# "this standard" the next line's (S.ID.B.6 [2]) numbers. (A) the subject line says which standard sits on which line,
# weakest first; (B) the prompt says [1] is the class or student and a standard is cited only with its own line.
def test_class_reteach_subject_line_lists_the_standards_weakest_first():
    rows = build("class reteach").rows
    assert "standards to reteach, weakest first: S.ID.B.6 [2], A.REI.B.3 [4], A.REI.3 (earlier code) [8]" in rows[0].facts


def test_student_reteach_subject_line_lists_the_standards_weakest_first():
    rows = build("student reteach").rows
    order = ", ".join(f"{r.title.split(' — ')[0]} [{r.ref}]" for r in rows if r.kind == "trend")
    assert f"standards to reteach, lowest latest score first: {order}" in rows[0].facts


@pytest.mark.parametrize("label", ["class summary", "student progress"])
def test_other_questions_get_no_reteach_line(label):
    assert not any("to reteach" in f for f in build(label).rows[0].facts)


def test_prompt_says_line_1_is_the_class_or_student_and_standards_use_their_own_line():
    assert "[1] is the class or the student, never a standard" in SYSTEM
    assert "only with its own line" in SYSTEM
    assert "If a 'standards to reteach' line is present" in SYSTEM     # rag review: not for the other question types


def test_reteach_line_names_the_class_when_a_code_repeats():
    from orchestrator.student.evidence import _reteach_order
    rows = [StudentRow(ref=1, kind="subject", cite_id="s", title="Jane"),
            StudentRow(ref=2, kind="trend", cite_id="a", title="F.IF.C.7.B — x", facts=["class Algebra 2 (2), teacher T"]),
            StudentRow(ref=3, kind="trend", cite_id="b", title="F.IF.C.7.B — x", facts=["class Algebra 1 (3), teacher U"])]
    assert _reteach_order(rows, "lowest latest score first") == (
        "standards to reteach, lowest latest score first: F.IF.C.7.B in class Algebra 2 (2) [2], "
        "F.IF.C.7.B in class Algebra 1 (3) [3]")


def test_reteach_draft_that_follows_the_new_line_passes():
    draft = ("For Algebra 1 (3) [1], start with S.ID.B.6, which has a class average score of 78.3% [2]. "
             "Next is A.REI.B.3, with a class average score of 87.7% [4].")
    out = verify("class reteach", draft)
    assert out["verify_reason"].startswith("passed"), out["verify_reason"]
