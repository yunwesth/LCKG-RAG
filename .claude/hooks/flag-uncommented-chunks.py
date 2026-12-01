#!/usr/bin/env python3
"""PostToolUse hook (Edit|Write on .py): flag big code chunks that have no comment, so Claude adds trace comments.

A "big chunk" is MIN_RUN or more consecutive code lines with no comment line or blank line between them.
Edit: only the lines just written are checked. Write: the whole file. Tests are skipped.
Output: JSON with additionalContext (Claude sees it); silent when there is nothing to flag.
"""
from __future__ import annotations

import io
import json
import sys
import tokenize
from pathlib import Path

MIN_RUN = 12  # consecutive uncommented code lines that count as a "big chunk"


def code_lines(src: str) -> set[int]:
    """Line numbers that hold code (comments, blank lines and docstring-only lines are not code)."""
    code: set[int] = set()
    skip = {tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER,
            tokenize.ENCODING, tokenize.COMMENT}
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type not in skip:
            code.update(range(tok.start[0], tok.end[0] + 1))
    return code


def find_chunks(src: str, lo: int, hi: int) -> list[tuple[int, int]]:
    code = code_lines(src)
    chunks: list[tuple[int, int]] = []
    start = prev = None
    for n in range(lo, hi + 1):
        if n in code:  # a comment or blank line is absent from `code`, so it ends the run
            start = n if start is None else start
            prev = n
            continue
        if start is not None and prev - start + 1 >= MIN_RUN:
            chunks.append((start, prev))
        start = None
    if start is not None and prev - start + 1 >= MIN_RUN:
        chunks.append((start, prev))
    return chunks


def main() -> None:
    data = json.load(sys.stdin)
    path = data.get("tool_input", {}).get("file_path") or data.get("tool_response", {}).get("filePath")
    if not path or not path.endswith(".py") or "/tests/" in path or Path(path).name.startswith("test_"):
        return
    try:
        src = Path(path).read_text()
        lo, hi = 1, src.count("\n") + 1
        new = data.get("tool_input", {}).get("new_string")
        if data.get("tool_name") == "Edit" and new and new in src:  # only what this edit wrote
            lo = src[: src.index(new)].count("\n") + 1
            hi = lo + new.count("\n")
        chunks = find_chunks(src, lo, hi)
    except (OSError, tokenize.TokenError, SyntaxError):
        return  # never get in the way of an edit because of a hook problem
    if not chunks:
        return
    spans = ", ".join(f"lines {a}-{b}" for a, b in chunks)
    msg = (
        f"Trace-comment check: {path} has big code chunks with no comment ({spans}; {MIN_RUN}+ lines in a row). "
        "Add a short `#` comment above each chunk (or each logical step inside it) saying what it does and why, "
        "so the flow is easy to trace. Comments only: do not change behavior, and do not touch other code."
    )
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg}}))


if __name__ == "__main__":
    main()
