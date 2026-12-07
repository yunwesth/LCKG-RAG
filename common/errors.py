"""Typed errors shared across modules so callers can fail closed without catching library exceptions."""


class RagError(Exception):
    """Base class for all project errors."""


class KGUnavailable(RagError):
    """Neo4j could not be reached or the query timed out."""


class UnsafeQuery(RagError):
    """A Cypher query contained a write clause or was not parameterized safely."""


class LLMUnavailable(RagError):
    """The model server (Ollama, or an OpenAI-compatible server such as vLLM) could not be reached after retries,
    refused the request, or answered without text."""


class ConfigError(RagError):
    """Required configuration is missing or inconsistent."""


class StudentDataUnavailable(RagError):
    """The student-data database could not be reached, refused the query or timed out."""
