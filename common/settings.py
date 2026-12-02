"""Single source of configuration. All values come from environment variables or `.env`.

Each module receives only the slice it needs (Neo4jSettings, OllamaSettings, ...), so modules
do not depend on each other's config. Models are config, never hardcoded (masterplan rule 5).
"""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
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
    # Developer aid: append the audit trail (prompt, evidence, raw model text) under each reply. Off by default
    # because it shows the system prompt and unverified model output to whoever is chatting.
    show_audit: bool = Field(False, validation_alias="ORCH_SHOW_AUDIT")
    show_progress: bool = Field(False, validation_alias="ORCH_SHOW_PROGRESS")  # streamed "Looking up ..." lines while waiting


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


@lru_cache
def neo4j_settings() -> Neo4jSettings:
    return Neo4jSettings()


@lru_cache
def ollama_settings() -> OllamaSettings:
    return OllamaSettings()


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
