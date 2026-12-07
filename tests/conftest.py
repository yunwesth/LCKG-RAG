"""Shared test setup.

The local `.env` holds the demo's `ORCH_API_KEY` (owner, 2026-12-04). Settings read `.env`, so without this every API
test would get 401. An environment variable wins over the `.env` file, so blank it here; a test that needs a key
passes it to `OrchestratorSettings` itself.
"""
import pytest


@pytest.fixture(autouse=True)
def _no_api_key_from_local_env(monkeypatch):
    monkeypatch.setenv("ORCH_API_KEY", "")


@pytest.fixture(autouse=True)
def _no_model_backend_from_the_shell(monkeypatch):
    """Live runs export `.env` (`set -a; . ./.env`). A CHAT_API_* or EMBED_API_* value left in the shell would then
    leak into every settings object a test builds, so tests start without them and pass what they need."""
    import os
    for name in list(os.environ):
        if name in ("CHAT_BACKEND", "EMBED_BACKEND") or name.startswith(("CHAT_API_", "EMBED_API_")):
            monkeypatch.delenv(name)
