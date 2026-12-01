"""The fixed pipeline: Understand -> Resolve -> Retrieve -> Synthesize -> Verify (LangGraph)."""
from __future__ import annotations

import logging
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout

from langgraph.graph import END, START, StateGraph

from common.errors import KGUnavailable, LLMUnavailable
from common.protocols import ChatModel, Tracer
from common.tracing import NoopTracer
from orchestrator import messages
from orchestrator.ports import KnowledgeTools
from orchestrator.resolve import make_resolve
from orchestrator.retrieve import make_retrieve
from orchestrator.state import State, Status
from orchestrator.synthesize import make_synthesize
from orchestrator.tracing import TracedChat, TracedTools, traced_node
from orchestrator.understand import make_understand
from orchestrator.verify import verify

logger = logging.getLogger("lcrag.pipeline")


def _timed(name: str, fn: Callable[[State], dict]) -> Callable[[State], dict]:
    """Adds the node's duration to the audit trail."""
    def run(state: State) -> dict:
        start = time.perf_counter()
        update = fn(state)
        ms = round((time.perf_counter() - start) * 1000)
        return {**update, "steps": [*state.steps, {"node": name, "ms": ms}]}

    return run


def build_graph(chat: ChatModel, tools: KnowledgeTools, tracer: Tracer | None = None):
    tracer = tracer or NoopTracer()
    chat, tools = TracedChat(chat, tracer), TracedTools(tools, tracer)
    g = StateGraph(State)
    for name, node in (
        ("understand", make_understand(chat)),
        ("resolve", make_resolve(tools)),
        ("retrieve", make_retrieve(tools)),
        ("synthesize", make_synthesize(chat)),
        ("verify", verify),
    ):
        g.add_node(name, _timed(name, traced_node(tracer, name, node)))
    g.add_edge(START, "understand")
    g.add_edge("understand", "resolve")
    g.add_conditional_edges("resolve", lambda s: "retrieve" if s.target is not None else END)
    g.add_edge("retrieve", "synthesize")
    g.add_edge("synthesize", "verify")
    g.add_edge("verify", END)
    return g.compile()


class Pipeline:
    """Runs the graph under a total time limit. Any failure becomes a safe reply, never an exception."""

    def __init__(self, chat: ChatModel, tools: KnowledgeTools, *, timeout_s: float | None = None,
                 closers: Sequence[Callable[[], object]] = (), checks: Sequence[Callable[[], bool]] = (),
                 tracer: Tracer | None = None, model_name: str | None = None) -> None:
        self._model_name = model_name
        self._tracer = tracer or NoopTracer()
        self._graph = build_graph(chat, tools, self._tracer)
        self._timeout_s = timeout_s
        self._closers, self._checks = list(closers), list(checks)
        self._pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="lcrag")

    def _invoke(self, msgs: list[dict[str, str]]) -> State:
        with self._tracer.span("pipeline", kind="span", input={"messages": msgs}) as span:
            out = State.model_validate(self._graph.invoke(State(messages=msgs, model_name=self._model_name)))
            span.update(output={"status": out.status.value if out.status else None, "reply": out.reply, "citations": out.citations})
            return out

    def run(self, msgs: list[dict[str, str]]) -> State:
        def refused(text: str) -> State:
            return State(messages=msgs, status=Status.REFUSED, reply=text, model_name=self._model_name)

        try:
            return self._pool.submit(self._invoke, msgs).result(timeout=self._timeout_s)
        except FutureTimeout:  # the worker thread ends on its own; the model client has its own timeouts
            return refused(messages.timed_out())
        except (LLMUnavailable, KGUnavailable):
            return refused(messages.unavailable())
        except Exception as exc:  # noqa: BLE001 - fail closed; log the type only  # fail closed on anything unexpected; log the type only (messages may hold prompts)
            logger.error("pipeline failed: %s", type(exc).__name__)
            return refused(messages.refused())

    def ready(self) -> bool:
        try:
            return all(check() for check in self._checks)
        except Exception:  # noqa: BLE001 - a failing check means not ready
            return False

    def close(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)
        self._tracer.shutdown()
        for closer in self._closers:
            try:
                closer()
            except Exception as exc:  # noqa: BLE001 - closing must not raise
                logger.error("close failed: %s", type(exc).__name__)
