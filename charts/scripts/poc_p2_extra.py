"""POC P2d (15 pies) and P2e (hidden rows) on synthetic values, because the real data has no class with 15 standards
and no standard scored for fewer than 5 students. Run from the repo root: .venv/bin/python charts/scripts/poc_p2_extra.py"""
from __future__ import annotations

import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

import poc_pie_builder as pb  # noqa: E402
from orchestrator.student.evidence import build_section_summary  # noqa: E402
from orchestrator.student.models import StudentRules  # noqa: E402
from student_tools.models import SectionMatch, SectionSummary, Snapshot, StandardScores  # noqa: E402


def std(code: str, scores: list[str]) -> StandardScores:
    return StandardScores(code=code, description="synthetic", scores=[Decimal(x) for x in scores], questions=4)


def main() -> None:
    match = SectionMatch(class_key="row:1", name="synthetic", teachers=[], data_section_id=1)
    snap = Snapshot(name="Current", date=date(2026, 12, 1))

    # P2e: one standard with 3 scores (hidden), one with 6 (shown), one with exactly 5 (shown, the limit)
    hidden = std("H.3", ["0.9", "0.5", "0.1"])
    shown6 = std("S.6", ["0.9", "0.85", "0.7", "0.65", "0.3", "0.1"])
    edge5 = std("E.5", ["0.8", "0.6", "0.59", "0.8", "0.2"])
    a = build_section_summary("class_summary", match, SectionSummary(standards=[hidden, shown6, edge5]), snap,
                              StudentRules(max_rows=100))
    codes = [r.cite_id.split("/std:")[1] for r in a.rows if r.kind == "standard"]
    pies = {c: pb.parse_counts(r.facts) for r in a.rows if r.kind == "standard" for c in [r.cite_id.split("/std:")[1]]}
    leak = [c for c in ("H.3",) if c in codes or any(c in json.dumps(pb.pie_spec(k, v)) for k, v in pies.items() if v)]
    print("P2e rows:", codes, "pies:", pies, "leaked:", leak)
    print("P2e hidden note present:", any("fewer than" in n for n in a.notes))

    # P2d: 15 pies, separate blocks vs one facet (code names like the real ones, counts repeated)
    items = [(f"S.ID.B.{i}", (10, 8, 5, 23)) for i in range(1, 16)]
    for n in (1, 3, 6, 15):
        sep = "\n\n".join(pb.block(pb.pie_spec(c, k)) for c, k in items[:n])
        print(f"P2d {n}: separate blocks {len(sep)} chars, one facet {len(pb.block(pb.facet_spec(items[:n])))} chars")
        Path(sys.argv[1], f"facet{n}_synth__x.json").write_text(json.dumps(pb.facet_spec(items[:n]))) if len(sys.argv) > 1 else None


if __name__ == "__main__":
    main()
