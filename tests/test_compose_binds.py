"""docker-compose files: nothing is published beyond the machine unless .env says so.

Every published port is loopback only, with one exception: Open WebUI's bind address and port come from .env
(WEBUI_BIND, WEBUI_PORT, default loopback) so the chat page can be opened on a LAN without editing the compose file.
Neo4j stays on loopback always: only the orchestrator needs it, and it has no read-only user (read-only is enforced in
code).
"""
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
COMPOSE_FILES = ["docker-compose.yml", "docker-compose.langfuse.yml"]
WEBUI_PORT_ENTRY = "${WEBUI_BIND:-127.0.0.1}:${WEBUI_PORT:-3000}:8080"


def _services(name: str) -> dict:
    return yaml.safe_load((ROOT / name).read_text())["services"]


def _expand_default(entry: str) -> str:
    """Replace ${NAME:-default} by default, so the published address can be read as it is with an empty .env."""
    return re.sub(r"\$\{[A-Z_]+:-([^}]*)\}", r"\1", entry)


@pytest.mark.parametrize("name", COMPOSE_FILES)
def test_every_published_port_is_loopback_unless_it_is_the_webui_switch(name):
    for service, spec in _services(name).items():
        assert spec.get("network_mode") != "host", f"{name}: {service} uses the host network"
        for entry in spec.get("ports", []):
            assert isinstance(entry, str), f"{name}: {service} uses the long port syntax, extend this test: {entry}"
            if service == "open-webui":
                continue   # checked below
            assert entry.startswith("127.0.0.1:"), f"{name}: {service} publishes {entry}"


def test_neo4j_bind_is_always_loopback():
    # the ports themselves may come from .env, the bind address may not
    for entry in _services("docker-compose.yml")["neo4j"]["ports"]:
        assert entry.startswith("127.0.0.1:"), entry


def test_open_webui_publishes_exactly_one_port_and_defaults_to_loopback():
    ports = _services("docker-compose.yml")["open-webui"]["ports"]
    assert ports == [WEBUI_PORT_ENTRY]   # also pins the variable names the docs and .env.example use
    assert _expand_default(ports[0]) == "127.0.0.1:3000:8080"


@pytest.mark.parametrize("var", ["WEBUI_BIND", "WEBUI_PORT"])
def test_env_example_documents_the_lan_switch_commented_out(var):
    text = (ROOT / ".env.example").read_text()
    # commented out: copying the template must not open anything to the network
    assert re.search(rf"^# ?{var}=", text, re.MULTILINE)
    assert not re.search(rf"^\s*{var}=", text, re.MULTILINE)
