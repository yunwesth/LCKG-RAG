"""Single source of configuration. All values come from environment variables or `.env`.

Each module receives only the slice it needs (Neo4jSettings, OllamaSettings, ...), so modules
do not depend on each other's config. Models are config, never hardcoded (masterplan rule 5).
"""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Any, Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_CONFIG = SettingsConfigDict(env_file=".env", extra="ignore", frozen=True)


class Neo4jSettings(BaseSettings):
    model_config = _CONFIG

    uri: str = Field("bolt://localhost:7687", validation_alias="NEO4J_URI")
    database: str = Field("neo4j", validation_alias="NEO4J_DATABASE")
    # App credentials (orchestrator and tools). Read-only by construction in the client.
    user: str = Field("neo4j", validation_alias="NEO4J_USER")
    password: SecretStr = Field(SecretStr(""), validation_alias="NEO4J_PASSWORD")
    # Admin credentials: only ingest and bootstrap scripts may use these.
    admin_user: str = Field("neo4j", validation_alias="NEO4J_ADMIN_USER")
    admin_password: SecretStr = Field(SecretStr(""), validation_alias="NEO4J_ADMIN_PASSWORD")
    query_timeout_s: float = Field(15.0, gt=0, validation_alias="NEO4J_QUERY_TIMEOUT_S")
    result_limit: int = Field(500, gt=0, validation_alias="NEO4J_RESULT_LIMIT")


class OllamaSettings(BaseSettings):
    model_config = _CONFIG

    base_url: str = Field("http://localhost:11434", validation_alias="OLLAMA_BASE_URL")
    chat_model: str = Field(..., validation_alias="OLLAMA_CHAT_MODEL")
    embed_model: str = Field(..., validation_alias="OLLAMA_EMBED_MODEL")
    timeout_s: float = Field(60.0, gt=0, validation_alias="OLLAMA_TIMEOUT_S")
    max_retries: int = Field(3, ge=0, validation_alias="OLLAMA_MAX_RETRIES")
    # Reasoning models (qwen3) think before answering, which is slow. Unset = model default; false = off.
    think: bool | None = Field(None, validation_alias="OLLAMA_THINK")
    # 0 makes chat answers (nearly) repeatable, which the eval gate needs. Unset = model default.
    temperature: float | None = Field(None, ge=0, le=2, validation_alias="OLLAMA_TEMPERATURE")


Backend = Literal["ollama", "openai_compatible"]
# no "user:password@" part: it would be printed with the URL in error messages
_HTTP_URL = r"^https?://[^/@\s]+(/\S*)?\z"
_NO_SPACES = r"^\S+\z"
_LOOPBACK = {"127.0.0.1", "localhost", "::1"}


def _refuse_plain_http_to_another_machine(url: str, allowed: bool, flag: str) -> None:
    """Questions and student records go to the model server. Over plain http to another machine anyone on the
    network can read them, so that needs an explicit yes (like `scripts.serve` and a non-loopback bind)."""
    parts = urlsplit(url)
    if parts.scheme == "http" and parts.hostname not in _LOOPBACK and not allowed:
        raise ValueError(f"{url} is plain http to another machine: use https, an SSH tunnel to localhost, "
                         f"or set {flag}=true to accept unencrypted traffic")


class ModelBackendSettings(BaseSettings):
    """Which client talks to the chat model and which to the embedding model (docs/vllm-switch-plan.md).
    `openai_compatible` is any server with the OpenAI HTTP API, such as vLLM. Ollama stays the default."""
    model_config = _CONFIG

    chat: Backend = Field("ollama", validation_alias="CHAT_BACKEND")
    embed: Backend = Field("ollama", validation_alias="EMBED_BACKEND")


class ChatApiSettings(BaseSettings):
    """The chat model on an OpenAI-compatible server. Read only when CHAT_BACKEND=openai_compatible."""
    model_config = _CONFIG

    # the URL ends at the API root, e.g. http://localhost:8001/v1 (no code default: masterplan rule 5)
    base_url: str = Field(..., pattern=_HTTP_URL, validation_alias="CHAT_API_BASE_URL")
    api_key: SecretStr = Field(SecretStr(""), validation_alias="CHAT_API_KEY")
    # the name the server lists, e.g. vLLM's --served-model-name
    model: str = Field(..., pattern=_NO_SPACES, validation_alias="CHAT_API_MODEL")
    timeout_s: float = Field(60.0, gt=0, validation_alias="CHAT_API_TIMEOUT_S")
    max_retries: int = Field(3, ge=0, validation_alias="CHAT_API_MAX_RETRIES")
    temperature: float | None = Field(None, ge=0, le=2, validation_alias="CHAT_API_TEMPERATURE")
    # Server-specific request fields as one JSON object, e.g. how this server turns reasoning off. Kept as text
    # so an empty value in `.env` means "none"; read it through `extra_body`.
    extra_body_json: str = Field("", validation_alias="CHAT_API_EXTRA_BODY")
    allow_plaintext: bool = Field(False, validation_alias="CHAT_API_ALLOW_PLAINTEXT")

    @model_validator(mode="after")
    def _no_silent_plain_http(self) -> ChatApiSettings:
        _refuse_plain_http_to_another_machine(self.base_url, self.allow_plaintext, "CHAT_API_ALLOW_PLAINTEXT")
        return self

    @field_validator("extra_body_json")
    @classmethod
    def _extra_body_is_a_json_object(cls, value: str) -> str:
        if value.strip():
            try:
                parsed = json.loads(value)
            except ValueError as e:
                raise ValueError("CHAT_API_EXTRA_BODY must be a JSON object") from e
            if not isinstance(parsed, dict):
                raise ValueError("CHAT_API_EXTRA_BODY must be a JSON object")
        return value

    @property
    def extra_body(self) -> dict[str, Any]:
        return json.loads(self.extra_body_json) if self.extra_body_json.strip() else {}


class EmbedApiSettings(BaseSettings):
    """The embedding model on an OpenAI-compatible server. Read only when EMBED_BACKEND=openai_compatible."""
    model_config = _CONFIG

    base_url: str = Field(..., pattern=_HTTP_URL, validation_alias="EMBED_API_BASE_URL")
    api_key: SecretStr = Field(SecretStr(""), validation_alias="EMBED_API_KEY")
    model: str = Field(..., pattern=_NO_SPACES, validation_alias="EMBED_API_MODEL")
    timeout_s: float = Field(60.0, gt=0, validation_alias="EMBED_API_TIMEOUT_S")
    max_retries: int = Field(3, ge=0, validation_alias="EMBED_API_MAX_RETRIES")
    allow_plaintext: bool = Field(False, validation_alias="EMBED_API_ALLOW_PLAINTEXT")

    @model_validator(mode="after")
    def _no_silent_plain_http(self) -> EmbedApiSettings:
        _refuse_plain_http_to_another_machine(self.base_url, self.allow_plaintext, "EMBED_API_ALLOW_PLAINTEXT")
        return self


class IngestSettings(BaseSettings):
    model_config = _CONFIG

    batch_size: int = Field(64, ge=1, le=512, validation_alias="INGEST_BATCH_SIZE")
    max_chars: int = Field(2000, ge=50, validation_alias="INGEST_MAX_CHARS")


class OrchestratorSettings(BaseSettings):
    model_config = _CONFIG

    max_tool_steps: int = Field(4, ge=1, validation_alias="MAX_TOOL_STEPS")
    total_timeout_s: float = Field(120.0, gt=0, validation_alias="TOTAL_TIMEOUT_S")
    # HTTP API (scripts.serve). Loopback by default; a non-loopback host requires ORCH_API_KEY.
    host: str = Field("127.0.0.1", validation_alias="ORCH_HOST")
    port: int = Field(8000, ge=1, le=65535, validation_alias="ORCH_PORT")
    api_key: SecretStr = Field(SecretStr(""), validation_alias="ORCH_API_KEY")
    max_messages: int = Field(50, ge=1, validation_alias="ORCH_MAX_MESSAGES")
    max_chars: int = Field(20000, ge=100, validation_alias="ORCH_MAX_CHARS")
    max_concurrent: int = Field(2, ge=1, validation_alias="ORCH_MAX_CONCURRENT")
    queue_wait_s: float = Field(30.0, gt=0, validation_alias="ORCH_QUEUE_WAIT_S")
    keepalive_s: float = Field(10.0, gt=0, validation_alias="ORCH_KEEPALIVE_S")
    # the model id the chat UI lists and shows as the model name (Open WebUI: model selector)
    model_id: str = Field("lcrag", pattern=r"^[A-Za-z0-9][A-Za-z0-9._\-]{0,63}\z", validation_alias="ORCH_MODEL_ID")
    # how the assistant introduces itself in small talk ("who are you?"); plain words only, because both go into the
    # chat prompt and the chat reply refuses digits and brackets
    assistant_name: str = Field("lcrag", pattern=r"^[A-Za-z][A-Za-z .'\-]{0,39}\z", validation_alias="ORCH_ASSISTANT_NAME")
    assistant_maker: str = Field("", pattern=r"^[A-Za-z .'\-]{0,60}\z", validation_alias="ORCH_ASSISTANT_MAKER")
    # Developer aid: append the audit trail (prompt, evidence, raw model text) under each reply. Off by default
    # because it shows the system prompt and unverified model output to whoever is chatting.
    show_audit: bool = Field(False, validation_alias="ORCH_SHOW_AUDIT")
    show_progress: bool = Field(False, validation_alias="ORCH_SHOW_PROGRESS")  # streamed "Looking up ..." lines while waiting
    # answer layout "summary + one fold" (branding/answer-fold-plan.md): notes, tables and sources go into one
    # collapsed block; off = the reply is exactly as Verify wrote it
    fold_details: bool = Field(False, validation_alias="ORCH_FOLD_DETAILS")
    # pie charts of the mastery bands in class answers, drawn only when the teacher asks (charts/chart-build-plan.md);
    # needs the fold (the chart sits between the summary and the table)
    charts: bool = Field(False, validation_alias="ORCH_CHARTS")
    chart_max_pies: int = Field(9, ge=1, le=15, validation_alias="ORCH_CHART_MAX_PIES")


class MemorySettings(BaseSettings):
    """Short-lived turn memory for follow-up questions. Only ids are stored, in RAM, never on disk."""
    model_config = _CONFIG

    backend: Literal["off", "inmemory"] = Field("off", validation_alias="MEMORY_BACKEND")
    max_entries: int = Field(1000, ge=1, validation_alias="MEMORY_MAX_ENTRIES")      # least recently used goes first
    ttl_s: float = Field(1800.0, gt=0, validation_alias="MEMORY_TTL_S")             # counted from the last use
    keep_turns: int = Field(3, ge=1, validation_alias="MEMORY_KEEP_TURNS")          # newest turns kept in full
    max_further_back: int = Field(15, ge=1, validation_alias="MEMORY_MAX_FURTHER_BACK")  # indirect ids per turn
    max_old_targets: int = Field(20, ge=0, validation_alias="MEMORY_MAX_OLD_TARGETS")    # older turns keep only their target


class LangfuseSettings(BaseSettings):
    """Tracing is on only when host and both keys are set; otherwise it is a no-op."""
    model_config = _CONFIG

    host: str = Field("", validation_alias="LANGFUSE_HOST")
    public_key: SecretStr = Field(SecretStr(""), validation_alias="LANGFUSE_PUBLIC_KEY")
    secret_key: SecretStr = Field(SecretStr(""), validation_alias="LANGFUSE_SECRET_KEY")
    # false = record sizes and timings only, never the question or answer text (privacy)
    capture_content: bool = Field(True, validation_alias="LANGFUSE_CAPTURE_CONTENT")

    @property
    def enabled(self) -> bool:
        return bool(self.host and self.public_key.get_secret_value() and self.secret_key.get_secret_value())


class StudentDbSettings(BaseSettings):
    """Student analytics: the read-only Postgres connection (`app_reader`) and the rules for the answer.
    Off by default: student questions then get "Student data is not connected"."""
    model_config = _CONFIG

    enabled: bool = Field(False, validation_alias="STUDENT_DB_ENABLED")
    host: str = Field("127.0.0.1", validation_alias="STUDENT_PG_HOST")
    port: int = Field(5433, ge=1, le=65535, validation_alias="STUDENT_PG_PORT")
    database: str = Field("nv_live_synthetic", validation_alias="STUDENT_PG_DATABASE")
    user: str = Field("app_reader", validation_alias="STUDENT_PG_USER")
    password: SecretStr = Field(SecretStr(""), validation_alias="STUDENT_PG_PASSWORD")
    statement_timeout_ms: int = Field(5000, ge=100, validation_alias="STUDENT_PG_STATEMENT_TIMEOUT_MS")
    connect_timeout_s: int = Field(5, ge=1, validation_alias="STUDENT_PG_CONNECT_TIMEOUT_S")
    row_limit: int = Field(2000, ge=1, validation_alias="STUDENT_PG_ROW_LIMIT")
    # data vocabulary, not code: the snapshot whose name means "now"
    snapshot_current: str = Field("Current", validation_alias="STUDENT_SNAPSHOT_CURRENT")
    # owner decisions D1, D4, D2 (2026-12-04)
    band_mastered: float = Field(0.8, gt=0, le=1, validation_alias="STUDENT_BAND_MASTERED")
    band_near: float = Field(0.6, gt=0, le=1, validation_alias="STUDENT_BAND_NEAR")
    little_evidence_min: int = Field(3, ge=1, validation_alias="STUDENT_LITTLE_EVIDENCE_MIN")
    max_candidates: int = Field(5, ge=1, validation_alias="STUDENT_MAX_CANDIDATES")
    max_rows: int = Field(15, ge=1, validation_alias="STUDENT_MAX_ROWS")
    reteach_standards: int = Field(3, ge=1, validation_alias="STUDENT_RETEACH_STANDARDS")
    missed_per_standard: int = Field(3, ge=1, validation_alias="STUDENT_MISSED_PER_STANDARD")
    # owner decision 2026-12-04: a class with fewer students gets no class summary, only a fixed note (privacy)
    min_class_size: int = Field(5, ge=1, validation_alias="STUDENT_MIN_CLASS_SIZE")

    @model_validator(mode="after")
    def _bands_in_order(self) -> StudentDbSettings:
        if self.band_near >= self.band_mastered:
            raise ValueError("STUDENT_BAND_NEAR must be below STUDENT_BAND_MASTERED")
        return self


@lru_cache
def neo4j_settings() -> Neo4jSettings:
    return Neo4jSettings()


@lru_cache
def ollama_settings() -> OllamaSettings:
    return OllamaSettings()


@lru_cache
def model_backend_settings() -> ModelBackendSettings:
    return ModelBackendSettings()


@lru_cache
def chat_api_settings() -> ChatApiSettings:
    return ChatApiSettings()


@lru_cache
def embed_api_settings() -> EmbedApiSettings:
    return EmbedApiSettings()


@lru_cache
def ingest_settings() -> IngestSettings:
    return IngestSettings()


@lru_cache
def orchestrator_settings() -> OrchestratorSettings:
    return OrchestratorSettings()


@lru_cache
def memory_settings() -> MemorySettings:
    return MemorySettings()


@lru_cache
def langfuse_settings() -> LangfuseSettings:
    return LangfuseSettings()


@lru_cache
def student_db_settings() -> StudentDbSettings:
    return StudentDbSettings()
