"""Loads the fixed, parameterised SQL files in `student_tools/sql/` (same pattern as kg_tools/queries.py)."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

SQL_DIR = Path(__file__).parent / "sql"
_NAME = re.compile(r"^[a-z][a-z0-9_]*$")


@lru_cache
def load_sql(name: str) -> str:
    """Return the text of `sql/<name>.sql`. Names are plain snake_case, so no path tricks."""
    if not _NAME.match(name):
        raise ValueError(f"invalid query name: {name!r}")
    return (SQL_DIR / f"{name}.sql").read_text()
