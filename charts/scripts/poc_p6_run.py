"""POC P6 client (charts/chart-poc-plan.md): six questions through the e2e server, checked by code.
    .venv/bin/python charts/scripts/poc_p6_run.py <scratch_dir> <port>
Checks per question: chart present or absent as expected; every pie's three numbers equal the `students by band` fact of the
same standard in the SAME answer's Details; the plain question (P6f) comes back with no chart word. Then one conversation
a -> b -> c -> a general question, echoing the full replies back like Open WebUI does, to see where the 20,000-character
limit bites. Answers are saved only in <scratch_dir>/p6_answers/ (never in the repo)."""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRATCH = Path(sys.argv[1])
PORT = sys.argv[2] if len(sys.argv) > 2 else "8001"
STATUS = SCRATCH / "progress" / "status.json"
OUT = SCRATCH / "p6_answers"
OUT.mkdir(exist_ok=True)

CASES = [
    ("P6a", "How are the students in Algebra 1 (3) with Smith0010 doing on S.ID.B.6? Show it as a pie chart.", "pies"),
    ("P6b", "How is Algebra 1 (3) with Smith0010 doing? Show a pie chart.", "pies"),
    ("P6c", "What should I reteach in Algebra 1 (3) with Smith0010? Draw a pie chart.", "pies"),
    ("P6d", "Show a pie chart of how Jane0003 Doe0003 is doing.", "none"),
    ("P6e", "What should a student know before reading a pie chart?", "none"),
    ("P6f", "How is Algebra 1 (3) with Smith0010 doing?", "none"),
]
BAND = re.compile(r"^- \[(\d+)\] (\S+) — .*?students by band: (\d+) mastered, (\d+) near, (\d+) not yet \(of (\d+)\)", re.M)
BLOCK = re.compile(r"```vega-lite\n(.*?)\n```", re.S)


def env_value(name: str) -> str:
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith(name + "="):
            return line[len(name) + 1:]
    return ""


KEY = env_value("ORCH_API_KEY")


def ask(msgs: list[dict]) -> tuple[int, str]:
    """(status, reply text or error message); the key goes only in the header."""
    body = json.dumps({"model": "NVAI", "stream": False, "messages": msgs}).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return 200, json.load(r)["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]


def pies_in(reply: str) -> list[tuple[str, tuple[int, int, int]]]:
    """Every pie of every vega-lite block: (standard code, (mastered, near, not yet))."""
    found = []
    for raw in BLOCK.findall(reply):
        spec = json.loads(raw)
        vals = spec["data"]["values"]
        by_code: dict[str, dict[str, int]] = {}
        for v in vals:
            code = v.get("standard") or spec.get("title", {}).get("text", "")
            by_code.setdefault(code, {})[v["band"]] = v["students"]
        for code, d in by_code.items():
            found.append((code, (d["Mastered"], d["Near"], d["Not yet"])))
    return found


def facts_in(reply: str) -> dict[str, tuple[int, int, int, int]]:
    """The `students by band` fact of each cited row in the Details, by standard code."""
    return {m.group(2): tuple(int(m.group(i)) for i in (3, 4, 5, 6)) for m in BAND.finditer(reply)}


def check_numbers(reply: str) -> dict:
    facts, pies = facts_in(reply), pies_in(reply)
    wrong, missing = [], []
    for code, counts in pies:
        f = facts.get(code)
        if f is None:
            missing.append(code)
        elif tuple(f[:3]) != counts or sum(counts) != f[3]:
            wrong.append({"code": code, "pie": counts, "fact": f})
    return {"pies": [c for c, _ in pies], "n_pies": len(pies), "mismatches": wrong, "no_fact_for": missing}


def progress(label: str, done: int, total: int, now: str) -> None:
    try:
        j = json.loads(STATUS.read_text())
    except (OSError, ValueError):
        return
    j.update(updated=time.strftime("%H:%M:%S"), now=now, sub={"label": label, "done": done, "total": total})
    STATUS.write_text(json.dumps(j))


def main() -> None:
    results, total = [], len(CASES) + 4
    for i, (key, question, want) in enumerate(CASES):
        progress("P6 six questions", i, total, f"{key}: {question}")
        start = time.perf_counter()
        status, reply = ask([{"role": "user", "content": question}])
        secs = round(time.perf_counter() - start, 1)
        (OUT / f"{key}.txt").write_text(reply)
        has_chart = "```vega-lite" in reply
        row = {"case": key, "http": status, "seconds": secs, "chars": len(reply), "chart": has_chart, "want": want}
        if has_chart:
            row.update(check_numbers(reply))
            # the chart sits after the summary and before the table
            row["chart_before_table"] = "```vega-lite" in reply and reply.index("```vega-lite") < reply.index("Lines cited above") \
                if "Lines cited above" in reply else None
        row["ok"] = status == 200 and ((want == "pies" and has_chart and not row.get("mismatches") and not row.get("no_fact_for"))
                                       or (want == "none" and not has_chart))
        if key == "P6f":
            row["chart_words_in_reply"] = bool(re.search(r"vega|pie chart|\bpie\b", reply, re.I))
            row["ok"] = row["ok"] and not row["chart_words_in_reply"]
        results.append(row)
        print({k: v for k, v in row.items() if k != "mismatches" or v})

    # one conversation: a -> b -> c -> a plain question, the whole echoed history is sent each time (like Open WebUI)
    msgs: list[dict] = []
    conv = []
    for j, (label, question) in enumerate([("turn1 (P6a)", CASES[0][1]), ("turn2 (P6b)", CASES[1][1]),
                                           ("turn3 (P6c)", CASES[2][1]), ("turn4 general", "What is 8.EE.C.8?")]):
        progress("P6 one conversation", len(CASES) + j, total, f"{label}")
        msgs.append({"role": "user", "content": question})
        sent = sum(len(m["content"]) for m in msgs)
        status, reply = ask(msgs)
        conv.append({"turn": label, "chars_sent": sent, "http": status, "reply_chars": len(reply) if status == 200 else None,
                     "chart": "```vega-lite" in reply if status == 200 else None, "error": reply if status != 200 else None})
        print(conv[-1])
        if status != 200:
            break
        msgs.append({"role": "assistant", "content": reply})
    (ROOT / "charts" / "POC6-raw.json").write_text(json.dumps({"cases": results, "conversation": conv}, indent=1))
    progress("P6 client done", total, total, "P6 checks finished; reading the wrapper log")


if __name__ == "__main__":
    main()
