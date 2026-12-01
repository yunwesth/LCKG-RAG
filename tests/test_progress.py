"""Progress lines shown while the pipeline works: fixed code text, never model text, separate from the audit log."""
import json
import time

from fastapi.testclient import TestClient
from test_orchestrator import FakeChat, FakeTools, U, node

from common.settings import OrchestratorSettings
from kg_tools.tools import NodeSummary
from orchestrator import progress
from orchestrator.api import create_app
from orchestrator.graph import Pipeline
from orchestrator.state import Evidence, Intent, State, Status, Understanding


def node_summary(name="Plain name"):
    return NodeSummary(id="n", label="StandardsFrameworkItem", code="8.EE.C.8", name=name, description=name, jurisdiction="Texas")


def state(**kw):
    return State(messages=[{"role": "user", "content": "x"}], **kw)


def test_progress_after_understand_names_the_code_or_the_topic():
    code = state(understanding=Understanding(intent=Intent.PREREQUISITES, code="8.EE.C.8"))
    assert progress.after("understand", code) == "Looking up 8.EE.C.8 in the knowledge graph…"
    topic = state(understanding=Understanding(intent=Intent.PREREQUISITES, concept="fraction multiplication"))
    assert progress.after("understand", topic) == 'Searching the knowledge graph for "fraction multiplication"…'


def test_progress_is_silent_when_there_is_nothing_to_look_up():
    assert progress.after("understand", state(understanding=Understanding(intent=Intent.CHAT))) is None
    assert progress.after("understand", state(understanding=Understanding())) is None
    assert progress.after("verify", state()) is None


def test_concept_from_the_model_is_shortened_and_defanged():
    nasty = "<b>" + "word " * 40 + "</b>\nline two"
    line = progress.after("understand", state(understanding=Understanding(intent=Intent.PREREQUISITES, concept=nasty)))
    assert "<" not in line and ">" not in line and "\n" not in line and len(line) < 120


def test_pipeline_reports_each_step_in_order_and_the_answer_is_unchanged():
    tools = FakeTools(by_code=[node("T", code="8.EE.C.8", jur="Texas")], prereqs=[node("P", code="7.EE.B.4")])
    lines = []
    out = Pipeline(FakeChat(U), tools).run([{"role": "user", "content": "What comes before 8.EE.C.8?"}], lines.append)
    assert out.status is Status.ANSWERED
    assert lines[0] == progress.START
    assert lines[1] == "Looking up 8.EE.C.8 in the knowledge graph…"
    assert lines[2].startswith("Found 8.EE.C.8") and lines[2].endswith("before it…")
    assert lines[3] == "Collected 1 prerequisite. Writing the answer…"
    assert lines[4] == progress.CHECKING
    assert len(lines) == 5


def test_a_failing_progress_callback_never_breaks_the_answer():
    tools = FakeTools(by_code=[node("T", jur="Texas")], prereqs=[node("P")])

    def boom(_line):
        raise RuntimeError("callback bug")

    out = Pipeline(FakeChat(U), tools).run([{"role": "user", "content": "What comes before 8.EE.C.8?"}], boom)
    assert out.status is Status.ANSWERED


class SlowPipeline:
    """Reports two lines, waits, then answers."""

    def run(self, msgs, on_progress=None):
        for line in ("Reading your question…", "Writing the answer…"):
            if on_progress:
                on_progress(line)
        time.sleep(0.05)
        return State(messages=msgs, status=Status.ANSWERED, reply="Final answer.", citations=[])


def events(text):
    return [json.loads(x[6:]) for x in text.splitlines() if x.startswith("data: ") and x != "data: [DONE]"]


def client(show_progress):
    cfg = OrchestratorSettings(ORCH_SHOW_AUDIT=False, ORCH_SHOW_PROGRESS=show_progress)
    return TestClient(create_app(SlowPipeline(), cfg))


BODY = {"messages": [{"role": "user", "content": "hi"}], "stream": True}


def test_streaming_sends_progress_as_reasoning_before_the_answer():
    evs = events(client(True).post("/v1/chat/completions", json=BODY).text)
    deltas = [e["choices"][0]["delta"] for e in evs if e["choices"]]
    thinking = "".join(d.get("reasoning_content", "") for d in deltas)
    answer = "".join(d.get("content", "") for d in deltas)
    assert "Reading your question…" in thinking and "Writing the answer…" in thinking
    assert answer == "Final answer."
    first_answer = next(i for i, d in enumerate(deltas) if "content" in d)
    last_thinking = max(i for i, d in enumerate(deltas) if "reasoning_content" in d)
    assert last_thinking < first_answer


def test_progress_is_off_by_default_and_never_in_non_streaming_replies():
    off = events(client(False).post("/v1/chat/completions", json=BODY).text)
    assert all("reasoning_content" not in e["choices"][0]["delta"] for e in off if e["choices"])
    body = client(True).post("/v1/chat/completions", json={**BODY, "stream": False}).json()
    assert body["choices"][0]["message"]["content"] == "Final answer."


def test_markdown_in_the_topic_or_the_title_cannot_become_a_link_image_or_citation():
    sneaky = "![x](http://evil.example/a) see [1] and `code`"
    line = progress.after("understand", state(understanding=Understanding(intent=Intent.PREREQUISITES, concept=sneaky)))
    assert all(ch not in line for ch in "[]()!`/:<>")  # nothing that can form a link, image, citation or tag
    target = node_summary(name="Nice name [1](http://evil.example) ![i](x)")
    found = progress.after("resolve", state(target=target))
    assert all(ch not in found for ch in "[]()!`/:<>")


def test_no_prerequisites_means_no_collected_writing_or_checking_lines():
    only_target = state(evidence=[Evidence(ref=1, node=node_summary())])
    assert progress.after("retrieve", only_target) is None
    assert progress.after("synthesize", only_target) is None


def test_the_count_ignores_the_target_and_an_aligned_standard():
    ev = [Evidence(ref=1, node=node_summary()), Evidence(ref=2, node=node_summary(), aligned=True),
          Evidence(ref=3, node=node_summary(), distance=1)]
    assert progress.after("retrieve", state(evidence=ev)) == "Collected 1 prerequisite. Writing the answer…"


def test_a_node_error_after_some_progress_is_still_a_safe_refusal_and_earlier_lines_were_sent():
    class Broken(FakeTools):
        def find_standard_by_code(self, *a, **k):
            raise RuntimeError("tool bug")

    lines = []
    out = Pipeline(FakeChat(U), Broken()).run([{"role": "user", "content": "What comes before 8.EE.C.8?"}], lines.append)
    assert out.status is Status.REFUSED
    assert lines[:2] == [progress.START, "Looking up 8.EE.C.8 in the knowledge graph…"]


class CapturingRunner:
    """Keeps the messages it was given so a test can see what the API passed on."""

    def __init__(self):
        self.seen = None

    def run(self, msgs, on_progress=None):
        self.seen = msgs
        return State(messages=msgs, status=Status.ANSWERED, reply="ok", citations=[])


def test_a_saved_reasoning_block_is_removed_from_assistant_history():
    saved = ('Hello answer\n\n<details type="reasoning" done="true" duration="3">\n<summary>Thought for 3 seconds</summary>\n'
             '> Reading your question…\n> Looking up 5.NF.B.5…\n</details>\n')
    runner = CapturingRunner()
    cfg = OrchestratorSettings(ORCH_SHOW_AUDIT=False, ORCH_SHOW_PROGRESS=True)
    body = {"messages": [{"role": "user", "content": "hi"}, {"role": "assistant", "content": saved},
                         {"role": "user", "content": "and then?"}]}
    assert TestClient(create_app(runner, cfg)).post("/v1/chat/completions", json=body).status_code == 200
    assistant = next(m["content"] for m in runner.seen if m["role"] == "assistant")
    assert "details" not in assistant and "Thought for" not in assistant and "Looking up" not in assistant
    assert assistant.strip() == "Hello answer"


class OldStyleRunner:
    """A runner written before progress existed: run(msgs) only."""

    def run(self, msgs):
        return State(messages=msgs, status=Status.ANSWERED, reply="old runner answer", citations=[])


def test_a_runner_without_on_progress_still_works_when_progress_is_on():
    cfg = OrchestratorSettings(ORCH_SHOW_AUDIT=False, ORCH_SHOW_PROGRESS=True)
    c = TestClient(create_app(OldStyleRunner(), cfg))
    streamed = events(c.post("/v1/chat/completions", json=BODY).text)
    assert "old runner answer" in "".join(e["choices"][0]["delta"].get("content", "") for e in streamed if e["choices"])
    assert c.post("/v1/chat/completions", json={**BODY, "stream": False}).status_code == 200


def test_a_new_step_adds_its_own_progress_line_without_editing_progress_py():
    @progress.line_for("custom-step")
    def _line(_state):
        return "Doing the custom step…"

    try:
        assert progress.after("custom-step", state()) == "Doing the custom step…"
    finally:
        progress.LINES.pop("custom-step")
    assert progress.after("custom-step", state()) is None
