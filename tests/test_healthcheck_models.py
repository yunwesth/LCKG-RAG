"""healthcheck: the model checks ask whichever backend `.env` chose, and say which model is missing."""
import pytest

from common.errors import RagError
from scripts import healthcheck


class Server:
    """A model client as the factory returns it: knows which names the server lists."""

    def __init__(self, listed, vector=(0.0,) * 4):
        self.listed, self.vector, self.closed = listed, list(vector), False

    def has_model(self, name):
        return name in self.listed

    def embed(self, texts):
        return [self.vector for _ in texts]

    def close(self):
        self.closed = True


def use(monkeypatch, chat, embedder):
    monkeypatch.setattr(healthcheck, "build_chat_model", lambda: chat)
    monkeypatch.setattr(healthcheck, "build_embedder", lambda: embedder)
    monkeypatch.setattr(healthcheck, "chat_model_name", lambda: "chat-m")
    monkeypatch.setattr(healthcheck, "embed_model_name", lambda: "embed-m")


def test_models_pass_when_each_server_lists_its_model(monkeypatch):
    chat, embedder = Server({"chat-m"}), Server({"embed-m"})
    use(monkeypatch, chat, embedder)
    out = healthcheck.check_models()
    assert "chat-m" in out and "embed-m" in out
    assert chat.closed and embedder.closed


def test_a_missing_model_is_named_and_both_clients_are_still_closed(monkeypatch):
    chat, embedder = Server({"another"}), Server({"embed-m"})
    use(monkeypatch, chat, embedder)
    with pytest.raises(RagError) as e:
        healthcheck.check_models()
    assert "chat-m" in str(e.value) and "embed-m" not in str(e.value)
    assert chat.closed and embedder.closed


def test_embedding_dimension_comes_from_the_chosen_embedder(monkeypatch):
    embedder = Server({"embed-m"}, vector=(0.1,) * 1024)
    use(monkeypatch, Server(set()), embedder)
    assert "1024" in healthcheck.check_embedding_dimension()
    assert embedder.closed
