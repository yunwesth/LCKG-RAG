"""Builds the chat model and the embedder that `.env` asks for (docs/vllm-switch-plan.md).

CHAT_BACKEND and EMBED_BACKEND pick Ollama (default) or an OpenAI-compatible server such as vLLM. Only the
settings of the chosen backend are read, so a machine without Ollama needs no OLLAMA_* values.
Callers get the Protocols plus `close` and `has_model`; they never name a concrete client.
"""
from __future__ import annotations

from typing import Protocol

from common.ollama_client import OllamaClient
from common.openai_client import OpenAIChatClient, OpenAIEmbedClient
from common.protocols import ChatModel, Embedder
from common.settings import (
    chat_api_settings,
    embed_api_settings,
    model_backend_settings,
    ollama_settings,
)

OPENAI_COMPATIBLE = "openai_compatible"


class ChatClient(ChatModel, Protocol):
    def close(self) -> None: ...
    def has_model(self, name: str) -> bool: ...


class EmbedClient(Embedder, Protocol):
    def close(self) -> None: ...
    def has_model(self, name: str) -> bool: ...


def build_chat_model() -> ChatClient:
    if model_backend_settings().chat == OPENAI_COMPATIBLE:
        return OpenAIChatClient(chat_api_settings())
    return OllamaClient(ollama_settings())


def build_embedder() -> EmbedClient:
    if model_backend_settings().embed == OPENAI_COMPATIBLE:
        return OpenAIEmbedClient(embed_api_settings())
    return OllamaClient(ollama_settings())


def chat_model_name() -> str:
    """The configured chat model, for traces and the healthcheck."""
    if model_backend_settings().chat == OPENAI_COMPATIBLE:
        return chat_api_settings().model
    return ollama_settings().chat_model


def embed_model_name() -> str:
    """The configured embedding model; ingest records it next to the vectors."""
    if model_backend_settings().embed == OPENAI_COMPATIBLE:
        return embed_api_settings().model
    return ollama_settings().embed_model
