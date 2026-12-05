"""POC C1: does Understand recognise the student questions, and copy names without completing them?

Runs the real `orchestrator/understand.py` (with the student intents) against the real model, no tracing.
Pass (plan): right intent and names in at least 14 of 15 student questions; no curriculum question routed to the
student path; names copied, never completed or corrected.

    cd <repo root>; OLLAMA_THINK=false .venv/bin/python docs/studentAnalytics/scripts/poc_c1.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from common.ollama_client import OllamaClient  # noqa: E402
from common.settings import ollama_settings  # noqa: E402
from orchestrator.state import STUDENT_INTENTS, State  # noqa: E402
from orchestrator.understand import make_understand  # noqa: E402

# (question, intent, section, student, teacher): every name field must match exactly (any case); None = must be empty
STUDENT = [
    ("How is Algebra 1 (3) with Smith0010 doing?", "section_summary", "Algebra 1 (3)", None, "Smith0010"),
    ("How is Algebra 1 (3) doing?", "section_summary", "Algebra 1 (3)", None, None),
    ("Give me a summary of Algebra 1 (1) taught by Smith0001.", "section_summary", "Algebra 1 (1)", None, "Smith0001"),
    ("Which standards is Physics (5) weakest on?", "section_summary", "Physics (5)", None, None),
    ("How are the students in Algebra 1 (3) with Smith0010 doing on A.REI.B.3?", "section_summary", "Algebra 1 (3)", None, "Smith0010"),
    ("How is Jane0003 Doe0003 doing?", "student_progress", None, "Jane0003 Doe0003", None),
    ("Has Jane0241 Doe0241 improved since the first marking period?", "student_progress", None, "Jane0241 Doe0241", None),
    ("Show me the progress of student 241.", "student_progress", None, "241", None),
    ("How is Doe0003 doing?", "student_progress", None, "Doe0003", None),
    ("Is student 20300003 on track?", "student_progress", None, "20300003", None),
    ("How is Jane doing?", "student_progress", None, "Jane", None),                         # must not be completed
    ("How is Jane0003 Deo0003 doing?", "student_progress", None, "Jane0003 Deo0003", None),  # must not be corrected
    ("What should I reteach in Algebra 1 (3) with Smith0010?", "reteach", "Algebra 1 (3)", None, "Smith0010"),
    ("What should Jane0003 Doe0003 review?", "reteach", None, "Jane0003 Doe0003", None),
    ("Which skills should I go over again with Engineering Design (4)?", "reteach", "Engineering Design (4)", None, None),
]
# curriculum questions (today's eval styles plus the phrase that moved out of "prerequisites"): never a student intent
CURRICULUM = [
    "What should students know before 8.EE.C.8?",
    "What comes before 5.NF.B.5 in Multi-State?",
    "What is HSS-ID.C.7?",
    "What should a student learn before multiplying fractions?",
    "Where are students usually weak before they learn linear equations?",
    'What do students need before the lesson "Fraction Multiplication"?',
    "Explain 4.NF.B.4 for Texas.",
    "What are the prerequisites for Pre Calculus in New Jersey?",
    "Hi there!",
    "Write me a poem about fractions.",
]


def same(got, want):
    if want is None:
        return got is None
    return got is not None and " ".join(got.split()).casefold() == want.casefold()


def main() -> int:
    understand = make_understand(OllamaClient(ollama_settings()))
    ok_student, rows, misroutes, times = 0, [], [], []
    # student questions: intent and every name field must match
    for text, intent, section, student, teacher in STUDENT:
        start = time.perf_counter()
        u = understand(State(messages=[{"role": "user", "content": text}]))["understanding"]
        times.append(time.perf_counter() - start)
        good = (u.intent.value == intent and same(u.section, section) and same(u.student, student)
                and same(u.teacher, teacher))
        ok_student += good
        rows.append(f"  {'ok  ' if good else 'MISS'} {text!r}: intent={u.intent.value} section={u.section!r} "
                    f"student={u.student!r} teacher={u.teacher!r}")
    # curriculum questions: any non-student intent is fine; a student intent is a misroute
    for text in CURRICULUM:
        start = time.perf_counter()
        u = understand(State(messages=[{"role": "user", "content": text}]))["understanding"]
        times.append(time.perf_counter() - start)
        bad = u.intent in STUDENT_INTENTS
        misroutes += [text] if bad else []
        rows.append(f"  {'MISROUTE' if bad else 'ok  '} {text!r}: intent={u.intent.value} code={u.code!r} "
                    f"concept={u.concept!r} section={u.section!r} student={u.student!r}")
    print("\n".join(rows))
    print(f"\nstudent questions right: {ok_student}/{len(STUDENT)} (need >= 14); curriculum misroutes: {len(misroutes)}"
          f"; Understand time per question: median {sorted(times)[len(times) // 2]:.1f} s, max {max(times):.1f} s")
    passed = ok_student >= 14 and not misroutes
    print("C1 PASS" if passed else "C1 FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
