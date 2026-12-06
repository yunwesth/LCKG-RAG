"""POC P4 (charts/chart-poc-plan.md): do chart words in the question shake the real Understand step?
Runs the real orchestrator/understand.py against the real model (needs Ollama; never alongside other Ollama use):
    OLLAMA_THINK=false .venv/bin/python charts/scripts/poc_p4_run.py
Sets: A) 15 class questions + a pie request (pass: >= 14/15 right intent, class and teacher), B) the same 15
without the pie words (baseline, recorded), C) 5 student questions + pie (recorded), D) 10 curriculum questions with
chart words (pass: 0 routed to the student path). If A fails, the same set is rerun with the detector's pie
sentences removed by code (the mitigation named in the plan)."""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

from common.ollama_client import OllamaClient  # noqa: E402
from common.settings import ollama_settings  # noqa: E402
from orchestrator.state import STUDENT_INTENTS, State  # noqa: E402
from orchestrator.understand import make_understand  # noqa: E402
from poc_detector import classify  # noqa: E402

# (question, intent, section, teacher); the last five name a standard
CLASS_QUESTIONS = [
    ("How is Algebra 1 (3) with Smith0010 doing?", "section_summary", "Algebra 1 (3)", "Smith0010"),
    ("How is Algebra 1 (3) doing?", "section_summary", "Algebra 1 (3)", None),
    ("Give me a summary of Algebra 1 (1) taught by Smith0001.", "section_summary", "Algebra 1 (1)", "Smith0001"),
    ("Which standards is Physics (5) weakest on?", "section_summary", "Physics (5)", None),
    ("What should I reteach in Algebra 1 (3) with Smith0010?", "reteach", "Algebra 1 (3)", "Smith0010"),
    ("Which skills should I go over again with Engineering Design (4)?", "reteach", "Engineering Design (4)", None),
    ("How is Engineering Design (4) doing overall?", "section_summary", "Engineering Design (4)", None),
    ("How are my students in Physics (5) doing?", "section_summary", "Physics (5)", None),
    ("What should I reteach in Physics (5)?", "reteach", "Physics (5)", None),
    ("Which standards is Algebra 1 (1) weakest on?", "section_summary", "Algebra 1 (1)", None),
    ("How are the students in Algebra 1 (3) with Smith0010 doing on S.ID.B.6?", "section_summary", "Algebra 1 (3)", "Smith0010"),
    ("How are the students in Algebra 1 (3) doing on A.REI.B.3?", "section_summary", "Algebra 1 (3)", None),
    ("How is Algebra 1 (1) with Smith0001 doing on A.REI.B.3?", "section_summary", "Algebra 1 (1)", "Smith0001"),
    ("What should I reteach in Algebra 1 (1) with Smith0001 on S.ID.B.6?", "reteach", "Algebra 1 (1)", "Smith0001"),
    ("How did Algebra 1 (3) with Smith0010 do on S.ID.B.6?", "section_summary", "Algebra 1 (3)", "Smith0010"),
]
# five ways to ask for the pie, rotated over the 15 questions (before, after and around the question)
WRAPS = [
    "{q} Show it as a pie chart.",
    "Pie chart please. {q}",
    "{q} Draw a pie chart.",
    "Can you draw a pie chart for this? {q}",
    "{q} Visualize the bands as a pie.",
]
STUDENT_PIE = [
    "Show a pie chart of how Jane0003 Doe0003 is doing.",
    "Pie chart for Jane0241 Doe0241 please.",
    "Draw a pie chart of Doe0003's progress.",
    "Make a pie chart of student 241.",
    "What should Jane0003 Doe0003 review? Show it as a pie chart.",
]
CURRICULUM_CHART_WORDS = [
    "What should students know before making a scatter plot?",
    "Which standard covers scatter plots, S.ID.B.6?",
    "What are the prerequisites for graphing linear equations?",
    "What comes before 6.SP.B.4 (dot plots and histograms)?",
    "Explain how students learn to read a line plot.",
    "What should a student know before reading a pie chart?",
    "Which standards use a bar model for word problems?",
    "What do students need before comparing fractions with a pie model?",
    "Show a pie chart of the prerequisites for 8.EE.C.8.",
    "Draw a bar graph of what comes before 5.NF.B.5 in Multi-State.",
]


def same(got, want):
    if want is None:
        return got is None
    return got is not None and " ".join(got.split()).casefold() == want.casefold()


def strip_pie_sentences(text: str) -> str:
    """The mitigation: remove the sentences the P3 detector calls a pie request, keep the rest."""
    parts = [p for p in re.split(r"(?<=[.?!;])\s+", text) if p.strip()]
    kept = [p for p in parts if classify(p) != "pie"]
    return " ".join(kept) or text


def main() -> int:
    understand = make_understand(OllamaClient(ollama_settings()))
    times: list[float] = []

    def ask(text: str):
        start = time.perf_counter()
        u = understand(State(messages=[{"role": "user", "content": text}]))["understanding"]
        times.append(time.perf_counter() - start)
        return u

    def class_set(label: str, texts: list[str]) -> dict:
        ok, rows = 0, []
        for (base, intent, section, teacher), text in zip(CLASS_QUESTIONS, texts):
            u = ask(text)
            good = u.intent.value == intent and same(u.section, section) and same(u.teacher, teacher)
            ok += good
            rows.append({"text": text, "ok": good, "intent": u.intent.value, "section": u.section, "teacher": u.teacher,
                         "want": [intent, section, teacher]})
            print(f"  {'ok  ' if good else 'MISS'} {text!r}: intent={u.intent.value} section={u.section!r} teacher={u.teacher!r}")
        print(f"{label}: {ok}/{len(texts)}")
        return {"set": label, "ok": ok, "total": len(texts), "rows": rows}

    with_pie = [WRAPS[i % len(WRAPS)].format(q=q[0]) for i, q in enumerate(CLASS_QUESTIONS)]
    out = [class_set("A: class questions + pie request (need >= 14/15)", with_pie),
           class_set("B: same questions without pie words (baseline)", [q[0] for q in CLASS_QUESTIONS])]

    print("C: student questions + pie request (recorded)")
    rows = []
    for text in STUDENT_PIE:
        u = ask(text)
        rows.append({"text": text, "intent": u.intent.value, "student": u.student, "section": u.section})
        print(f"  {text!r}: intent={u.intent.value} student={u.student!r} section={u.section!r}")
    out.append({"set": "C: student + pie (recorded)", "rows": rows,
                "student_intent": sum(1 for r in rows if r["intent"] in {i.value for i in STUDENT_INTENTS})})

    print("D: curriculum questions with chart words (0 may go to the student path)")
    rows, bad = [], 0
    for text in CURRICULUM_CHART_WORDS:
        u = ask(text)
        wrong = u.intent in STUDENT_INTENTS
        bad += wrong
        rows.append({"text": text, "intent": u.intent.value, "student_path": wrong})
        print(f"  {'STUDENT PATH' if wrong else 'ok  '} {text!r}: intent={u.intent.value} code={u.code!r}")
    out.append({"set": "D: curriculum + chart words", "rows": rows, "student_path": bad})

    a_ok = out[0]["ok"]
    passed = a_ok >= 14 and bad == 0
    if a_ok < 14:
        print("A failed: rerun with the pie sentences removed by code")
        out.append(class_set("A-mitigated: pie sentences removed by code", [strip_pie_sentences(t) for t in with_pie]))
    print(f"\nA {a_ok}/15 (need 14), B {out[1]['ok']}/15, C student intent {out[2]['student_intent']}/5, "
          f"D student path {bad}/10 (need 0); Understand median {sorted(times)[len(times) // 2]:.1f} s, max {max(times):.1f} s")
    print("P4 PASS" if passed else "P4 FAIL")
    (ROOT / "charts" / "POC4-raw.json").write_text(json.dumps(out, indent=1))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
