"""PgReader with psycopg patched: read-only options, row cap, error mapping, no password in logs."""
import logging

import psycopg
import pytest

from common.errors import StudentDataUnavailable
from common.settings import StudentDbSettings
from student_tools import pg_reader
from student_tools.pg_reader import PgReader

SECRET = "pw-never-logged"


def settings(**kw):
    base = {"STUDENT_PG_PASSWORD": SECRET, "STUDENT_PG_ROW_LIMIT": "3", "STUDENT_PG_STATEMENT_TIMEOUT_MS": "1234"}
    base.update(kw)
    return StudentDbSettings(_env_file=None, **base)


class FakeCursor:
    def __init__(self, rows, fail=None):
        self.rows, self.fail, self.executed = rows, fail, None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, query, params):
        if self.fail:
            raise self.fail
        self.executed = (query, params)

    def fetchmany(self, n):
        return self.rows[:n]


class FakeConn:
    def __init__(self, cursor):
        self._cursor, self.read_only, self.closed = cursor, None, False

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.closed = True
        return False

    def cursor(self, row_factory=None):
        return self._cursor


@pytest.fixture
def patched(monkeypatch):
    calls = {}

    def install(rows=(), fail=None, connect_fail=None):
        cur = FakeCursor(list(rows), fail)

        def connect(**kwargs):
            calls["kwargs"] = kwargs
            if connect_fail:
                raise connect_fail
            calls["conn"] = FakeConn(cur)
            return calls["conn"]

        monkeypatch.setattr(pg_reader.psycopg, "connect", connect)
        calls["cursor"] = cur
        return calls

    return install


def test_session_is_read_only_with_a_statement_timeout(patched):
    calls = patched(rows=[{"a": 1}])
    PgReader(settings()).read("SELECT 1", {"x": 1})
    kw = calls["kwargs"]
    assert "default_transaction_read_only=on" in kw["options"]
    assert "statement_timeout=1234" in kw["options"]
    assert kw["user"] == "app_reader" and kw["port"] == 5433 and kw["connect_timeout"] == 5
    assert calls["conn"].read_only is True
    assert calls["cursor"].executed == ("SELECT 1", {"x": 1})


def test_row_cap_sets_truncated(patched):
    patched(rows=[{"i": i} for i in range(5)])
    result = PgReader(settings()).read("SELECT 1")
    assert len(result.rows) == 3 and result.truncated is True
    patched(rows=[{"i": 1}])
    assert PgReader(settings()).read("SELECT 1").truncated is False


@pytest.mark.parametrize("where", ["connect", "execute"])
def test_database_errors_become_student_data_unavailable_without_secrets(patched, caplog, where):
    err = psycopg.OperationalError(f"password authentication failed: {SECRET}")
    patched(fail=err if where == "execute" else None, connect_fail=err if where == "connect" else None)
    with caplog.at_level(logging.ERROR), pytest.raises(StudentDataUnavailable) as info:
        PgReader(settings()).read("SELECT 1")
    assert SECRET not in str(info.value) and SECRET not in caplog.text
    assert "OperationalError" in caplog.text


def test_ping(patched):
    patched(rows=[{"ok": 1}])
    assert PgReader(settings()).ping() is True
    patched(connect_fail=psycopg.OperationalError("down"))
    assert PgReader(settings()).ping() is False


def test_password_not_in_repr():
    assert SECRET not in repr(PgReader(settings()))
