"""OpenAI-compatible `/v1/chat/completions` over the pipeline. Verify runs before any answer text is sent,
so streaming only chunks the already-verified reply (fail-closed answers never leak partial text).

Accepted and used: `model` (ignored, one model is served), `messages`, `stream`, `stream_options.include_usage`.
Other OpenAI fields (temperature, max_tokens, ...) are accepted and ignored. Token usage is reported as zeros.
Errors use the OpenAI shape `{"error": {"message", "type", "code"}}` and never echo the request body.
"""
from __future__ import annotations

import asyncio
import hmac
import inspect
import json
import logging
import threading
import time
import uuid
from collections.abc import AsyncIterator, Callable
from typing import Any, Protocol

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from common.settings import OrchestratorSettings, orchestrator_settings
from orchestrator.audit import render_audit, strip_audit
from orchestrator.charts import strip_blocks
from orchestrator.progress import strip_reasoning
from orchestrator.state import State

MODEL_NAME = "lcrag"  # default model id; the served id comes from ORCH_MODEL_ID
CHUNK_CHARS = 40
USAGE = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}

logger = logging.getLogger("lcrag.api")


class Runner(Protocol):
    def run(self, msgs: list[dict[str, str]], on_progress: Callable[[str], None] | None = None) -> State: ...


class ApiFailure(Exception):
    def __init__(self, status: int, message: str, code: str, headers: dict[str, str] | None = None) -> None:
        super().__init__(message)
        self.status, self.message, self.code, self.headers = status, message, code, headers or {}


def _error(status: int, message: str, code: str, headers: dict[str, str] | None = None) -> JSONResponse:
    kind = "invalid_request_error" if status < 500 else "server_error"
    return JSONResponse({"error": {"message": message, "type": kind, "code": code}}, status_code=status, headers=headers)


class ChatMessage(BaseModel):
    role: str
    content: str | list[dict[str, Any]] | None = None

    def text(self) -> str:
        if isinstance(self.content, list):  # OpenAI "parts" format (Open WebUI may send it)
            return "".join(p.get("text", "") for p in self.content if p.get("type") == "text")
        return self.content or ""


class ChatRequest(BaseModel):
    model: str = MODEL_NAME
    messages: list[ChatMessage] = Field(min_length=1)
    stream: bool = False
    stream_options: dict[str, Any] | None = None


def _chunk(cid: str, delta: dict[str, Any], finish: str | None = None, extra: dict[str, Any] | None = None,
           model: str = MODEL_NAME) -> str:
    body: dict[str, Any] = {"id": cid, "object": "chat.completion.chunk", "created": int(time.time()), "model": model,
                            "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
    if extra:
        body.update(extra)
    return f"data: {json.dumps(body, ensure_ascii=False)}\n\n"


def _usage_chunk(cid: str, model: str = MODEL_NAME) -> str:
    body = {"id": cid, "object": "chat.completion.chunk", "created": int(time.time()), "model": model,
            "choices": [], "usage": USAGE}
    return f"data: {json.dumps(body)}\n\n"


def _meta(state: State | None) -> dict[str, Any]:
    if state is None:
        return {"status": "error", "citations": [], "target": None}
    return {"status": state.status.value if state.status else None, "citations": state.citations,
            "target": state.target.id if state.target else None}


_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"description": "missing or wrong API key"}, 413: {"description": "request too large"},
    422: {"description": "invalid request"}, 429: {"description": "server busy"}, 500: {"description": "internal error"},
}


def _reports_progress(pipeline: Runner) -> bool:
    """True when `pipeline.run` accepts `on_progress`; an older runner just shows no progress lines."""
    try:
        params = inspect.signature(pipeline.run).parameters.values()
    except (TypeError, ValueError):
        return False
    return any(p.name == "on_progress" or p.kind is inspect.Parameter.VAR_KEYWORD for p in params)


def create_app(pipeline: Runner, settings: OrchestratorSettings | None = None) -> FastAPI:
    cfg = settings or orchestrator_settings()
    model_id = cfg.model_id

    def chunk(cid: str, delta: dict[str, Any], finish: str | None = None, extra: dict[str, Any] | None = None) -> str:
        return _chunk(cid, delta, finish, extra, model=model_id)

    gate = threading.BoundedSemaphore(cfg.max_concurrent)
    show_progress = cfg.show_progress and _reports_progress(pipeline)
    app = FastAPI(title="LCKG RAG orchestrator")

    @app.exception_handler(ApiFailure)
    async def _failure(_: Request, exc: ApiFailure) -> JSONResponse:
        return _error(exc.status, exc.message, exc.code, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
        where = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors())[:300]
        return _error(422, f"invalid request ({where})", "invalid_request")

    def authorize(request: Request) -> None:
        key = cfg.api_key.get_secret_value()
        if not key:
            return
        given = request.headers.get("authorization", "")
        if not (given.startswith("Bearer ") and hmac.compare_digest(given[7:].encode(), key.encode())):
            raise ApiFailure(401, "missing or invalid API key", "invalid_api_key", {"WWW-Authenticate": "Bearer"})

    def prepare(req: ChatRequest) -> list[dict[str, str]]:
        if len(req.messages) > cfg.max_messages:
            raise ApiFailure(413, f"too many messages (limit {cfg.max_messages})", "too_many_messages")
        msgs = [{"role": m.role, "content": strip_blocks(strip_reasoning(strip_audit(m.text()))) if m.role == "assistant" else m.text()}
                for m in req.messages]
        if sum(len(m["content"]) for m in msgs) > cfg.max_chars:
            raise ApiFailure(413, f"conversation too long (limit {cfg.max_chars} characters)", "context_too_long")
        if not any(m["role"] == "user" and m["content"].strip() for m in msgs):
            raise ApiFailure(422, "a non-empty user message is required", "empty_user_message")
        return msgs

    def execute(msgs: list[dict[str, str]], on_progress: Callable[[str], None] | None = None) -> State:
        """Runs in a worker thread. At most `max_concurrent` pipelines run at once (they share one model)."""
        if not gate.acquire(timeout=cfg.queue_wait_s):
            raise ApiFailure(429, "the server is busy, try again shortly", "server_busy", {"Retry-After": "10"})
        try:
            # runners that do not report progress keep the plain one-argument call
            return pipeline.run(msgs) if on_progress is None else pipeline.run(msgs, on_progress)
        except Exception as exc:  # noqa: BLE001 - API boundary: any crash becomes a generic 500
            logger.error("pipeline crashed: %s", type(exc).__name__)
            raise ApiFailure(500, "internal error", "internal_error") from None
        finally:
            gate.release()

    def reply_text(state: State) -> str:
        return (state.reply or "") + (render_audit(state) if cfg.show_audit else "")

    async def live_stream(cid: str, msgs: list[dict[str, str]], include_usage: bool) -> AsyncIterator[str]:
        """Starts at once and sends keepalive comments while the pipeline works, so proxies keep the connection."""
        yield chunk(cid, {"role": "assistant"})
        # Progress lines travel from the worker thread to this loop through a queue; they go out as reasoning text
        # (shown as a collapsible "thinking" block by the chat UI), never as answer content.
        lines: asyncio.Queue[str] = asyncio.Queue()
        loop = asyncio.get_running_loop()
        report = (lambda line: loop.call_soon_threadsafe(lines.put_nowait, line)) if show_progress else None
        task = asyncio.ensure_future(asyncio.to_thread(execute, msgs, report))
        getter: asyncio.Future[str] | None = None  # the pending queue read, cancelled on exit so none is left behind
        try:
            while True:
                # wait for whichever comes first: a new progress line, the finished pipeline, or the keepalive timeout
                getter = asyncio.ensure_future(lines.get())
                done, _ = await asyncio.wait({task, getter}, timeout=cfg.keepalive_s, return_when=asyncio.FIRST_COMPLETED)
                # a progress line arrived: forward it as reasoning text and wait again
                if getter in done:
                    yield chunk(cid, {"reasoning_content": getter.result() + "\n"})
                    continue
                # no line this round: drop the unused getter (cancelling a pending get() loses nothing)
                getter.cancel()
                # the pipeline finished: leave the loop and send the answer; otherwise this was a timeout, so keep the connection alive
                if task in done:
                    break
                yield ": keepalive\n\n"
            # progress lines that landed in the same instant the pipeline finished still go out before the answer
            while not lines.empty():
                yield chunk(cid, {"reasoning_content": lines.get_nowait() + "\n"})
            try:
                state: State | None = task.result()
                reply = reply_text(state)
            except ApiFailure as failure:
                state, reply = None, failure.message
            for i in range(0, len(reply), CHUNK_CHARS):
                yield chunk(cid, {"content": reply[i:i + CHUNK_CHARS]})
            yield chunk(cid, {}, "stop", {"lcrag": _meta(state)})
            if include_usage:
                yield _usage_chunk(cid, model_id)
            yield "data: [DONE]\n\n"
        finally:
            if getter is not None and not getter.done():
                getter.cancel()
            if not task.done():
                task.cancel()  # the worker thread cannot be stopped, but its own timeouts end it

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz")
    def readyz() -> JSONResponse:
        ready = getattr(pipeline, "ready", lambda: True)
        ok = bool(ready())
        return JSONResponse({"status": "ready" if ok else "unavailable"}, status_code=200 if ok else 503)

    @app.get("/v1/models")
    def models(request: Request) -> dict[str, Any]:
        authorize(request)
        return {"object": "list", "data": [{"id": model_id, "object": "model", "owned_by": "lcrag"}]}

    @app.post("/v1/chat/completions", responses=_RESPONSES)
    async def completions(req: ChatRequest, request: Request):
        authorize(request)
        msgs = prepare(req)
        cid = f"chatcmpl-{uuid.uuid4().hex[:24]}"
        if req.stream:
            include_usage = bool((req.stream_options or {}).get("include_usage"))
            return StreamingResponse(live_stream(cid, msgs, include_usage), media_type="text/event-stream",
                                     headers=SSE_HEADERS)
        state = await asyncio.to_thread(execute, msgs)
        return {
            "id": cid, "object": "chat.completion", "created": int(time.time()), "model": model_id,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": reply_text(state)}, "finish_reason": "stop"}],
            "usage": USAGE, "lcrag": _meta(state),
        }

    return app
