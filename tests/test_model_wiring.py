"""wiring: the pipeline gets its chat model and its embedder from the config-driven factory, never a named client."""
from common.settings import StudentDbSettings
from orchestrator import wiring


class Client:
    def __init__(self, role):
        self.role = role

    def close(self):
        pass


class Reader:
    def ping(self):
        return True

    def close(self):
        pass


def build(monkeypatch):
    """build_pipeline() with every outside dependency replaced; returns what Pipeline was given."""
    chat, embedder, seen = Client("chat"), Client("embed"), {}
    monkeypatch.setattr(wiring, "build_chat_model", lambda: chat)
    monkeypatch.setattr(wiring, "build_embedder", lambda: embedder)
    monkeypatch.setattr(wiring, "chat_model_name", lambda: "served-name")
    monkeypatch.setattr(wiring, "Neo4jReader", lambda _settings: Reader())
    monkeypatch.setattr(wiring, "KGTools", lambda reader, emb: ("kg-tools", emb))
    monkeypatch.setattr(wiring, "student_db_settings", lambda: StudentDbSettings(_env_file=None, STUDENT_DB_ENABLED=False))
    monkeypatch.setattr(wiring, "build_tracer", lambda: None)
    monkeypatch.setattr(wiring, "Pipeline", lambda *args, **kwargs: seen.update(args=args, kwargs=kwargs) or "pipeline")
    assert wiring.build_pipeline() == "pipeline"
    return chat, embedder, seen


def test_the_chat_model_and_the_embedder_come_from_the_factory(monkeypatch):
    chat, embedder, seen = build(monkeypatch)
    assert seen["args"][0] is chat                       # the model that writes
    assert seen["args"][1] == ("kg-tools", embedder)     # search uses the embedder, which may be another server


def test_both_clients_are_closed_with_the_pipeline(monkeypatch):
    chat, embedder, seen = build(monkeypatch)
    closers = seen["kwargs"]["closers"]
    assert chat.close in closers and embedder.close in closers


def test_the_traced_model_name_is_the_chosen_backends_model(monkeypatch):
    _, _, seen = build(monkeypatch)
    assert seen["kwargs"]["model_name"] == "served-name"


def test_wiring_no_longer_names_a_concrete_model_client():
    assert not hasattr(wiring, "OllamaClient") and not hasattr(wiring, "ollama_settings")
