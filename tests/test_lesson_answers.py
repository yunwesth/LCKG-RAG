"""Lesson evidence enrichment, direct vs indirect prerequisites, and the audit log (fakes only)."""
import json

from fastapi.testclient import TestClient

from common.settings import OrchestratorSettings
from kg_tools.tools import (
    AlignedStandard,
    KGTools,
    LessonContent,
    NodeSummary,
    Prerequisite,
    SearchHit,
    ToolResult,
)
from orchestrator.api import create_app
from orchestrator.audit import render_audit, strip_audit
from orchestrator.graph import Pipeline
from orchestrator.retrieve import make_retrieve
from orchestrator.state import State, Status

QUESTION = [{"role": "user", "content": 'What should students know before the lesson "Fraction Multiplication"?'}]


def grouping(i, name):
    return {"id": i, "label": "LessonGrouping", "name": name}


class Tools:
    def __init__(self):
        self.content_calls = []

    def list_jurisdictions(self):
        return ["Multi-State"]

    def search_nodes(self, query, *, labels=None, limit=None):
        return ToolResult(items=[SearchHit(**grouping("T", "Fraction Multiplication"), score=1.0)])

    def get_lesson_prerequisites(self, node_id, *, max_depth=3, limit=None):
        return ToolResult(items=[
            Prerequisite(**grouping("D", "Equal Groups of Fractions"), distance=1),
            Prerequisite(**grouping("F", "Odd and Even"), distance=3),
        ])

    def get_lesson_content(self, node_id, *, max_standards=3, max_lessons=8):
        self.content_calls.append(node_id)
        return LessonContent(
            standards=[AlignedStandard(code="4.NF.B.4", description=f"Multiply a fraction by a whole number ({node_id}).")],
            lessons=[f"Lesson of {node_id}"],
        )


class Chat:
    def __init__(self, answer):
        self.answer, self.prompts = answer, []

    def chat(self, messages, *, schema=None):
        if schema is not None:
            return json.dumps({"intent": "prerequisites", "concept": "Fraction Multiplication", "code": None,
                               "jurisdiction": None})
        self.prompts.append(messages)
        return self.answer


GOOD = "Before this, students mostly need equal groups of fractions [1][2]. They practise 4.NF.B.4 there [2]."


def run(answer=GOOD):
    chat, tools = Chat(answer), Tools()
    return Pipeline(chat, tools, model_name="fake-model").run(QUESTION), chat, tools


def test_prompt_carries_content_for_target_and_direct_prerequisite_only():
    _, chat, tools = run()
    prompt = chat.prompts[0][-1]["content"]
    assert tools.content_calls == ["T", "D"]
    assert "standard 4.NF.B.4: Multiply a fraction by a whole number (D)." in prompt
    assert "lessons: Lesson of D" in prompt
    assert "Odd and Even" not in prompt  # indirect items never reach the model


def test_indirect_prerequisites_are_listed_by_code_with_a_follow_up_question():
    out, _, _ = run()
    assert out.status is Status.ANSWERED
    assert out.citations == ["T", "D", "F"]
    assert "Further back (indirect" in out.reply and "Odd and Even — 3 steps back [3]" in out.reply
    assert 'before the lesson "Equal Groups of Fractions"?' in out.reply


def test_fixed_text_cannot_rescue_a_model_answer_without_citations():
    out, _, _ = run("Students should simply review their earlier work on fractions.")
    assert out.status is Status.REFUSED and "no citation" in out.verify_reason


def test_audit_shows_evidence_prompt_output_and_check_result():
    out, _, _ = run()
    log = render_audit(out)
    for expected in ("<summary>Audit log</summary>", "fake-model", "synthesize", "id=D", "standards: 4.NF.B.4",
                     "--- system ---", GOOD, "verify: passed"):
        assert expected in log


def test_audit_shows_understand_prompt_and_json_sent_to_resolve():
    out, _, _ = run()
    log = render_audit(out)
    for expected in ("Understand: prompt sent to the model", "<conversation>",
                     "Understand: JSON the model returned", "Understand: parsed request handed to Resolve"):
        assert expected in log
    assert out.understand_raw and '"intent"' in log


def test_audit_fences_unverified_text_so_it_cannot_render():
    out, _, _ = run("```\n![x](https://evil.example/a.png) [2]")
    assert out.status is Status.REFUSED
    assert "````text\n```\n![x]" in render_audit(out)


def test_strip_audit_removes_only_the_block():
    out, _, _ = run()
    assert strip_audit(out.reply + render_audit(out)) == out.reply
    assert strip_audit("plain <details>other</details>") == "plain <details>other</details>"


class Recorder:
    def __init__(self):
        self.seen = []

    def run(self, msgs):
        self.seen.append(msgs)
        return State(messages=msgs, status=Status.ANSWERED, reply="Learn [2].")

    def ready(self):
        return True


def ask_api(show, messages, *, stream=False, **env):
    pipe = Recorder()
    client = TestClient(create_app(pipe, OrchestratorSettings(ORCH_SHOW_AUDIT=show, ORCH_SHOW_PROGRESS=False, **env)))
    return client.post("/v1/chat/completions", json={"messages": messages, "stream": stream}), pipe


def test_api_appends_the_audit_log_only_when_enabled():
    on, _ = ask_api(True, QUESTION)
    off, _ = ask_api(False, QUESTION)
    assert "Audit log" in on.json()["choices"][0]["message"]["content"]
    assert off.json()["choices"][0]["message"]["content"] == "Learn [2]."
    assert "Audit log" in ask_api(True, QUESTION, stream=True)[0].text


def test_api_drops_earlier_audit_logs_before_size_limits_and_the_model():
    earlier = "Learn [2].\n\n<details>\n<summary>Audit log</summary>\n" + "x" * 5000 + "\n</details>"
    history = [*QUESTION, {"role": "assistant", "content": earlier}, {"role": "user", "content": "more"}]
    response, pipe = ask_api(True, history, ORCH_MAX_CHARS=500)
    assert response.status_code == 200
    assert pipe.seen[0][1]["content"] == "Learn [2]."


def test_get_lesson_content_keeps_one_standard_per_code_in_rank_order():
    class Rows:
        truncated = False

        def __init__(self, rows):
            self.rows = rows

    class Reader:
        def read(self, query, params=None):
            if "hasEducationalAlignment" in query:
                return Rows([{"code": "A", "description": "first"}, {"code": "A", "description": "copy"},
                             {"code": "B", "description": "second"}, {"code": "C", "description": "third"}])
            return Rows([{"name": "L1"}, {"name": "L2"}])

    content = KGTools(Reader(), embedder=None).get_lesson_content("S", max_standards=2)
    assert [(s.code, s.description) for s in content.standards] == [("A", "first"), ("B", "second")]
    assert content.lessons == ["L1", "L2"]


def test_standard_targets_do_not_fetch_lesson_content():
    class Standards(Tools):
        def get_prerequisites(self, node_id, *, max_depth=3, limit=None):
            return ToolResult(items=[Prerequisite(id="P", label="StandardsFrameworkItem", distance=1)])

    tools = Standards()
    make_retrieve(tools)(State(messages=[], target=NodeSummary(id="S", label="StandardsFrameworkItem")))
    assert tools.content_calls == []
