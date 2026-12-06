import pytest
from pydantic import ValidationError

from common.settings import Neo4jSettings, OllamaSettings


def test_neo4j_defaults_and_env(monkeypatch):
    monkeypatch.setenv("NEO4J_PASSWORD", "s3cret-pw")
    monkeypatch.setenv("NEO4J_RESULT_LIMIT", "10")
    s = Neo4jSettings(_env_file=None)
    assert s.uri == "bolt://localhost:7687"
    assert s.result_limit == 10
    assert "s3cret-pw" not in repr(s)  # secrets never leak into logs
    assert s.password.get_secret_value() == "s3cret-pw"


def test_models_come_from_config_not_code(monkeypatch):
    monkeypatch.delenv("OLLAMA_CHAT_MODEL", raising=False)
    monkeypatch.delenv("OLLAMA_EMBED_MODEL", raising=False)
    with pytest.raises(ValidationError):
        OllamaSettings(_env_file=None)  # no hardcoded model fallback (masterplan rule 5)
    monkeypatch.setenv("OLLAMA_CHAT_MODEL", "chat-x")
    monkeypatch.setenv("OLLAMA_EMBED_MODEL", "embed-y")
    s = OllamaSettings(_env_file=None)
    assert (s.chat_model, s.embed_model) == ("chat-x", "embed-y")


def test_chart_settings_default_off_and_are_bounded(monkeypatch):
    import pytest
    from pydantic import ValidationError

    from common.settings import OrchestratorSettings
    for var in ("ORCH_CHARTS", "ORCH_CHART_MAX_PIES"):
        monkeypatch.delenv(var, raising=False)
    s = OrchestratorSettings(_env_file=None)
    assert s.charts is False and s.chart_max_pies == 9
    assert OrchestratorSettings(_env_file=None, ORCH_CHARTS=True, ORCH_CHART_MAX_PIES=3).chart_max_pies == 3
    for bad in (0, 16):
        with pytest.raises(ValidationError):
            OrchestratorSettings(_env_file=None, ORCH_CHART_MAX_PIES=bad)
