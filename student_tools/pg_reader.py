"""The only module that talks to Postgres. One short read-only session per query, with a time and row limit."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import psycopg
from psycopg.rows import dict_row

from common.errors import StudentDataUnavailable
from common.settings import StudentDbSettings

logger = logging.getLogger("lcrag.student_db")


@dataclass
class PgResult:
    rows: list[dict[str, Any]]
    truncated: bool


class PgReader:
    """SqlReader over psycopg 3. Read-only three times over: the database role, the session default and the
    connection flag. Errors become StudentDataUnavailable; only the error type is logged (it may name the password)."""

    def __init__(self, settings: StudentDbSettings) -> None:
        self._s = settings

    def __repr__(self) -> str:
        return f"PgReader({self._s.user}@{self._s.host}:{self._s.port}/{self._s.database})"

    def _connect(self) -> psycopg.Connection:
        s = self._s
        conn = psycopg.connect(
            host=s.host, port=s.port, dbname=s.database, user=s.user, password=s.password.get_secret_value(),
            connect_timeout=s.connect_timeout_s,
            options=f"-c default_transaction_read_only=on -c statement_timeout={s.statement_timeout_ms}",
        )
        conn.read_only = True
        return conn

    def read(self, query: str, params: dict[str, Any] | None = None) -> PgResult:
        limit = self._s.row_limit
        try:
            with self._connect() as conn, conn.cursor(row_factory=dict_row) as cur:
                cur.execute(query, params or {})
                rows = cur.fetchmany(limit + 1)  # one extra row tells us the result was cut
        except psycopg.Error as exc:
            logger.error("student data query failed: %s", type(exc).__name__)
            raise StudentDataUnavailable(type(exc).__name__) from None
        return PgResult(rows=list(rows[:limit]), truncated=len(rows) > limit)

    def ping(self) -> bool:
        try:
            self.read("SELECT 1 AS ok")
            return True
        except StudentDataUnavailable:
            return False
