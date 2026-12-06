"""Builds the real pipeline from configuration. The only place that names concrete clients."""
from __future__ import annotations

from common.errors import ConfigError
from common.memory import build_turn_memory
from common.ollama_client import OllamaClient
from common.settings import (
    StudentDbSettings,
    langfuse_settings,
    memory_settings,
    neo4j_settings,
    ollama_settings,
    orchestrator_settings,
    student_db_settings,
)
from common.tracing import build_tracer
from kg_tools.neo4j_client import Neo4jReader
from kg_tools.tools import KGTools
from orchestrator.chat import system_prompt
from orchestrator.graph import Pipeline
from orchestrator.student.models import StudentRules


def _student_tools(settings: StudentDbSettings):
    """The student data tools, or None when switched off. psycopg is an optional extra (`.[students]`), so it is
    imported only here: a KG-only install keeps working (review H1)."""
    if not settings.enabled:
        return None, None
    lf = langfuse_settings()
    if lf.enabled and lf.capture_content:
        # owner decision: no student records in Langfuse; the tracer would record names and scores
        raise ConfigError("STUDENT_DB_ENABLED needs LANGFUSE_CAPTURE_CONTENT=false (student records must not be traced)")
    try:
        from student_tools.pg_reader import PgReader
        from student_tools.tools import StudentTools
    except ImportError as e:
        raise ConfigError("STUDENT_DB_ENABLED=true needs the students extra: pip install -e '.[students]'") from e
    pg = PgReader(settings)
    return StudentTools(pg), pg.ping


def build_pipeline() -> Pipeline:
    llm = OllamaClient(ollama_settings())
    reader = Neo4jReader(neo4j_settings())
    checks = [reader.ping]
    # student data only when switched on in .env; otherwise student questions get "not connected"
    students = student_db_settings()
    student, ping = _student_tools(students)
    if ping is not None:
        checks.append(ping)
    orch = orchestrator_settings()
    return Pipeline(llm, KGTools(reader, llm), timeout_s=orch.total_timeout_s,
                    closers=(reader.close, llm.close), checks=checks, tracer=build_tracer(),
                    model_name=ollama_settings().chat_model,
                    memory=build_turn_memory(memory_settings()), memory_settings=memory_settings(),
                    student=student, student_rules=StudentRules.from_settings(students),
                    chat_system=system_prompt(orch.assistant_name, orch.assistant_maker),
                    fold_details=orch.fold_details, charts_enabled=orch.charts, chart_max_pies=orch.chart_max_pies)
