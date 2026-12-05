"""Progress lines shown while the pipeline works ("Looking up 8.EE.C.8 ...").
Fixed wording built by code from the state after each node, never model prose. This is NOT the audit log: it is shown
only while waiting (as streamed reasoning text) and never saved in the answer.
Add a step by registering a function with `@line_for("node_name")`; `after` itself never needs editing."""
from __future__ import annotations

import re
from collections.abc import Callable

from orchestrator.display import node_title
from orchestrator.sanitize import defang
from orchestrator.state import STUDENT_INTENTS, Intent, State

START = "Reading your question…"
CHECKING = "Checking that the answer is backed by the graph…"

_SAFE_CODE = re.compile(r"^[A-Za-z0-9.\-_/]{1,40}$")
CONCEPT_CHARS = 60
_PLAIN = re.compile(r"[^A-Za-z0-9 ,.'&-]")
# A chat UI may save the streamed reasoning inside the assistant message; it must not come back as input.
_REASONING = re.compile(r"<details\b[^>]*\btype=[\"']reasoning[\"'][^>]*>.*?</details>\s*", re.DOTALL | re.IGNORECASE)

LINES: dict[str, Callable[[State], str | None]] = {}


def line_for(node: str) -> Callable[[Callable[[State], str | None]], Callable[[State], str | None]]:
    """Registers the function that words the progress line shown after `node` has finished."""
    def register(fn: Callable[[State], str | None]) -> Callable[[State], str | None]:
        LINES[node] = fn
        return fn

    return register


def after(node: str, state: State) -> str | None:
    """The line to show once `node` has finished (it says what happens next); None means nothing to show."""
    fn = LINES.get(node)
    return fn(state) if fn else None


def strip_reasoning(text: str) -> str:
    """Removes saved reasoning blocks (<details type="reasoning">...</details>) from an assistant message."""
    return _REASONING.sub("", text).strip()


def _plain(text: str) -> str:
    """Progress text skips Verify, so only plain words survive: no brackets, links, images, quotes or markdown."""
    flat = " ".join(_PLAIN.sub(" ", defang(text)).split())
    return re.sub(r" ([,.])", r"\1", flat)  # no stray space left before punctuation


def _topic(text: str) -> str:
    """The topic comes from the model: plain words only, on one line, cut short."""
    return _plain(text)[:CONCEPT_CHARS].rstrip()


# After Understand: say what is being looked up (a code beats a topic, same as Resolve). Chat and
# unsupported questions never reach the graph, so they show nothing here.
@line_for("understand")
def _after_understand(state: State) -> str | None:
    u = state.understanding
    if u is None or u.intent in (Intent.CHAT, Intent.UNSUPPORTED):
        return None
    if u.intent in STUDENT_INTENTS:  # student data, not the knowledge graph
        return "Looking up the class or student in the student data…"
    if u.code and _SAFE_CODE.match(u.code.strip()):
        return f"Looking up {u.code.strip()} in the knowledge graph…"
    if u.concept and _topic(u.concept):
        return f'Searching the knowledge graph for "{_topic(u.concept)}"…'
    return None


# After Resolve: name the node that was found (title comes from the graph, not the model). No target means
# Resolve already ended the run with a fixed reply, so there is nothing more to announce.
@line_for("resolve")
def _after_resolve(state: State) -> str | None:
    if state.target is None:
        return None
    return f"Found {_plain(node_title(state.target))}. Collecting what students should know before it…"


# After Retrieve: report how many prerequisites were collected, then announce the LLM writing step.
@line_for("retrieve")
def _after_retrieve(state: State) -> str | None:
    # count real prerequisites only: not the target ([1]) and not an aligned standard that stands in for it
    found = sum(1 for e in state.evidence if e.ref > 1 and not e.aligned)
    if not found:
        return None  # Synthesize will not call the model, so "writing" would be untrue
    return f"Collected {found} prerequisite{'' if found == 1 else 's'}. Writing the answer…"


# After Synthesize: only Verify is left, so announce the citation check.
@line_for("synthesize")
def _after_synthesize(state: State) -> str | None:
    return CHECKING if len(state.evidence) > 1 else None
