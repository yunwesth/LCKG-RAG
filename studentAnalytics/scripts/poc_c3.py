"""POC C3: does the model copy the code-formatted numbers unchanged, and does the number check catch a wrong one?

Live student data (read-only, app_reader) -> the real evidence builders -> the real model via synthesize_student ->
verify_student. No tracing. Runs each question type RUNS times at the model's default temperature (at temperature 0
the runs would be identical), then plants a wrong number into every draft.
Pass (plan): no invented, rounded or changed number in any run (verify_student passes its number check); the planted
wrong number is refused every time; every code-written note is in the reply.

    cd <repo root>; STUDENT_PG_PASSWORD=... OLLAMA_THINK=false .venv/bin/python studentAnalytics/scripts/poc_c3.py
"""
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from common.ollama_client import OllamaClient  # noqa: E402
from common.openai_client import OpenAIChatClient  # noqa: E402
from common.settings import (  # noqa: E402
    StudentDbSettings,
    chat_api_settings,
    model_backend_settings,
    ollama_settings,
)
from orchestrator.state import Intent, State, Status  # noqa: E402
from orchestrator.student.evidence import render_evidence  # noqa: E402
from orchestrator.student.fetch import BUILDERS  # noqa: E402
from orchestrator.student.models import Analytics, StudentRules  # noqa: E402
from orchestrator.student.synthesize import make_synthesize_student  # noqa: E402
from orchestrator.student.verify import number_tokens, verify_student  # noqa: E402
from student_tools.pg_reader import PgReader  # noqa: E402
from student_tools.tools import StudentTools  # noqa: E402

RUNS = 10
OUT = Path(__file__).resolve().parent / "poc_c3_drafts.txt"   # git-ignored? no: synthetic data only, kept for review
LIVE = os.environ.get("C3_LIVE_JSON")   # optional: a JSON file rewritten after every run, for the local progress page


def write_live(cases, runs) -> None:
    """Evidence per question and every run so far, for a person to read while the test runs (synthetic data only)."""
    if LIVE:
        tmp = Path(LIVE + ".tmp")
        tmp.write_text(json.dumps({"total": len(cases) * RUNS, "cases": cases, "runs": runs}, ensure_ascii=False))
        tmp.replace(LIVE)


def evidence_cases(data, rules):
    """(label, question, analytics) for the four question types, built exactly as the pipeline builds them."""
    snaps = data.snapshots()
    current = next(s for s in snaps if s.name == rules.snapshot_current)
    cls = data.find_sections("Algebra 1 (3)", teacher="Smith0010")[0]
    jane = data.find_students("Jane0241 Doe0241", cap=5).matches[0]
    specs = [
        ("class summary", "How is Algebra 1 (3) with Smith0010 doing?", Intent.SECTION_SUMMARY, "section", cls),
        ("class reteach", "What should I reteach in Algebra 1 (3) with Smith0010?", Intent.RETEACH, "section", cls),
        ("student progress", "How is Jane0241 Doe0241 doing?", Intent.STUDENT_PROGRESS, "student", jane),
        ("student reteach", "What should Jane0241 Doe0241 review?", Intent.RETEACH, "student", jane),
    ]
    out = []
    # build each question's evidence once; every run then sees the same evidence
    for label, question, intent, kind, subject in specs:
        a = Analytics(intent=intent.value, **{kind: subject})
        out.append((label, question, BUILDERS[(intent.value, kind)](data, a, snaps, current, rules)))
    return out


def plant(draft: str) -> str:
    """Change the first number in the draft (or add one) so it is no longer in the evidence."""
    m = re.search(r"\d+\.\d+%|\d+%|\b\d+\b(?![\]\d])", re.sub(r"\[\d+(?:\s*,\s*\d+)*\]", lambda x: "#" * len(x.group()), draft))
    if not m:
        return draft + " The average is 12.3% [1]."
    wrong = "12.3%" if m.group() != "12.3%" else "45.6%"
    return draft[:m.start()] + wrong + draft[m.end():]


def varying_model():
    """The chat model `.env` chose, at the model's default temperature (at temperature 0 the runs would be identical)."""
    if model_backend_settings().chat == "openai_compatible":
        return OpenAIChatClient(chat_api_settings().model_copy(update={"temperature": None}))
    return OllamaClient(ollama_settings().model_copy(update={"temperature": None}))


def main() -> int:
    s = StudentDbSettings()
    data, rules = StudentTools(PgReader(s)), StudentRules.from_settings(s)
    model = varying_model()
    synth = make_synthesize_student(model)
    ok, total, refused_reasons, planted_caught, notes_ok, times, log = 0, 0, [], 0, 0, [], []
    fallbacks = []   # claim check failed: model text replaced by a code-written sentence (owner decision (c))
    cases = evidence_cases(data, rules)
    live_cases = [{"label": label, "question": q, "evidence": render_evidence(a), "notes": list(a.notes)}
                  for label, q, a in cases]
    live_runs: list[dict] = []
    write_live(live_cases, live_runs)
    # each question type, RUNS times: synthesize, verify, then verify a copy with a planted wrong number
    for label, question, a in cases:
        state = State(messages=[{"role": "user", "content": question}], analytics=a)
        for run in range(1, RUNS + 1):
            start = time.perf_counter()
            state = state.model_copy(update=synth(state))
            times.append(time.perf_counter() - start)
            verdict = verify_student(state)
            total += 1
            good = verdict["status"] is Status.ANSWERED and verdict["verify_reason"].startswith("passed")
            ok += good
            if verdict["verify_reason"].startswith("fallback"):
                fallbacks.append(f"{label} run {run}: {verdict['verify_reason']}")
            elif not good:
                refused_reasons.append(f"{label} run {run}: {verdict['verify_reason']}")
            # every code-written note (global and per row) must reach the reply
            reply = verdict.get("reply", "") if verdict["status"] is Status.ANSWERED else f"{state.preamble}\n{state.appendix}"
            wanted = [*a.notes, *[n for r in a.rows for n in r.notes]]
            notes_ok += all(n in reply for n in wanted)
            planted = verify_student(state.model_copy(update={"draft": plant(state.draft)}))
            planted_caught += planted["status"] is Status.REFUSED
            verdict_word = "PASS" if good else ("FALLBACK: " if verdict["status"] is Status.ANSWERED else "REFUSED: ")
            live_runs.append({"label": label, "run": run, "seconds": round(times[-1], 1),
                              "verdict": "passed" if good else ("fallback" if verdict["status"] is Status.ANSWERED
                                                                else "refused"),
                              "reason": verdict["verify_reason"], "draft": state.draft, "reply": reply,
                              "planted_refused": planted["status"] is Status.REFUSED})
            write_live(live_cases, live_runs)
            log.append(f"=== {label}, run {run}: {verdict_word if good else verdict_word + verdict['verify_reason']}; "
                       f"numbers {sorted(number_tokens(state.draft))}\n{state.draft}\n")
    OUT.write_text("\n".join(log))
    print(f"model text shown (all checks passed): {ok}/{total}")
    print(f"model text replaced by a code-written sentence (claim check): {len(fallbacks)}/{total}")
    for r in fallbacks:
        print("  fallback:", r)
    print(f"refused (number, code or link check): {len(refused_reasons)}/{total}")
    for r in refused_reasons:
        print("  refused:", r)
    print(f"planted wrong number refused: {planted_caught}/{total}")
    print(f"all code-written notes in the reply: {notes_ok}/{total}")
    print(f"model time per summary: median {sorted(times)[len(times) // 2]:.1f} s, max {max(times):.1f} s")
    print(f"drafts saved to {OUT.name} for reading (a right number in the wrong place is not caught by the check)")
    # plan targets: planted numbers always refused, notes always kept, at most 1 in 10 runs not showing the model text
    passed = planted_caught == total and notes_ok == total and (total - ok) <= total // 10
    print("C3 PASS" if passed else "C3 FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
