"""Choosing the model clients from config: Ollama by default, an OpenAI-compatible server (vLLM) when asked."""
import pytest
from pydantic import ValidationError

from common import model_clients
from common.ollama_client import OllamaClient
from common.openai_client import OpenAIChatClient, OpenAIEmbedClient
from common.settings import ChatApiSettings, EmbedApiSettings, ModelBackendSettings, OllamaSettings

OLLAMA = {"OLLAMA_CHAT_MODEL": "ollama-chat", "OLLAMA_EMBED_MODEL": "ollama-embed"}
CHAT_API = {"CHAT_API_BASE_URL": "http://localhost:8000/v1", "CHAT_API_MODEL": "api-chat"}
EMBED_API = {"EMBED_API_BASE_URL": "http://localhost:8001/v1", "EMBED_API_MODEL": "api-embed"}


def no_ollama():
    raise AssertionError("Ollama settings must not be read when no backend is Ollama")


@pytest.fixture
def config(monkeypatch):
    """Sets the settings the factory reads, without touching the real `.env`."""
    def use(chat="ollama", embed="ollama", ollama=True):
        backends = ModelBackendSettings(_env_file=None, CHAT_BACKEND=chat, EMBED_BACKEND=embed)
        monkeypatch.setattr(model_clients, "model_backend_settings", lambda: backends)
        monkeypatch.setattr(model_clients, "ollama_settings",
                            (lambda: OllamaSettings(_env_file=None, **OLLAMA)) if ollama else no_ollama)
        monkeypatch.setattr(model_clients, "chat_api_settings", lambda: ChatApiSettings(_env_file=None, **CHAT_API))
        monkeypatch.setattr(model_clients, "embed_api_settings", lambda: EmbedApiSettings(_env_file=None, **EMBED_API))
    return use


def built():
    chat, embedder = model_clients.build_chat_model(), model_clients.build_embedder()
    chat.close()
    embedder.close()
    return chat, embedder


def test_backends_default_to_ollama(monkeypatch):
    for var in ("CHAT_BACKEND", "EMBED_BACKEND"):
        monkeypatch.delenv(var, raising=False)
    s = ModelBackendSettings(_env_file=None)
    assert (s.chat, s.embed) == ("ollama", "ollama")


def test_default_config_builds_ollama_clients_for_both(config):
    config()
    chat, embedder = built()
    assert isinstance(chat, OllamaClient) and isinstance(embedder, OllamaClient)
    assert (model_clients.chat_model_name(), model_clients.embed_model_name()) == ("ollama-chat", "ollama-embed")


def test_chat_can_move_to_the_api_while_embeddings_stay_on_ollama(config):
    config(chat="openai_compatible")
    chat, embedder = built()
    assert isinstance(chat, OpenAIChatClient) and isinstance(embedder, OllamaClient)
    assert (model_clients.chat_model_name(), model_clients.embed_model_name()) == ("api-chat", "ollama-embed")


def test_both_on_the_api_never_read_the_ollama_settings(config):
    config(chat="openai_compatible", embed="openai_compatible", ollama=False)
    chat, embedder = built()
    assert isinstance(chat, OpenAIChatClient) and isinstance(embedder, OpenAIEmbedClient)
    assert (model_clients.chat_model_name(), model_clients.embed_model_name()) == ("api-chat", "api-embed")


def test_built_clients_offer_what_the_pipeline_and_the_healthcheck_use(config):
    for chat_backend in ("ollama", "openai_compatible"):
        config(chat=chat_backend, embed=chat_backend)
        chat, embedder = built()
        assert callable(chat.chat) and callable(chat.close) and callable(chat.has_model)
        assert callable(embedder.embed) and callable(embedder.close) and callable(embedder.has_model)


def test_an_unknown_backend_is_rejected():
    for bad in ({"CHAT_BACKEND": "vllm"}, {"EMBED_BACKEND": "openai"}, {"CHAT_BACKEND": ""}):
        with pytest.raises(ValidationError):
            ModelBackendSettings(_env_file=None, **bad)


def test_the_api_needs_a_url_and_a_model_from_config(monkeypatch):
    for var in (*CHAT_API, *EMBED_API):
        monkeypatch.delenv(var, raising=False)
    # no code default for a URL or a model name (masterplan rule 5), and an empty value is not a value
    for missing in ({}, {"CHAT_API_BASE_URL": "http://localhost:8000/v1"}, {"CHAT_API_MODEL": "m"},
                    {**CHAT_API, "CHAT_API_MODEL": ""}, {**CHAT_API, "CHAT_API_BASE_URL": ""},
                    {**CHAT_API, "CHAT_API_BASE_URL": "spark:8000/v1"}, {**CHAT_API, "CHAT_API_BASE_URL": "ftp://spark/v1"},
                    {**CHAT_API, "CHAT_API_BASE_URL": "http://user:pw@localhost:8000/v1"}):
        with pytest.raises(ValidationError):
            ChatApiSettings(_env_file=None, **missing)
    for missing in ({}, {**EMBED_API, "EMBED_API_MODEL": ""}, {**EMBED_API, "EMBED_API_BASE_URL": "spark"}):
        with pytest.raises(ValidationError):
            EmbedApiSettings(_env_file=None, **missing)


def test_plain_http_to_another_machine_needs_an_explicit_yes():
    # questions and student records would cross the network unencrypted; a tunnel to localhost or https is fine
    for url in ("http://localhost:8001/v1", "http://127.0.0.1:8001/v1", "http://[::1]:8001/v1", "https://spark.example/v1"):
        assert ChatApiSettings(_env_file=None, CHAT_API_BASE_URL=url, CHAT_API_MODEL="m").base_url == url
        assert EmbedApiSettings(_env_file=None, EMBED_API_BASE_URL=url, EMBED_API_MODEL="m").base_url == url
    remote = "http://10.0.0.5:8000/v1"
    with pytest.raises(ValidationError, match="CHAT_API_ALLOW_PLAINTEXT"):
        ChatApiSettings(_env_file=None, CHAT_API_BASE_URL=remote, CHAT_API_MODEL="m")
    with pytest.raises(ValidationError, match="EMBED_API_ALLOW_PLAINTEXT"):
        EmbedApiSettings(_env_file=None, EMBED_API_BASE_URL=remote, EMBED_API_MODEL="m")
    assert ChatApiSettings(_env_file=None, CHAT_API_BASE_URL=remote, CHAT_API_MODEL="m",
                           CHAT_API_ALLOW_PLAINTEXT=True).base_url == remote
    assert EmbedApiSettings(_env_file=None, EMBED_API_BASE_URL=remote, EMBED_API_MODEL="m",
                            EMBED_API_ALLOW_PLAINTEXT=True).base_url == remote


def test_extra_body_must_be_a_json_object_and_may_be_left_out(monkeypatch):
    monkeypatch.delenv("CHAT_API_EXTRA_BODY", raising=False)
    assert ChatApiSettings(_env_file=None, **CHAT_API).extra_body == {}
    assert ChatApiSettings(_env_file=None, **CHAT_API, CHAT_API_EXTRA_BODY="").extra_body == {}
    ok = ChatApiSettings(_env_file=None, **CHAT_API, CHAT_API_EXTRA_BODY='{"chat_template_kwargs": {"enable_thinking": false}}')
    assert ok.extra_body == {"chat_template_kwargs": {"enable_thinking": False}}
    for bad in ("[1, 2]", "not json", '"text"', "{'single': 1}"):
        with pytest.raises(ValidationError):
            ChatApiSettings(_env_file=None, **CHAT_API, CHAT_API_EXTRA_BODY=bad)


def test_extra_body_survives_a_dotenv_file_with_single_quotes(tmp_path, monkeypatch):
    for var in (*CHAT_API, "CHAT_API_EXTRA_BODY", "CHAT_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    env = tmp_path / ".env"
    env.write_text(
        "CHAT_API_BASE_URL=http://localhost:8001/v1\nCHAT_API_MODEL=qwen3.6-35b-a3b\n"
        "CHAT_API_EXTRA_BODY='{\"chat_template_kwargs\":{\"enable_thinking\":false}}'\n"
    )
    s = ChatApiSettings(_env_file=env)
    assert s.extra_body == {"chat_template_kwargs": {"enable_thinking": False}} and s.model == "qwen3.6-35b-a3b"


def test_the_api_key_is_a_secret():
    s = ChatApiSettings(_env_file=None, **CHAT_API, CHAT_API_KEY="sk-hidden-1")
    assert "sk-hidden-1" not in repr(s) and s.api_key.get_secret_value() == "sk-hidden-1"
    e = EmbedApiSettings(_env_file=None, **EMBED_API, EMBED_API_KEY="sk-hidden-2")
    assert "sk-hidden-2" not in repr(e)
