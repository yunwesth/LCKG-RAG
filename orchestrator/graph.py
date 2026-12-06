"""The fixed pipeline: Understand -> Resolve -> Retrieve -> Synthesize -> Verify (LangGraph)."""
from __future__ import annotations

import logging
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout

from langgraph.graph import END, START, StateGraph

from common.errors import ConfigError, KGUnavailable, LLMUnavailable
from common.protocols import ChatModel, Tracer, TurnMemory
from common.settings import MemorySettings
from common.tracing import NoopTracer
from orchestrator import charts, layout, messages, progress
from orchestrator.chat import make_chat
from orchestrator.followup import make_explain, make_followup_understand, make_recall_evidence
from orchestrator.ports import KnowledgeTools
from orchestrator.resolve import make_resolve
from orchestrator.retrieve import make_retrieve
from orchestrator.state import FollowupAction, Intent, State, Status
from orchestrator.student.models import StudentRules
from orchestrator.student.path import ENTRY as STUDENT_ENTRY
from orchestrator.student.path import is_student_question, student_nodes, wire_student_edges
from orchestrator.student.ports import KgLinker, StudentData
from orchestrator.synthesize import make_synthesize
from orchestrator.tracing import TracedChat, TracedTools, traced_node
from orchestrator.turn_memory import recall, remember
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


def _is_small_talk(s: State) -> bool:
    """Chat only when there is nothing to look up: "Hi! What comes before 8.EE.C.8?" must still reach the graph."""
    u = s.understanding
    return u is not None and u.intent is Intent.CHAT and not (u.code or u.concept)


def build_graph(chat: ChatModel, tools: KnowledgeTools, tracer: Tracer | None = None, *,
                student: StudentData | None = None, student_rules: StudentRules | None = None,
                linker: KgLinker | None = None, chat_system: str | None = None):
    tracer = tracer or NoopTracer()
    chat, tools = TracedChat(chat, tracer), TracedTools(tools, tracer)
    # the student branch (orchestrator/student): without student data its first node replies "not connected"
    students = student_nodes(chat, TracedTools(student, tracer) if student is not None else None,
                             student_rules or StudentRules(), linker)
    g = StateGraph(State)
    for name, node in (
        *students,
        ("understand", make_understand(chat)),
        ("resolve", make_resolve(tools)),
        ("retrieve", make_retrieve(tools)),
        ("synthesize", make_synthesize(chat)),
        ("verify", verify),
        ("chat", make_chat(chat, chat_system)),
        ("followup_understand", make_followup_understand(chat)),
        ("recall_evidence", make_recall_evidence(tools)),
        ("explain", make_explain(chat)),
    ):
        g.add_node(name, _timed(name, traced_node(tracer, name, node)))
    # a recognised previous reply starts the follow-up branch; otherwise the run is exactly the normal one
    g.add_conditional_edges(START, lambda s: "followup_understand" if s.recalled else "understand")
    # a clarify reply ends the run; "none" (a new question) hands over to Understand
    g.add_conditional_edges("followup_understand", lambda s: END if s.status else (
        "understand" if s.followup is None or s.followup.action is FollowupAction.NONE else "recall_evidence"))
    g.add_conditional_edges("recall_evidence", lambda s: END if s.status else (
        "explain" if s.followup and s.followup.action is FollowupAction.EXPLAIN else "verify"))
    g.add_edge("explain", "verify")
    # small talk skips the knowledge graph; the chat node ends the run with a reply and a guidance note;
    # student questions take the student branch (its edges are wired in orchestrator/student/path.py)
    g.add_conditional_edges("understand", lambda s: "chat" if _is_small_talk(s) else (
        STUDENT_ENTRY if is_student_question(s) else "resolve"))
    wire_student_edges(g, students)
    g.add_edge("chat", END)
    g.add_conditional_edges("resolve", lambda s: "retrieve" if s.target is not None else END)
    g.add_edge("retrieve", "synthesize")
    g.add_edge("synthesize", "verify")
    g.add_edge("verify", END)
    return g.compile()


class Pipeline:
    """Runs the graph under a total time limit. Any failure becomes a safe reply, never an exception."""

    def __init__(self, chat: ChatModel, tools: KnowledgeTools, *, timeout_s: float | None = None,
                 closers: Sequence[Callable[[], object]] = (), checks: Sequence[Callable[[], bool]] = (),
                 tracer: Tracer | None = None, model_name: str | None = None,
                 memory: TurnMemory | None = None, memory_settings: MemorySettings | None = None,
                 student: StudentData | None = None, student_rules: StudentRules | None = None,
                 linker: KgLinker | None = None, chat_system: str | None = None, fold_details: bool = False, charts_enabled: bool = False,
                 chart_max_pies: int = 9) -> None:
        if charts_enabled and not fold_details:
            raise ConfigError("ORCH_CHARTS=true needs ORCH_FOLD_DETAILS=true (the chart sits between the summary and the table)")
        self._model_name = model_name
        self._charts, self._chart_max_pies = charts_enabled, chart_max_pies
        self._fold = fold_details  # answer layout "summary + one fold" (orchestrator/layout.py)
        # follow-ups need both a store and its limits; without them the pipeline behaves as before
        self._memory = memory if memory is not None and memory_settings is not None else None
        self._memory_cfg = memory_settings
        self._tracer = tracer or NoopTracer()
        self._graph = build_graph(chat, tools, self._tracer, student=student, student_rules=student_rules, linker=linker,
                                  chat_system=chat_system)
        self._timeout_s = timeout_s
        self._closers, self._checks = list(closers), list(checks)
        self._pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="lcrag")

    def _invoke(self, msgs: list[dict[str, str]], on_progress: Callable[[str], None] | None = None) -> State:
        def report(line: str | None) -> None:
            if on_progress is None or not line:
                return
            try:
                on_progress(line)
            except Exception as exc:  # noqa: BLE001 - a progress callback must never break the answer
                logger.error("progress callback failed: %s", type(exc).__name__)

        with self._tracer.span("pipeline", kind="span", input={"messages": msgs}) as span:
            # Run the graph node by node; each update is merged into the state, then the progress line for that node is sent
            recalled = recall(self._memory, msgs) if self._memory is not None else None
            out = State(messages=msgs, model_name=self._model_name, recalled=recalled)
            report(progress.START)
            for chunk in self._graph.stream(out, stream_mode="updates"):
                for node, update in chunk.items():
                    if isinstance(update, dict):
                        out = out.model_copy(update=update)
                        report(progress.after(node, out))
            out = State.model_validate(out.model_dump())
            span.update(output={"status": out.status.value if out.status else None, "reply": out.reply, "citations": out.citations})
            return out

    def run(self, msgs: list[dict[str, str]], on_progress: Callable[[str], None] | None = None) -> State:
        def refused(text: str) -> State:
            return State(messages=msgs, status=Status.REFUSED, reply=text, model_name=self._model_name)

        try:
            state = self._pool.submit(self._invoke, msgs, on_progress).result(timeout=self._timeout_s)
        except FutureTimeout:  # the worker thread ends on its own; the model client has its own timeouts
            return refused(messages.timed_out())
        except (LLMUnavailable, KGUnavailable):
            return refused(messages.unavailable())
        except Exception as exc:  # noqa: BLE001 - fail closed; log the type only  # fail closed on anything unexpected; log the type only (messages may hold prompts)
            logger.error("pipeline failed: %s", type(exc).__name__)
            return refused(messages.refused())
        # the fold goes in BEFORE memory stores the reply: memory keys hash the reply the client echoes back
        if self._charts:
            try:
                state = charts.attach(state, self._chart_max_pies)
            except Exception as exc:  # noqa: BLE001 - a chart bug must not lose a verified answer; send it without a chart
                logger.error("chart attach failed: %s", type(exc).__name__)
        if self._fold:
            try:
                state = layout.fold(state)
            except Exception as exc:  # noqa: BLE001 - a layout bug must not lose a verified answer; send it unfolded
                logger.error("layout fold failed: %s", type(exc).__name__)
        # only a finished, verified answer is remembered (never a timeout or a refusal); a failure here is logged, not raised
        # student answers are never stored: a later "What is [2]?" must not explain an old KG item (C2 design 5.4)
        if self._memory is not None and self._memory_cfg is not None and not is_student_question(state):
            remember(self._memory, msgs, state, self._memory_cfg, state.recalled)
        return state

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
