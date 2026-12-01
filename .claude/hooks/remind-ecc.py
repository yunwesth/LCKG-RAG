#!/usr/bin/env python3
"""UserPromptSubmit hook: remind Claude to use ECC agents and skills unless the task is simple.

Claude, not this script, judges whether a task is simple. The script only skips prompts that cannot be work
requests (slash commands, very short messages) and otherwise injects the same short reminder.
Output: JSON with additionalContext; silent when skipped.
"""
from __future__ import annotations

import json
import sys

MIN_WORDS = 6  # shorter prompts ("ok", "yes do it", "commit") are not new work

REMINDER = """ECC check (project rule from the owner): ECC is installed here and must be used for any task that is not simple.
Not simple = a new feature, a change across several files, a bug with an unclear cause, a design decision, or roughly 30+ changed lines.
For those tasks:
1. Plan first with the ecc:planner agent (or the ecc:plan skill) and follow ecc:tdd-guide / ecc:tdd-workflow: tests before code.
2. After coding, run reviewers: ecc:python-reviewer always; ecc:fastapi-reviewer for orchestrator/api.py or scripts/serve.py;
   ecc:rag-pipeline-reviewer for retrieval, synthesis or verify changes; ecc:security-reviewer for anything that handles user input.
3. When you dispatch an ECC agent, tell it: "Read this project's CLAUDE.md first (especially the Progress log); only read source files the task actually requires."
Simple = a question, an explanation, a one-line edit, a journal or docs edit, running a command: do it directly, no ECC needed.
In your final summary, name the ECC agents or skills you used, or say why the task was simple."""


def main() -> None:
    data = json.load(sys.stdin)
    prompt = (data.get("prompt") or "").strip()
    if not prompt or prompt.startswith("/") or len(prompt.split()) < MIN_WORDS:
        return
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": REMINDER}}))


if __name__ == "__main__":
    main()
