"""Shared test setup.

The local `.env` holds the demo's `ORCH_API_KEY` (owner, 2026-12-04). Settings read `.env`, so without this every API
test would get 401. An environment variable wins over the `.env` file, so blank it here; a test that needs a key
passes it to `OrchestratorSettings` itself.
"""
import pytest


@pytest.fixture(autouse=True)
def _no_api_key_from_local_env(monkeypatch):
    monkeypatch.setenv("ORCH_API_KEY", "")
