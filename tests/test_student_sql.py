"""Static checks on the fixed student SQL files. The read-only database role stays the real guard."""
import re

import pytest

from student_tools.queries import SQL_DIR, load_sql

FILES = sorted(p.stem for p in SQL_DIR.glob("*.sql"))
WRITE = re.compile(r"\b(insert|update|delete|drop|alter|create|truncate|grant|revoke|copy|merge|call|do|vacuum|"
                   r"lock|set|reset|listen|notify|prepare|execute)\b", re.IGNORECASE)


def _code(text: str) -> str:
    """The SQL without comments and string literals, so a word in a comment or a quoted value never counts."""
    text = re.sub(r"--[^\n]*", "", text)
    return re.sub(r"'[^']*'", "''", text)


def test_there_are_sql_files():
    assert len(FILES) >= 9


@pytest.mark.parametrize("name", FILES)
def test_each_file_is_one_read_only_statement_with_named_parameters(name):
    code = _code(load_sql(name)).strip()
    assert re.match(r"^(select|with)\b", code, re.IGNORECASE), "must start with SELECT or WITH"
    assert ";" not in code.rstrip(";"), "one statement only"
    assert not WRITE.search(code), "no write or session keywords"
    assert not re.search(r"%s", code), "named parameters only (%(name)s)"


def test_names_are_plain_snake_case():
    with pytest.raises(ValueError):
        load_sql("../secret")
