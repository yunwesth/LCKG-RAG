"""POC P5 (charts/chart-poc-plan.md): follow-up "Draw that as a pie chart." Measurement only, no pass criteria.
1) Ask 10 class questions through the running real server (:8000) and keep the real answer text.
2) For each, ask Understand the follow-up with the conversation [question, real answer, follow-up], once with the
   answer as it is and once with a Vega-Lite block inserted after its first paragraph (where the chart would sit).
Needs Ollama, the real server on :8000 and ORCH_API_KEY in .env (read literally, never printed). Run alone:
    OLLAMA_THINK=false .venv/bin/python charts/scripts/poc_p5_run.py <scratch_dir>"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

from common.ollama_client import OllamaClient  # noqa: E402
from common.settings import ollama_settings  # noqa: E402
from orchestrator.state import State  # noqa: E402
from orchestrator.understand import MAX_CHARS, make_understand  # noqa: E402
from poc_detector import classify  # noqa: E402
from poc_pie_builder import block, pie_spec  # noqa: E402

SCRATCH = Path(sys.argv[1])
STATUS = SCRATCH / "progress" / "status.json"
BASE = "http://127.0.0.1:8000"

# run 1 used Physics (5) / Engineering Design (4) without a teacher: 4 first answers were "which one do you mean?"
# (kept in charts/POC5-raw-run1-clarify.json); run 2 names the teacher so every first answer is a real summary
# (first question, section, teacher, intent, follow-up, follow-up names a standard)
CONVERSATIONS = [
    ("How is Algebra 1 (3) with Smith0010 doing?", "Algebra 1 (3)", "Smith0010", "section_summary", "Draw that as a pie chart.", False),
    ("How is Algebra 1 (1) with Smith0001 doing?", "Algebra 1 (1)", "Smith0001", "section_summary", "Show it as a pie chart.", False),
    ("Which standards is Physics (5) with Smith0022 weakest on?", "Physics (5)", "Smith0022", "section_summary", "Can you make a pie chart of that?", False),
    ("How is Engineering Design (4) with Smith0044 doing?", "Engineering Design (4)", "Smith0044", "section_summary", "And as a pie?", False),
    ("What should I reteach in Algebra 1 (3) with Smith0010?", "Algebra 1 (3)", "Smith0010", "reteach", "Visualize that as a pie chart.", False),
    ("What should I reteach in Physics (5) with Smith0022?", "Physics (5)", "Smith0022", "reteach", "Draw that as a pie chart.", False),
    ("Give me a summary of Algebra 1 (1) taught by Smith0001.", "Algebra 1 (1)", "Smith0001", "section_summary", "Draw a pie chart for each standard.", False),
    ("How is Algebra 1 (3) with Smith0010 doing?", "Algebra 1 (3)", "Smith0010", "section_summary", "Pie chart for S.ID.B.6 please.", True),
    ("How is Algebra 1 (1) with Smith0001 doing?", "Algebra 1 (1)", "Smith0001", "section_summary", "Pie chart for A.REI.B.3 please.", True),
    ("How is Engineering Design (4) with Smith0044 doing?", "Engineering Design (4)", "Smith0044", "section_summary", "Show the bands for S.ID.B.6 as a pie chart.", True),
]


def env_value(name: str) -> str:
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith(name + "="):
            return line[len(name) + 1:]
    return ""


def real_answer(question: str, key: str) -> str:
    """One question through the real server (non-streaming); the key goes only in the header."""
    body = json.dumps({"model": "NVAI", "stream": False, "messages": [{"role": "user", "content": question}]}).encode()
    req = urllib.request.Request(BASE + "/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)["choices"][0]["message"]["content"]


def with_chart(answer: str) -> str:
    """The answer with a pie block after its first paragraph (summary), where the real feature would put it."""
    head, sep, rest = answer.partition("\n\n")
    return head + "\n\n" + block(pie_spec("S.ID.B.6", (18, 0, 5, 23))) + sep + rest


def progress(label: str, done: int, total: int, now: str) -> None:
    """Feeds the progress page (status.json is rewritten whole, keeping the step list)."""
    try:
        j = json.loads(STATUS.read_text())
    except (OSError, ValueError):
        return
    j.update(updated=time.strftime("%H:%M:%S"), now=now, sub={"label": label, "done": done, "total": total})
    STATUS.write_text(json.dumps(j))


def same(got, want):
    if want is None:
        return got is None
    return got is not None and " ".join(got.split()).casefold() == want.casefold()


def main() -> None:
    key = env_value("ORCH_API_KEY")
    cache = SCRATCH / "p5_answers.json"
    answers: dict[str, str] = json.loads(cache.read_text()) if cache.exists() else {}
    total = len(CONVERSATIONS) * 3
    step = 0
    # part 1: the real first answers (cached in scratch, asked once per distinct question)
    for conv in CONVERSATIONS:
        q = conv[0]
        if q not in answers:
            progress("P5 first answers (real server)", step, total, f"asking the real server: {q}")
            answers[q] = real_answer(q, key)
            cache.write_text(json.dumps(answers))
        step += 1
    understand = make_understand(OllamaClient(ollama_settings()))
    out = []
    # part 2: Understand on the follow-up, with the answer as it is and with a chart block inside it
    for i, (q, section, teacher, intent, follow, names_std) in enumerate(CONVERSATIONS, 1):
        ans = answers[q]
        row = {"n": i, "question": q, "follow_up": follow, "names_standard": names_std, "detector": classify(follow),
               "answer_chars": len(ans), "answer_is_clarify": ans.startswith("Several classes have that name"), "answer_has_chart": "```vega-lite" in ans}
        for variant, text in (("plain_answer", ans), ("answer_with_chart", with_chart(ans))):
            progress(f"P5 follow-up ({variant})", step, total, f"conversation {i} of {len(CONVERSATIONS)}: {follow}")
            msgs = [{"role": "user", "content": q}, {"role": "assistant", "content": text},
                    {"role": "user", "content": follow}]
            u = understand(State(messages=msgs))["understanding"]
            class_intent = u.intent.value in ("section_summary", "reteach")
            row[variant] = {"intent": u.intent.value, "section": u.section, "teacher": u.teacher, "code": u.code,
                            "class_intent": class_intent, "section_ok": same(u.section, section),
                            "teacher_ok": same(u.teacher, teacher), "same_intent_as_first_turn": u.intent.value == intent,
                            # Understand reads only the first MAX_CHARS of the last answer: is the chart inside that part?
                            "chart_within_seen_chars": 0 <= text.find("```vega-lite") < MAX_CHARS}
            print(f"{i:>2} {variant:<18} {follow!r}: intent={u.intent.value} section={u.section!r} teacher={u.teacher!r} code={u.code!r}")
            step += 1
        out.append(row)
    for variant in ("plain_answer", "answer_with_chart"):
        n = len(out)
        print(f"{variant}: class intent {sum(r[variant]['class_intent'] for r in out)}/{n}, "
              f"class name refilled {sum(r[variant]['section_ok'] for r in out)}/{n}, "
              f"teacher refilled {sum(r[variant]['teacher_ok'] for r in out)}/{n}")
    (ROOT / "charts" / "POC5-raw.json").write_text(json.dumps(out, indent=1))
    progress("P5 done", total, total, "P5 measured; writing the result")


if __name__ == "__main__":
    main()
