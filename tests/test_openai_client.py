"""OpenAI-compatible model client (vLLM and others): request shape, answers, retries, the API key. No network."""
import json

import httpx
import pytest

from common.errors import LLMUnavailable
from common.openai_client import OpenAIChatClient, OpenAIEmbedClient
from common.settings import ChatApiSettings, EmbedApiSettings

KEY = "sk-test-key-123"
HI = [{"role": "user", "content": "hi"}]


def chat_client(handler, retries=2, sleep=lambda _s: None, **env):
    cfg = {"CHAT_API_BASE_URL": "http://localhost:8000/v1", "CHAT_API_MODEL": "chat-m", "CHAT_API_MAX_RETRIES": retries}
    s = ChatApiSettings(_env_file=None, **{**cfg, **env})
    return OpenAIChatClient(s, transport=httpx.MockTransport(handler), sleep=sleep)


def embed_client(handler, retries=2, **env):
    cfg = {"EMBED_API_BASE_URL": "http://localhost:8001/v1", "EMBED_API_MODEL": "embed-m", "EMBED_API_MAX_RETRIES": retries}
    s = EmbedApiSettings(_env_file=None, **{**cfg, **env})
    return OpenAIEmbedClient(s, transport=httpx.MockTransport(handler), sleep=lambda _s: None)


def answer(text):
    return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": text}}]})


def recorder(seen, text="ok"):
    def handler(req):
        seen.append(req)
        return answer(text)
    return handler


def body(req):
    return json.loads(req.content)


def test_chat_posts_model_and_messages_to_the_chat_completions_path():
    seen = []
    out = chat_client(recorder(seen, "hello")).chat(HI)
    assert out == "hello"
    assert str(seen[0].url) == "http://localhost:8000/v1/chat/completions" and seen[0].method == "POST"
    assert body(seen[0]) == {"model": "chat-m", "messages": HI, "stream": False}


def test_a_trailing_slash_in_the_base_url_gives_the_same_path():
    seen = []
    chat_client(recorder(seen), CHAT_API_BASE_URL="http://localhost:8000/v1/").chat(HI)
    assert str(seen[0].url) == "http://localhost:8000/v1/chat/completions"


def test_schema_is_sent_as_a_json_schema_response_format_only_when_given():
    seen = []
    schema = {"type": "object", "properties": {"intent": {"type": "string"}}, "required": ["intent"]}
    c = chat_client(recorder(seen, '{"intent":"lookup"}'))
    assert c.chat(HI, schema=schema) == '{"intent":"lookup"}'
    fmt = body(seen[0])["response_format"]
    assert fmt["type"] == "json_schema" and fmt["json_schema"]["schema"] == schema
    assert isinstance(fmt["json_schema"]["name"], str) and fmt["json_schema"]["name"]
    c.chat(HI)
    assert "response_format" not in body(seen[1])


def test_temperature_is_sent_only_when_configured():
    seen = []
    chat_client(recorder(seen)).chat(HI)
    assert "temperature" not in body(seen[0])
    chat_client(recorder(seen), CHAT_API_TEMPERATURE=0).chat(HI)
    assert body(seen[1])["temperature"] == 0.0


def test_extra_body_from_config_is_merged_into_the_request():
    seen = []
    extra = '{"chat_template_kwargs": {"enable_thinking": false}, "max_tokens": 900}'
    chat_client(recorder(seen), CHAT_API_EXTRA_BODY=extra).chat(HI)
    sent = body(seen[0])
    assert sent["chat_template_kwargs"] == {"enable_thinking": False} and sent["max_tokens"] == 900


def test_extra_body_cannot_replace_the_fields_the_client_owns():
    seen = []
    extra = ('{"model": "other", "messages": [], "stream": true, "temperature": 2,'
             ' "response_format": {"type": "text"}}')
    schema = {"type": "object"}
    chat_client(recorder(seen), CHAT_API_EXTRA_BODY=extra, CHAT_API_TEMPERATURE=0).chat(HI, schema=schema)
    sent = body(seen[0])
    assert (sent["model"], sent["messages"], sent["stream"], sent["temperature"]) == ("chat-m", HI, False, 0.0)
    assert sent["response_format"]["type"] == "json_schema"


def test_api_key_is_sent_as_a_bearer_token_only_when_set():
    seen = []
    chat_client(recorder(seen)).chat(HI)
    assert "authorization" not in seen[0].headers
    chat_client(recorder(seen), CHAT_API_KEY=KEY).chat(HI)
    assert seen[1].headers["authorization"] == f"Bearer {KEY}"


@pytest.mark.parametrize("payload", [
    {"choices": []},
    {},
    {"choices": [{"message": {"content": None}}]},
    {"choices": [{"message": {}}]},
    {"choices": "nope"},
    ["not", "an", "object"],
])
def test_an_answer_without_text_fails_typed(payload):
    c = chat_client(lambda req: httpx.Response(200, json=payload))
    with pytest.raises(LLMUnavailable):
        c.chat(HI)


@pytest.mark.parametrize("text", ["", "   "])
def test_an_empty_answer_is_returned_as_it_is_like_ollama(text):
    # the pipeline already handles empty model text (Understand fails closed, chat falls back to the fixed guidance)
    assert chat_client(lambda req: answer(text)).chat(HI) == text


def test_a_reply_that_is_not_json_fails_typed():
    c = chat_client(lambda req: httpx.Response(200, text="<html>proxy error</html>"))
    with pytest.raises(LLMUnavailable):
        c.chat(HI)


def test_retries_5xx_then_succeeds():
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        return httpx.Response(503, text="busy") if calls["n"] < 3 else answer("ok")

    assert chat_client(handler, retries=3).chat(HI) == "ok"
    assert calls["n"] == 3


def test_gives_up_after_retries_and_fails_typed():
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        return httpx.Response(500)

    with pytest.raises(LLMUnavailable):
        chat_client(handler, retries=1).chat(HI)
    assert calls["n"] == 2


def test_4xx_is_not_retried():
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        return httpx.Response(400, text="prompt is longer than the model's context")

    with pytest.raises(LLMUnavailable, match="context"):
        chat_client(handler, retries=3).chat(HI)
    assert calls["n"] == 1


def test_connection_errors_are_retried_with_a_growing_wait():
    calls, waits = {"n": 0}, []

    def handler(req):
        calls["n"] += 1
        if calls["n"] < 3:
            raise httpx.ConnectError("connection refused", request=req)
        return answer("ok")

    assert chat_client(handler, retries=3, sleep=waits.append).chat(HI) == "ok"
    assert calls["n"] == 3 and waits == [0.5, 1.0]


def test_the_final_error_tells_a_failing_server_from_an_unreachable_one():
    with pytest.raises(LLMUnavailable, match=r"503.*out of memory"):
        chat_client(lambda req: httpx.Response(503, text="CUDA out of memory"), retries=1).chat(HI)

    def down(req):
        raise httpx.ConnectError("connection refused", request=req)

    with pytest.raises(LLMUnavailable, match="unreachable"):
        chat_client(down, retries=1).chat(HI)


def test_server_text_in_an_error_cannot_forge_terminal_lines():
    c = chat_client(lambda req: httpx.Response(400, text="bad request\nPASS  models: all fine\x1b[31m"))
    with pytest.raises(LLMUnavailable) as e:
        c.chat(HI)
    assert "\n" not in str(e.value) and "\x1b" not in str(e.value) and "bad request" in str(e.value)


def test_proxy_variables_of_the_shell_are_not_used():
    # the model server's URL is explicit config; a stray HTTP_PROXY must not reroute questions and the key
    assert chat_client(recorder([]))._http.trust_env is False


def test_the_api_key_never_appears_in_an_error():
    def refused(req):
        return httpx.Response(401, text=f"invalid key {req.headers['authorization']}")

    def down(req):
        raise httpx.ConnectError("connection refused", request=req)

    def across_the_cut(req):
        return httpx.Response(401, text="x" * 195 + KEY)

    for handler in (refused, down, across_the_cut):
        with pytest.raises(LLMUnavailable) as e:
            chat_client(handler, retries=0, CHAT_API_KEY=KEY).chat(HI)
        assert KEY not in str(e.value) and KEY[:5] not in str(e.value) and KEY not in repr(e.value)


def test_has_model_reads_the_models_list():
    seen = []

    def handler(req):
        seen.append(req)
        return httpx.Response(200, json={"object": "list", "data": [{"id": "chat-m"}, {"id": "other"}]})

    c = chat_client(handler)
    assert c.has_model("chat-m") and not c.has_model("chat") and not c.has_model("Chat-M")
    assert str(seen[0].url) == "http://localhost:8000/v1/models" and seen[0].method == "GET"


def test_a_model_list_in_an_unknown_shape_fails_typed():
    for payload in ({"data": 5}, {"data": [{"name": "chat-m"}]}, {}, []):
        c = chat_client(lambda req, payload=payload: httpx.Response(200, json=payload))
        with pytest.raises(LLMUnavailable):
            c.has_model("chat-m")


def test_embed_sends_the_configured_model_and_returns_vectors_in_input_order():
    seen = []

    def handler(req):
        seen.append(req)
        # servers may answer out of order; `index` says which input a vector belongs to
        return httpx.Response(200, json={"data": [{"index": 1, "embedding": [0.3, 0.4]},
                                                  {"index": 0, "embedding": [0.1, 0.2]}]})

    out = embed_client(handler).embed(["a", "b"])
    assert out == [[0.1, 0.2], [0.3, 0.4]]
    assert str(seen[0].url) == "http://localhost:8001/v1/embeddings"
    assert body(seen[0]) == {"model": "embed-m", "input": ["a", "b"], "encoding_format": "float"}


@pytest.mark.parametrize("payload", [
    {"data": [{"index": 0, "embedding": [0.1]}]},           # one vector for two texts
    {"data": [{"index": 0}, {"index": 1}]},                 # no vectors
    {"data": [{"index": 0, "embedding": [0.1]}, {"index": 1, "embedding": None}]},   # a vector that is not a list
    {"data": [{"index": 0, "embedding": [0.1]}, {"index": 1, "embedding": "AAAA"}]},  # base64 instead of numbers
    {"data": [{"index": 0, "embedding": [0.1]}, {"index": 0, "embedding": [0.2]}]},  # the same index twice
    {},
])
def test_embed_with_missing_vectors_fails_typed(payload):
    c = embed_client(lambda req: httpx.Response(200, json=payload))
    with pytest.raises(LLMUnavailable):
        c.embed(["a", "b"])


def test_embedding_nothing_asks_the_server_nothing():
    calls = []
    assert embed_client(lambda req: calls.append(req)).embed([]) == []
    assert calls == []


def test_embed_key_is_sent_and_4xx_is_not_retried():
    calls = []

    def handler(req):
        calls.append(req)
        return httpx.Response(404, text="model not found")

    with pytest.raises(LLMUnavailable):
        embed_client(handler, retries=3, EMBED_API_KEY=KEY).embed(["x"])
    assert len(calls) == 1 and calls[0].headers["authorization"] == f"Bearer {KEY}"
