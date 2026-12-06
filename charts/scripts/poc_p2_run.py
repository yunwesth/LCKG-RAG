"""POC P2 (charts/chart-poc-plan.md): do the pie numbers match the evidence and the raw data? No model, Postgres only.

Run from the repo root (reads STUDENT_PG_* from .env through common.settings):
  .venv/bin/python charts/scripts/poc_p2_run.py <scratch_dir>
Writes charts/POC2-raw.json (counts and mismatches, no student ids) and <scratch_dir>/specs/*.json for the Node check.
Progress is written to <scratch_dir>/p2_progress.json so a status page can show it.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

import poc_pie_builder as pb  # noqa: E402
from common.settings import student_db_settings  # noqa: E402
from orchestrator.student.evidence import build_section_summary, class_size  # noqa: E402
from orchestrator.student.models import StudentRules  # noqa: E402
from student_tools.models import SectionMatch, Snapshot  # noqa: E402
from student_tools.pg_reader import PgReader  # noqa: E402
from student_tools.tools import StudentTools  # noqa: E402

SCRATCH = Path(sys.argv[1])
SPECS = SCRATCH / "specs"
SPECS.mkdir(parents=True, exist_ok=True)
PROGRESS = SCRATCH / "p2_progress.json"
state: dict = {"phase": "start", "done": 0, "total": 0, "mismatch_a": 0, "mismatch_b": None, "notes": []}


def save_progress() -> None:
    state["updated"] = time.strftime("%H:%M:%S")
    PROGRESS.write_text(json.dumps(state))


def pct10(score: Decimal) -> Decimal:
    """The product's rounding: score x 100, one decimal, half up (evidence._percent)."""
    return (Decimal(str(score)) * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def main() -> None:
    s = student_db_settings()
    rules = StudentRules()  # defaults equal the .env.example values (0.8 / 0.6, min 5)
    tools = StudentTools(PgReader(s))
    conn = psycopg.connect(host=s.host, port=s.port, dbname=s.database, user=s.user,
                           password=s.password.get_secret_value(), options="-c default_transaction_read_only=on")
    cur = conn.cursor()
    cur.execute("SELECT id, snapshot_date FROM mastery.snapshots WHERE description = %s", (s.snapshot_current,))
    snap_id, snap_date = cur.fetchone()
    current = Snapshot(name=s.snapshot_current, date=snap_date or date.today())
    cur.execute("SELECT DISTINCT section_id FROM mastery.standard_mastery WHERE run_id = %s ORDER BY 1", (snap_id,))
    sections = [r[0] for r in cur.fetchall()]
    state.update(phase="P2a: building pies from evidence rows", total=len(sections))
    save_progress()

    rows_checked = a_mismatch = 0
    a_problems: list[dict] = []
    per_section: dict[int, list[tuple[str, tuple]]] = {}
    hidden_standards = hidden_in_pies = 0
    small_classes: list[int] = []
    for i, sec in enumerate(sections, 1):
        summary = tools.section_summary(sec, snapshot=s.snapshot_current)
        match = SectionMatch(class_key=f"row:{sec}", name=f"sec{sec}", teachers=[], data_section_id=sec)
        # max_rows large: P2a covers every (class, standard) row, not only the 15 the answer shows
        big = StudentRules(max_rows=10_000)
        a = build_section_summary("class_summary", match, summary, current, big)
        by_code = {x.code: x for x in summary.standards}
        shown_codes = set()
        for row in a.rows:
            if row.kind != "standard":
                continue
            code = row.cite_id.split("/std:", 1)[1]
            shown_codes.add(code)
            counts = pb.parse_counts(row.facts)
            rows_checked += 1
            if counts is None:
                a_mismatch += 1
                a_problems.append({"section": sec, "code": code, "why": "no single band fact"})
                continue
            spec = pb.pie_spec(code, counts)
            vals = {v["band"]: v["students"] for v in spec["data"]["values"]}
            fact_ok = [vals["Mastered"], vals["Near"], vals["Not yet"]] == list(counts[:3]) and sum(counts[:3]) == counts[3]
            # independent check: count bands from the scores with the product's band rule
            from orchestrator.student.evidence import band
            own = {"mastered": 0, "near": 0, "not yet": 0}
            for v in by_code[code].scores:
                own[band(v, rules)] += 1
            own_ok = [own["mastered"], own["near"], own["not yet"]] == list(counts[:3]) and len(by_code[code].scores) == counts[3]
            if not (fact_ok and own_ok):
                a_mismatch += 1
                a_problems.append({"section": sec, "code": code, "facts": counts, "own": own})
            per_section.setdefault(sec, []).append((code, counts))
            (SPECS / f"{sec}__{code.replace('/', '_')}.json").write_text(json.dumps(spec))
        # P2e: a standard scored for fewer than the class minimum must have no row and no pie
        for code, x in by_code.items():
            if len(x.scores) < rules.min_class_size:
                hidden_standards += 1
                if code in shown_codes:
                    hidden_in_pies += 1
        if class_size(summary) < rules.min_class_size:
            small_classes.append(sec)
        state.update(done=i, mismatch_a=a_mismatch, rows_checked=rows_checked)
        save_progress()

    state.update(phase="P2b: recomputing 5 classes from raw Postgres")
    save_progress()
    # P2b: pick 5 classes with the most pies; count bands straight from standard_mastery with the same rounding rule
    chosen = sorted(per_section, key=lambda k: -len(per_section[k]))[:5]
    b_mismatch = 0
    b_detail = []
    for sec in chosen:
        cur.execute("""SELECT st.code, m.mastery_score FROM mastery.standard_mastery m
                       JOIN mastery.standards st ON st.id = m.standard_id
                       WHERE m.section_id = %s AND m.run_id = %s""", (sec, snap_id))
        raw: dict[str, list[int]] = {}
        for code, score in cur.fetchall():
            p = pct10(score)
            k = 0 if p >= pct10(Decimal(str(rules.band_mastered))) else 1 if p >= pct10(Decimal(str(rules.band_near))) else 2
            raw.setdefault(code, [0, 0, 0])[k] += 1
        checked = 0
        for code, counts in per_section[sec]:
            checked += 1
            if raw.get(code) != list(counts[:3]):
                b_mismatch += 1
        b_detail.append({"section": sec, "pies": checked})
    state.update(mismatch_b=b_mismatch, phase="P2 python part done; Node render next")
    save_progress()

    out = {
        "sections": len(sections), "rows_checked": rows_checked, "a_mismatches": a_mismatch,
        "a_problems": a_problems[:20], "b_classes": b_detail, "b_mismatches": b_mismatch,
        "hidden_standards": hidden_standards, "hidden_standards_with_pie": hidden_in_pies,
        "classes_under_minimum": len(small_classes),
    }
    # P2d inputs: character counts of 1/3/6/15 pies, from the biggest class
    biggest = per_section[chosen[0]]
    sizes = {}
    for n in (1, 3, 6, 15):
        items = biggest[:n]
        if len(items) < n:
            continue
        blocks = "\n\n".join(pb.block(pb.pie_spec(c, k)) for c, k in items)
        sizes[str(n)] = {"separate_blocks_chars": len(blocks), "one_facet_chars": len(pb.block(pb.facet_spec(items)))}
        (SPECS / f"facet{n}__x.json").write_text(json.dumps(pb.facet_spec(items)))
    out["sizes"] = sizes
    (ROOT / "charts" / "POC2-raw.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
