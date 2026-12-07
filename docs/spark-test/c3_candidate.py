"""Run the real C3 check with a candidate system prompt (and optionally a candidate last line of the user message),
without changing the repo. Questions, evidence, checks and pass rules are the real ones.
Usage (from the repo root, with .env loaded):
    .venv/bin/python docs/spark-test/c3_candidate.py <label> <system.txt> [tail.txt]
The backend is whatever .env / the environment says. Drafts are written to $SPARK_TEST_OUT (default ~/spark-test-out).
"""
import importlib.util
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
os.chdir(REPO)
sys.path.insert(0, str(REPO))

from orchestrator.student import synthesize as syn  # noqa: E402

OLD_TAIL = "In your first sentence, answer the question and put [1] after the class or student name."
syn.SYSTEM = Path(sys.argv[2]).read_text().strip()
new_tail = Path(sys.argv[3]).read_text().strip() if len(sys.argv) > 3 else None

spec = importlib.util.spec_from_file_location("poc_c3", REPO / "studentAnalytics/scripts/poc_c3.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class TailSwap:
    """Passes the chat on with the last line of the user message replaced (the product code is not edited)."""
    def __init__(self, inner):
        self.inner = inner

    def chat(self, messages, *, schema=None):
        last = dict(messages[-1])
        assert last["content"].endswith(OLD_TAIL), "the product's user message changed"
        last["content"] = last["content"][: -len(OLD_TAIL)] + new_tail
        return self.inner.chat([*messages[:-1], last], schema=schema)


if new_tail:
    real = mod.varying_model
    mod.varying_model = lambda: TailSwap(real())
OUT_DIR = Path(os.environ.get("SPARK_TEST_OUT", Path.home() / "spark-test-out"))
OUT_DIR.mkdir(parents=True, exist_ok=True)
mod.OUT = OUT_DIR / f"c3_drafts_{sys.argv[1]}.txt"
raise SystemExit(mod.main())
