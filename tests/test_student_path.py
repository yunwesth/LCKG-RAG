"""The student branch end to end with fakes: routing, every end case (C2 design 2.4), code-written notes in the
reply, strict number check (C3), no memory write, and the B slot."""
import json
from datetime import date
from decimal import Decimal as D

import pytest

from common.errors import StudentDataUnavailable
from common.memory import InMemoryTurnMemory
from common.settings import MemorySettings
from orchestrator import progress
from orchestrator.graph import Pipeline
from orchestrator.state import Recalled, Status, TurnIds
from orchestrator.student.models import KgLink, StudentRules
from orchestrator.student.verify import number_tokens
from orchestrator.turn_memory import read_key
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

SNAPS = [Snapshot(name="2026-27 MP1", date=date(2026, 11, 13)), Snapshot(name="2026-27 MP2", date=date(2027, 1, 29)),
         Snapshot(name="Current", date=date(2027, 2, 12))]
CLASS_25 = SectionMatch(class_key="gen:HS1-ALG1:3", name="Algebra 1 (3)", teachers=["John Smith0010"], data_section_id=25)
CLASS_149 = SectionMatch(class_key="gen:HS2-ALG1:3", name="Algebra 1 (3)", teachers=["John Smith0057"], data_section_id=149)
ART = SectionMatch(class_key="gen:ART", name="Studio Art", teachers=["John Smith0090"], data_section_id=None)
JANE = StudentMatch(id=3, first_name="Jane0003", last_name="Doe0003", grade_level=9)


class FakeData:
    def __init__(self, fail=False):
        self.fail, self.calls = fail, []

    def _log(self, *a):
        self.calls.append(a)
        if self.fail:
            raise StudentDataUnavailable("OperationalError")

    def snapshots(self):
        self._log("snapshots")
        return SNAPS

    def find_sections(self, name, *, teacher=None):
        self._log("find_sections", name, teacher)
        found = {"algebra 1 (3)": [CLASS_25, CLASS_149], "studio art": [ART]}.get(name.lower(), [])
        return [m for m in found if teacher is None or any(teacher.lower() in t.lower() for t in m.teachers)]

    def find_students(self, text, *, cap):
        self._log("find_students", text, cap)
        if text.lower() == "jane0003 doe0003":
            return StudentLookup(outcome="one", matches=[JANE], total=1)
        if text.lower() == "jane000":
            return StudentLookup(outcome="several", total=2, matches=[JANE, JANE.model_copy(update={"id": 4})])
        if text.lower() == "jane":
            return StudentLookup(outcome="too_many", total=960)
        return StudentLookup(outcome="none")

    def section_summary(self, data_section_id, *, snapshot):
        self._log("section_summary", data_section_id, snapshot)
        return SectionSummary(standards=[
            StandardScores(code="S.ID.B.6", description="Represent data on two quantitative variables",
                           scores=[D("0.5"), D(1), D("0.85")], questions=1, last_assessed=date(2026, 11, 2)),
            StandardScores(code="A.REI.B.3", description="Solve linear equations", scores=[D("0.9"), D("0.8"), D(1)],
                           questions=11, last_assessed=date(2026, 12, 25)),
            StandardScores(code="A.REI.3", description="Solve linear equations (earlier code)",
                           scores=[D("0.9"), D("0.85"), D(1)], questions=3, last_assessed=date(2026, 12, 25)),
        ])

    def student_trend(self, student_id):
        self._log("student_trend", student_id)
        pts = [TrendPoint(snapshot=s, score=D(v)) for s, v in zip(SNAPS, ("0.857", "0.917", "0.917"), strict=True)]
        return StudentTrend(standards=[StandardTrend(code="A.CED.A.1", description="Create equations", section_id=25,
                                                     section_name="Algebra 1 (3)", teacher="Smith0010", points=pts,
                                                     questions=7, last_assessed=date(2027, 1, 20))])

    def missed_questions(self, data_section_id, code, *, snapshot, limit):
        self._log("missed_questions", data_section_id, code)
        return MissedQuestions(code=code, questions=11, items=[QuestionStat(
            assessment="Algebra 1 Quiz 2 (Unit 2)", assessment_date=date(2026, 10, 14), question=13, key="Full credit",
            students=24, full=16, partial=8)])

    def student_missed_questions(self, student_id, section_id, code, *, snapshot, limit):
        self._log("student_missed_questions", student_id, section_id, code)
        return MissedQuestions(code=code, questions=7, items=[])


class FakeChat:
    """Understand gets the JSON; the summary call gets `answer`."""

    def __init__(self, understanding, answer="Algebra 1 (3) is weakest on S.ID.B.6 at 78.3% [1][2], which rests on little evidence [2]."):
        self.understanding, self.answer, self.prompts = understanding, answer, []

    def chat(self, messages, *, schema=None):
        self.prompts.append(messages)
        if schema is not None:
            full = {"intent": "unsupported", "concept": None, "code": None, "jurisdiction": None,
                    "section": None, "student": None, "teacher": None}
            return json.dumps({**full, **self.understanding})
        return self.answer


class NoKG:
    def __getattr__(self, name):
        raise AssertionError(f"the KG must not be used for student questions ({name})")


def ask(understanding, text, data=None, answer=None, **kw):
    chat = FakeChat(understanding, **({"answer": answer} if answer else {}))
    rules = kw.pop("rules", StudentRules(min_class_size=3))   # the fake classes have 3 students (owner minimum is 5)
    pipe = Pipeline(chat, NoKG(), student=data if data is not None else FakeData(), student_rules=rules, **kw)
    return pipe.run([{"role": "user", "content": text}]), chat


SUMMARY_Q = "How is Algebra 1 (3) with Smith0010 doing?"
SUMMARY_U = {"intent": "section_summary", "section": "Algebra 1 (3)", "teacher": "Smith0010"}


def test_section_summary_is_answered_with_notes_table_and_sources():
    state, chat = ask(SUMMARY_U, SUMMARY_Q)
    assert state.status is Status.ANSWERED, state.verify_reason
    reply = state.reply
    assert reply.startswith("Note: Scores are cumulative since the first school day, up to Current (2027-02-12).")
    assert "A.REI.3 is the earlier code of A.REI.B.3" in reply
    assert "Details from the student data:" in reply and "little evidence: fewer than 3 questions" in reply
    assert "Sources:\n[1] Algebra 1 (3), teacher John Smith0010\n[2] S.ID.B.6" in reply
    assert reply.endswith("Student data: synthetic nv-live, snapshot Current (2027-02-12)")
    assert state.citations == ["section:25", "section:25/std:S.ID.B.6"]
    assert "[2] (standard) S.ID.B.6" in chat.prompts[-1][1]["content"]   # the model saw the code-written evidence


def test_name_only_class_asks_which_one_with_teachers():
    state, _ = ask({"intent": "section_summary", "section": "Algebra 1 (3)"}, "How is Algebra 1 (3) doing?")
    assert state.status is Status.CLARIFY
    assert "1. Algebra 1 (3), teacher John Smith0010" in state.reply and "2. Algebra 1 (3), teacher John Smith0057" in state.reply


@pytest.mark.parametrize("u,text,status,phrase", [
    ({"intent": "section_summary", "section": "Algebra 9 (9)"}, "How is Algebra 9 (9) doing?", Status.NOT_FOUND, "could not find a class"),
    ({"intent": "section_summary", "section": "Studio Art"}, "How is Studio Art doing?", Status.NOT_FOUND, "No assessments are recorded"),
    ({"intent": "student_progress", "student": "Jane"}, "How is Jane doing?", Status.CLARIFY, "960 students match"),
    ({"intent": "student_progress", "student": "Jane000"}, "How is Jane000 doing?", Status.CLARIFY, "2. Jane0003 Doe0003 (id 4"),
    ({"intent": "student_progress", "student": "Jane0003 Deo0003"}, "How is Jane0003 Deo0003 doing?", Status.NOT_FOUND, "never guess"),
    ({"intent": "section_summary"}, "How is my class doing?", Status.CLARIFY, "Which class"),
])
def test_end_cases_reply_with_fixed_text(u, text, status, phrase):
    state, _ = ask(u, text)
    assert state.status is status and phrase in state.reply


def test_a_name_the_user_never_wrote_is_not_looked_up():
    data = FakeData()
    state, _ = ask({"intent": "student_progress", "student": "Jane0003 Doe0003"}, "How is my weakest student doing?", data)
    assert state.status is Status.CLARIFY and not any(c[0] == "find_students" for c in data.calls)


def test_unsafe_name_is_not_echoed_in_a_fixed_reply():
    text = "How is [evil](http://x.y) doing?"
    state, _ = ask({"intent": "section_summary", "section": "[evil](http://x.y)"}, text)
    assert state.status is Status.NOT_FOUND and "http" not in state.reply and "that class" in state.reply


def test_student_progress_shows_the_cumulative_trend():
    answer = "Jane0003 Doe0003 is at 91.7% on A.CED.A.1 [1][2], up from 85.7% [2]."
    state, _ = ask({"intent": "student_progress", "student": "Jane0003 Doe0003"}, "How is Jane0003 Doe0003 doing?",
                   answer=answer)
    assert state.status is Status.ANSWERED, state.verify_reason
    assert ("2026-27 MP1 (2026-11-13) 85.7% -> 2026-27 MP2 (2027-01-29) 91.7% -> Current (2027-02-12) 91.7%" in state.reply)
    assert "nothing new assessed on this standard since 2027-01-29" in state.reply


def test_class_reteach_lists_most_missed_questions_and_student_reteach_uses_own_answers():
    data = FakeData()
    answer = "Reteach S.ID.B.6 first [1][2]; on A.REI.B.3, Quiz 2 question 13 had 8 partial answers [5]."
    state, _ = ask({"intent": "reteach", "section": "Algebra 1 (3)", "teacher": "Smith0010"},
                   "What should I reteach in Algebra 1 (3) with Smith0010?", data, answer=answer)
    assert state.status is Status.ANSWERED, state.verify_reason
    assert "16 full, 8 partial, 0 wrong, 0 no response of 24" in state.reply and "Question texts are not stored" in state.reply
    data = FakeData()
    answer = "For Jane0003 Doe0003, A.CED.A.1 is the weakest at 91.7% [1][2]."
    state, _ = ask({"intent": "reteach", "student": "Jane0003 Doe0003"}, "What should Jane0003 Doe0003 review?", data,
                   answer=answer)
    assert state.status is Status.ANSWERED, state.verify_reason
    assert ("student_missed_questions", 3, 25, "A.CED.A.1") in data.calls


@pytest.mark.parametrize("answer,reason", [
    ("Algebra 1 (3) is weakest on S.ID.B.6 at 74.0% [1][2].", "number not in the evidence: 74.0%"),   # planted wrong number
    ("Algebra 1 (3) is weakest on S.ID.B.6 at 75% [1][2].", "number not in the evidence: 75%"),       # rounded
    ("Algebra 1 (3) has 4 weak standards, led by S.ID.B.6 [1][2].", "number not in the evidence: 4"),  # invented count
    ("Algebra 1 (3) is weakest on S.ID.B.7 [1][2], so revisit it soon.", "standard code is not in the evidence"),
    ("Algebra 1 (3) is weakest on S.ID.B.6 [1][9], so revisit it soon.", "citation points at no row"),
    ("Algebra 1 (3) is weakest on S.ID.B.6 [1][2], see http://x.y for more.", "contains a link"),
    ("Algebra 1 (3) is weakest on S.ID.B.6, so revisit it soon.", "no citation"),
])
def test_verify_refuses_bad_summaries(answer, reason):
    state, _ = ask(SUMMARY_U, SUMMARY_Q, answer=answer)
    assert state.status is Status.REFUSED and reason in state.verify_reason, state.verify_reason


def test_reasoning_blocks_are_stripped_before_verify():
    state, _ = ask(SUMMARY_U, SUMMARY_Q, answer="<think>74%?</think> Algebra 1 (3) is weakest on S.ID.B.6 [1][2]. <think>more")
    assert state.status is Status.ANSWERED and "think" not in state.reply and "74%" not in state.reply


def test_refusal_names_the_student_data():
    state, _ = ask(SUMMARY_U, SUMMARY_Q, answer="It is at 74.0% [1][2] on S.ID.B.6 overall.")
    assert state.status is Status.REFUSED and "student data" in state.reply


def test_a_right_number_in_the_wrong_place_is_not_caught_by_the_check():
    """Known limit (C2 design 4): "3" is in the evidence ("3 students"), so this passes; C3 measures it."""
    state, _ = ask(SUMMARY_U, SUMMARY_Q, answer="Algebra 1 (3) has 3 weak standards, led by S.ID.B.6 [1][2].")
    assert state.status is Status.ANSWERED


def test_number_tokens_skip_codes_names_and_citations():
    text = "Jane0003 is at 78.3% on A.REI.B.3 and HS-ETS1-2 [2], 24 students, since 2027-01-29 (2026-27 MP1)."
    assert number_tokens(text) == {"78.3%", "24", "2027-01-29", "2026-27"}


def test_database_outage_is_a_safe_refusal():
    state, _ = ask(SUMMARY_U, SUMMARY_Q, FakeData(fail=True))
    assert state.status is Status.REFUSED and "unavailable" in state.verify_reason


def test_without_student_data_the_question_gets_not_connected():
    chat = FakeChat(SUMMARY_U)
    state = Pipeline(chat, NoKG()).run([{"role": "user", "content": SUMMARY_Q}])
    assert state.status is Status.UNSUPPORTED and "not connected" in state.reply


def test_student_answers_are_never_stored_in_turn_memory():
    """After a remembered KG answer, a student question takes the normal route (follow-up action "none") and must
    not carry the old KG chain forward under its reply (C2 design 5.4)."""
    memory = InMemoryTurnMemory(max_entries=10, ttl_s=60)
    msgs = [{"role": "user", "content": "What comes before 8.EE.C.8?"},
            {"role": "assistant", "content": "Students need 8.EE.C.7 first [1][2]."},
            {"role": "user", "content": SUMMARY_Q}]
    memory.put(read_key(msgs), Recalled(turns=[TurnIds(target_id="n1", refs={1: "n1"})]).model_dump(mode="json"))
    pipe = Pipeline(FakeChat(SUMMARY_U), NoKG(), student=FakeData(), memory=memory,
                    memory_settings=MemorySettings(_env_file=None), student_rules=StudentRules(min_class_size=3))
    state = pipe.run(msgs)
    assert state.status is Status.ANSWERED, state.verify_reason
    assert len(memory._items) == 1   # only the earlier entry; nothing was written for the student reply


def test_progress_lines_for_the_student_branch():
    lines = []
    chat = FakeChat(SUMMARY_U)
    Pipeline(chat, NoKG(), student=FakeData(), student_rules=StudentRules(min_class_size=3)).run(
        [{"role": "user", "content": SUMMARY_Q}], on_progress=lines.append)
    assert lines == [progress.START, "Looking up the class or student in the student data…",
                     "Found Algebra 1 (3), teacher John Smith0010. Reading the mastery data…", "Writing the summary…",
                     "Checking every number against the data…"]


def test_curriculum_questions_still_take_the_kg_path():
    class KG(NoKG):
        def find_standard_by_code(self, code, *, jurisdiction=None, limit=None):
            raise RuntimeError("kg reached")
    data = FakeData()
    chat = FakeChat({"intent": "prerequisites", "code": "8.EE.C.8"})
    state = Pipeline(chat, KG(), student=data).run([{"role": "user", "content": "What comes before 8.EE.C.8?"}])
    assert state.status is Status.REFUSED and data.calls == []   # it went to the KG (which failed), not the student data


def test_b_slot_link_kg_fills_rows_when_a_linker_is_given():
    class Linker:
        def link(self, codes):
            return {"S.ID.B.6": [KgLink(code="8.SP.A.1", title="Construct scatter plots")]}
    state, _ = ask(SUMMARY_U, SUMMARY_Q, linker=Linker())
    assert state.status is Status.ANSWERED and "KG: 8.SP.A.1 Construct scatter plots" in state.reply


def test_a_curriculum_question_with_a_code_and_no_named_student_stays_on_the_kg_path():
    """Review H1: "A student is struggling with 4.G.A.3 ..." must reach the KG even if the model says reteach."""
    class KG(NoKG):
        def find_standard_by_code(self, code, *, jurisdiction=None, limit=None):
            raise RuntimeError("kg reached")
    data = FakeData()
    chat = FakeChat({"intent": "reteach", "code": "4.G.A.3", "jurisdiction": "Multi-State"})
    text = "A student is struggling with 4.G.A.3 in Multi-State. What should they have learned earlier?"
    state = Pipeline(chat, KG(), student=data).run([{"role": "user", "content": text}])
    assert data.calls == [] and state.status is Status.REFUSED   # the KG was asked (and failed), not the student data


def test_a_student_question_with_a_code_and_a_named_class_takes_the_student_path():
    state, _ = ask({**SUMMARY_U, "code": "A.REI.B.3"}, SUMMARY_Q + " On A.REI.B.3?")
    assert state.status is Status.ANSWERED, state.verify_reason


# --- review fixes: number check (RAG H2, M3), markdown and links (security M3) --------------------------
@pytest.mark.parametrize("answer", [
    "Algebra 1 (3) is weakest on S.ID.B.6, at 74.0%of students [1][2].",           # number glued to letters
    "Algebra 1 (3) is weakest on S.ID.B.6, in the 45percent band [1][2].",
    "Algebra 1 (3) is weakest on S.ID.B.6 at ７４.0% [1][2].",                       # full-width digits
    "Algebra 1 (3) dropped nineteen points on S.ID.B.6 [1][2].",                     # a number written as a word
])
def test_numbers_hidden_in_words_or_odd_digits_are_refused(answer):
    state, _ = ask(SUMMARY_U, SUMMARY_Q, answer=answer)
    assert state.status is Status.REFUSED, answer


def test_a_number_from_another_row_in_the_same_sentence_is_refused():
    # 91.7% is A.REI.3's average (row [4]), not S.ID.B.6's (row [2])
    state, _ = ask(SUMMARY_U, SUMMARY_Q, answer="Algebra 1 (3) is weakest on S.ID.B.6 at 91.7% [1][2].")
    assert state.status is Status.REFUSED and "cited in its sentence" in state.verify_reason


def test_numbers_of_all_rows_cited_in_the_sentence_are_allowed():
    state, _ = ask(SUMMARY_U, SUMMARY_Q, answer="Algebra 1 (3) is weakest on S.ID.B.6 at 78.3%, then A.REI.B.3 at 90.0% [1][2][3].")
    assert state.status is Status.ANSWERED, state.verify_reason


@pytest.mark.parametrize("answer", [
    "Algebra 1 (3) is weakest on S.ID.B.6 [1][2]. ![x](//evil.example/p.png)",
    "Algebra 1 (3) is weakest on S.ID.B.6 [1][2], see [here](//evil.example).",
    "Algebra 1 (3) is weakest on S.ID.B.6 [1][2], details at evil-site.com today.",
    "Algebra 1 (3) is weakest on S.ID.B.6 [1][2] <img src=x>.",
])
def test_markdown_links_images_and_bare_domains_are_refused(answer):
    state, _ = ask(SUMMARY_U, SUMMARY_Q, answer=answer)
    assert state.status is Status.REFUSED and "link or markup" in state.verify_reason


def test_an_arrow_copied_from_a_trend_line_is_allowed():
    answer = "Jane0003 Doe0003 went 85.7% -> 91.7% on A.CED.A.1 [1][2]."
    state, _ = ask({"intent": "student_progress", "student": "Jane0003 Doe0003"}, "How is Jane0003 Doe0003 doing?",
                   answer=answer)
    assert state.status is Status.ANSWERED, state.verify_reason


def test_per_period_wording_is_refused_because_scores_are_cumulative():
    state, _ = ask(SUMMARY_U, SUMMARY_Q, answer="This marking period Algebra 1 (3) is weakest on S.ID.B.6 [1][2].")
    assert state.status is Status.REFUSED and "cumulative" in state.verify_reason


def test_notes_of_cited_rows_are_shown_right_after_the_summary():
    state, _ = ask(SUMMARY_U, SUMMARY_Q)
    draft_end = state.reply.index("Details from the student data:")
    cited = state.reply[:draft_end]
    assert ("Notes on the lines cited above:\n- [2] nothing new assessed on this standard since 2027-01-29\n"
            "- [2] little evidence: fewer than 3 questions") in cited


def test_a_teacher_that_matches_no_class_lists_the_real_teachers_instead_of_not_found():
    """Review M3: "Algebra 1 (3) with Mr. Smith" must not say the class does not exist."""
    state, _ = ask({**SUMMARY_U, "teacher": "Mr. Smith"}, "How is Algebra 1 (3) with Mr. Smith doing?")
    assert state.status is Status.CLARIFY and "Smith0010" in state.reply and "Smith0057" in state.reply


def test_an_invented_code_that_starts_with_a_digit_is_refused():
    state, _ = ask(SUMMARY_U, SUMMARY_Q, answer="Algebra 1 (3) is weakest on 7.EE.C.8 [1][2].")
    assert state.status is Status.REFUSED and "code" in state.verify_reason


def test_a_named_standard_with_its_own_number_passes_even_if_the_citation_is_a_neighbouring_line():
    """C3 run 3: the model names S.ID.B.6 and its 78.3% but cites [1]; the number is bound to the named standard."""
    state, _ = ask(SUMMARY_U, SUMMARY_Q, answer="Reteach S.ID.B.6 first, since its average is 78.3% [1].")
    assert state.status is Status.ANSWERED, state.verify_reason


def test_a_date_from_a_row_note_is_allowed_in_a_sentence_without_citation():
    answer = ("Jane0003 Doe0003 is at 91.7% on A.CED.A.1 [1][2]. Nothing new was assessed on it since 2027-01-29.")
    state, _ = ask({"intent": "student_progress", "student": "Jane0003 Doe0003"}, "How is Jane0003 Doe0003 doing?",
                   answer=answer)
    assert state.status is Status.ANSWERED, state.verify_reason


# --- owner decision 2026-12-04: a class with fewer than 5 students gets no class summary, only a fixed note ---------
@pytest.mark.parametrize(("understanding", "text"), [
    (SUMMARY_U, SUMMARY_Q),
    ({"intent": "reteach", "section": "Algebra 1 (3)", "teacher": "Smith0010"},
     "What should I reteach in Algebra 1 (3) with Smith0010?"),
])
def test_a_class_below_the_minimum_size_gets_a_fixed_note_and_no_numbers(understanding, text):
    state, chat = ask(understanding, text, rules=StudentRules())            # default minimum: 5; the fake class has 3
    assert state.status is Status.REFUSED and state.verify_reason == "class below the minimum size"
    assert "fewer than 5 students" in state.reply and "Algebra 1 (3), teacher John Smith0010" in state.reply
    assert "one student" not in state.reply      # owner: the note does not point to rebuilding the class per student
    assert not number_tokens(state.reply) - {"1", "3", "5", "0010"}         # no score, count or table from the data
    assert "%" not in state.reply and "Sources:" not in state.reply
    assert len(chat.prompts) == 1                                             # Understand only: the model never sees it


def test_a_class_at_the_minimum_size_is_summarised():
    state, _ = ask(SUMMARY_U, SUMMARY_Q, rules=StudentRules(min_class_size=3))
    assert state.status is Status.ANSWERED, state.verify_reason


def test_a_single_student_is_still_answered_whatever_the_class_size():
    state, _ = ask({"intent": "student_progress", "student": "Jane0003 Doe0003"}, "How is Jane0003 Doe0003 doing?",
                   answer="Jane0003 Doe0003 is at 91.7% on A.CED.A.1 [1][2], up from 85.7% [2].", rules=StudentRules())
    assert state.status is Status.ANSWERED, state.verify_reason


# --- owner decision 2026-12-04: class summaries say "nothing new assessed since ..." -------------------------------
def test_class_summary_rows_carry_the_nothing_new_note():
    state, chat = ask(SUMMARY_U, SUMMARY_Q)
    # S.ID.B.6 was last assessed 2026-11-02, before MP2 (2027-01-29); the note reaches the model and the reply
    assert "nothing new assessed on this standard since 2027-01-29" in chat.prompts[-1][1]["content"]
    assert "nothing new assessed on this standard since 2027-01-29" in state.reply


@pytest.mark.parametrize("name", ["www.example.com", "evil-site.com", "Algebra.io (3)"])
def test_a_web_address_as_a_name_is_never_echoed(name):
    """Security review L1: '.' is an allowed name character, so a bare web address must still be refused (Open WebUI
    may turn it into a link)."""
    from orchestrator.student.messages import safe
    assert safe(name, "that class") == "that class"
    assert safe("Algebra 1 (3)", "that class") == "Algebra 1 (3)" and safe("Jane0003 Doe0003", "x") == "Jane0003 Doe0003"


# falsification R1: a draft that names a G.CO / G.IO code was refused as "link or markup"
@pytest.mark.parametrize("text", ["weak on G.CO.B.6 [2]", "G.IO.A.1 and HSG.CO.D.12 [3]", "G.IO.A.1 at 50.0% [2]"])
def test_draft_markup_check_does_not_flag_standard_codes(text):
    from orchestrator.student import verify
    assert not verify.has_link_or_markup(text)


@pytest.mark.parametrize("text", ["see evil.co today", "evil.com/path", "evil.co.uk"])
def test_draft_markup_check_still_flags_bare_domains(text):
    from orchestrator.student import verify
    assert verify.has_link_or_markup(text)


# owner decision 1: hosts with a digit label are links in a draft too; codes in a sentence are not
@pytest.mark.parametrize("text", ["see evil.com.9 today", "evil.net.a1.ru", "site.org.2024", "visit site.com.B.6"])
def test_draft_markup_check_flags_hosts_with_a_digit_label(text):
    from orchestrator.student import verify
    assert verify.has_link_or_markup(text)


@pytest.mark.parametrize("text", ["The class is weak on G.CO.B.6 [2].", "G.CO.A.1, G.CO.B.6 and G.IO.A.1 [2][3].",
                                  "Review (G.CO.B.6) first [2]."])
def test_draft_markup_check_keeps_sentences_with_codes(text):
    from orchestrator.student import verify
    assert not verify.has_link_or_markup(text)

