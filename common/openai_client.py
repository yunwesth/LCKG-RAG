"""OpenAI-compatible HTTP clients (vLLM, or any server with the same API): chat with optional JSON-schema
output, embeddings, the model list. Retries with backoff. Seen from the pipeline they behave like `ollama_client`.

One server serves one model in vLLM, so chat and embeddings are two clients with their own URL and key.
"""
from __future__ import annotations

import re
import time
from collections.abc import Sequence
from typing import Any

import httpx

from common.errors import LLMUnavailable
from common.settings import ChatApiSettings, EmbedApiSettings

# the API wants a name next to the schema; the pipeline sends one schema per call, so one fixed name is enough
SCHEMA_NAME = "reply"
# server text goes into error messages an operator reads in a terminal: no line breaks or escape codes from it
_CONTROL = re.compile(r"[\x00-\x1f\x7f]+")


class _ApiClient:
    """What both clients share: one server, its key, the retry rule and the model list."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        timeout_s: float,
        max_retries: int,
        transport: httpx.BaseTransport | None = None,
        sleep=time.sleep,
    ) -> None:
        # base_url ends at the API root (".../v1"); request paths such as "/models" are added behind it
        self._base_url = base_url.rstrip("/")
        self._key = api_key
        # the key goes into the header only; it is never logged or put into an error message
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        # trust_env=False: the URL is explicit config, so a proxy variable of the shell must not reroute the
        # questions and the key
        self._http = httpx.Client(base_url=self._base_url, timeout=timeout_s, transport=transport, headers=headers,
                                  trust_env=False)
        self._max_retries = max_retries
        self._sleep = sleep

    def close(self) -> None:
        self._http.close()

    def _safe(self, text: str) -> str:
        """Server text for an error message: the key cut out in case the server echoed it, control characters
        flattened. Cut the length AFTER this, or a key across the cut would leave its first characters behind."""
        text = text.replace(self._key, "***") if self._key else text
        return _CONTROL.sub(" ", text)

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        last: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                r = self._http.request(method, path, **kwargs)
                if r.status_code >= 500:
                    raise httpx.HTTPStatusError("server error", request=r.request, response=r)
                r.raise_for_status()
            except (httpx.TransportError, httpx.HTTPStatusError) as e:
                # a 4xx is our request's fault (bad key, unknown model, prompt too long): retrying cannot help
                if isinstance(e, httpx.HTTPStatusError) and e.response.status_code < 500:
                    detail = self._safe(e.response.text)[:200]
                    raise LLMUnavailable(f"model server rejected {path} ({e.response.status_code}): {detail}") from e
                # a 5xx or a connection problem may pass: wait a little longer each time and try again
                last = e
                if attempt < self._max_retries:
                    self._sleep(min(2**attempt * 0.5, 8))
                continue
            # a 2xx answer must be JSON; an HTML error page from a proxy is a failure, not an answer
            try:
                return r.json()
            except ValueError as e:
                raise LLMUnavailable(f"model server answered {path} with something that is not JSON") from e
        # out of tries: say whether the server kept failing (its status and text help) or never answered
        if isinstance(last, httpx.HTTPStatusError):
            detail = self._safe(last.response.text)[:200]
            raise LLMUnavailable(f"model server failed {path} ({last.response.status_code}): {detail}") from last
        raise LLMUnavailable(f"model server unreachable at {self._base_url}: {self._safe(str(last))}") from last

    def list_models(self) -> list[str]:
        out = self._request("GET", "/models")
        try:
            return [m["id"] for m in out["data"]]
        except (KeyError, TypeError) as e:
            raise LLMUnavailable("model server sent a model list in an unknown shape") from e

    def has_model(self, name: str) -> bool:
        """Exact match: the server lists the names it answers to (vLLM: --served-model-name)."""
        return name in self.list_models()


class OpenAIChatClient(_ApiClient):
    def __init__(self, settings: ChatApiSettings, *, transport: httpx.BaseTransport | None = None,
                 sleep=time.sleep) -> None:
        super().__init__(base_url=settings.base_url, api_key=settings.api_key.get_secret_value(),
                         timeout_s=settings.timeout_s, max_retries=settings.max_retries,
                         transport=transport, sleep=sleep)
        self._model = settings.model
        self._temperature = settings.temperature
        self._extra_body = settings.extra_body

    def chat(self, messages: Sequence[dict[str, str]], *, schema: dict[str, Any] | None = None) -> str:
        # server-specific fields from config go in first, so the fields this client owns always win
        body: dict[str, Any] = {**self._extra_body, "model": self._model, "messages": list(messages), "stream": False}
        if self._temperature is not None:
            body["temperature"] = self._temperature
        if schema is not None:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": SCHEMA_NAME, "schema": schema}}
        out = self._request("POST", "/chat/completions", json=body)
        try:
            text = out["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            text = None
        # a missing answer (null) means the server spent it elsewhere, for example on reasoning: fail, never guess.
        # An empty string is an answer: it is returned as Ollama returns it, and the pipeline handles it.
        if not isinstance(text, str):
            raise LLMUnavailable("model server returned no answer text")
        return text


class OpenAIEmbedClient(_ApiClient):
    def __init__(self, settings: EmbedApiSettings, *, transport: httpx.BaseTransport | None = None,
                 sleep=time.sleep) -> None:
        super().__init__(base_url=settings.base_url, api_key=settings.api_key.get_secret_value(),
                         timeout_s=settings.timeout_s, max_retries=settings.max_retries,
                         transport=transport, sleep=sleep)
        self._model = settings.model

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []  # nothing to embed; servers answer an empty input with an error
        # "float" asks for plain numbers; some servers send base64 text unless told
        body = {"model": self._model, "input": list(texts), "encoding_format": "float"}
        out = self._request("POST", "/embeddings", json=body)
        # `index` says which input a vector belongs to; the answer may come in another order
        try:
            by_index = {d["index"]: d["embedding"] for d in out["data"]}
            if len(by_index) != len(texts) or not all(isinstance(v, list) for v in by_index.values()):
                raise KeyError("incomplete")
            return [by_index[i] for i in range(len(texts))]
        except (KeyError, TypeError) as e:
            raise LLMUnavailable(f"expected {len(texts)} embeddings, got an incomplete answer") from e
