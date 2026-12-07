"""Phase 2 CLI: embed nodes, create vector indexes, validate. Safe to re-run (idempotent).

  python -m scripts.ingest                       # all labels
  python -m scripts.ingest --label LearningComponent --label Misconception
  python -m scripts.ingest --limit 200           # time a sample (indexes still created)
  python -m scripts.ingest --validate-only
  python -m scripts.ingest --indexes-only        # only the jurisdiction range index (no embedding)
"""
from __future__ import annotations

import argparse
import sys
import time

from common.errors import RagError
from common.model_clients import build_embedder, embed_model_name
from common.settings import ingest_settings, neo4j_settings
from ingest.pipeline import run
from ingest.store import Neo4jIngestStore
from ingest.targets import targets_by_label
from ingest.validate import validate


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--label", action="append", help="only this label (repeatable)")
    ap.add_argument("--limit", type=int, help="max nodes to embed per label")
    ap.add_argument("--validate-only", action="store_true")
    ap.add_argument("--indexes-only", action="store_true", help="create the range indexes and stop")
    args = ap.parse_args(argv)

    targets = targets_by_label(args.label)
    i = ingest_settings()
    store = Neo4jIngestStore(neo4j_settings())
    # the embedder and its model name come from `.env` (EMBED_BACKEND: Ollama or an OpenAI-compatible server)
    # the name first: if the settings are wrong it fails before a client is opened
    embed_model, embedder = embed_model_name(), build_embedder()
    try:
        if args.indexes_only:
            store.ensure_jurisdiction_index()
            print("index idx_item_jurisdiction ONLINE")
            return 0
        if not args.validate_only:
            store.ensure_jurisdiction_index()  # idempotent; keeps a rebuilt database fast for the per-state search
            t0 = time.monotonic()
            report = run(
                store,
                embedder,
                model=embed_model,
                targets=targets,
                batch_size=i.batch_size,
                max_chars=i.max_chars,
                limit=args.limit,
                progress=lambda m: print(f"\r{m}      ", end="", flush=True),
            )
            print()
            secs = time.monotonic() - t0
            for lab in report.labels:
                print(f"  {lab.label}: embedded {lab.embedded}")
            rate = report.total_embedded / secs if secs else 0
            print(f"model={report.model} dim={report.dimension} "
                  f"embedded={report.total_embedded} in {secs:.1f}s ({rate:.1f}/s)")
        # A sample run (--limit) is intentionally incomplete, so only enforce completeness otherwise.
        result = validate(store, model=embed_model, targets=targets,
                          expect_complete=args.limit is None)
        for label, (with_text, embedded) in result.per_label.items():
            print(f"  {label}: {embedded}/{with_text} embedded")
        if result.ok:
            print("VALIDATION PASS")
            return 0
        print("VALIDATION FAIL")
        for p in result.problems:
            print(f"  - {p}")
        return 1
    except RagError as e:
        print(f"ingest failed: {e}", file=sys.stderr)
        return 2
    finally:
        embedder.close()
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())
