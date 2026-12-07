"""Phase 1 exit check: is each external dependency reachable and as expected?

    .venv/bin/python -m scripts.healthcheck [--deep]

Each check runs independently, so one failure does not hide the others. Exits non-zero on any failure.
"""
from __future__ import annotations

import argparse
import sys
from collections.abc import Callable

from common.errors import RagError
from common.model_clients import build_chat_model, build_embedder, chat_model_name, embed_model_name
from common.settings import neo4j_settings
from kg_tools.neo4j_client import Neo4jReader
from kg_tools.schema import verify_schema


def check_neo4j() -> str:
    reader = Neo4jReader(neo4j_settings())
    try:
        if not reader.ping():
            raise RagError("Neo4j did not answer RETURN 1")
        return "reachable"
    finally:
        reader.close()


def check_schema(deep: bool) -> Callable[[], str]:
    def run() -> str:
        reader = Neo4jReader(neo4j_settings())
        try:
            report = verify_schema(reader, deep=deep)
        finally:
            reader.close()
        if not report.ok:
            raise RagError("; ".join(report.problems))
        return f"{report.total_nodes:,} nodes, {report.total_rels:,} relationships match"
    return run


def check_read_only() -> str:
    """The client must refuse writes before they reach the server."""
    from common.errors import UnsafeQuery

    reader = Neo4jReader(neo4j_settings())
    try:
        try:
            reader.read("CREATE (n:__HealthcheckShouldNeverExist) RETURN n")
        except UnsafeQuery:
            return "write attempts are rejected"
        raise RagError("write query was NOT rejected")
    finally:
        reader.close()


def check_models() -> str:
    """Does each model server list the model `.env` names? Works for Ollama and for an OpenAI-compatible server."""
    wanted = [("chat", build_chat_model, chat_model_name()), ("embed", build_embedder, embed_model_name())]
    missing = []
    # chat and embeddings may live on two servers, so each one is asked for its own model
    for role, build, name in wanted:
        client = build()
        try:
            if not client.has_model(name):
                missing.append(f"{role}={name}")
        finally:
            client.close()
    if missing:
        raise RagError(f"not on the model server: {', '.join(missing)} "
                       "(Ollama: run `ollama pull <tag>`; vLLM: use a name from --served-model-name)")
    return ", ".join(f"{role}={name}" for role, _, name in wanted) + " available"


def check_embedding_dimension() -> str:
    client = build_embedder()
    try:
        dim = len(client.embed(["healthcheck"])[0])
        return f"embedding dimension = {dim} (record this in Neo4j metadata in Phase 2)"
    finally:
        client.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--deep", action="store_true", help="also check per-label node counts")
    args = ap.parse_args()
    checks: list[tuple[str, Callable[[], str]]] = [
        ("neo4j connection", check_neo4j),
        ("neo4j read-only guard", check_read_only),
        ("kg schema", check_schema(args.deep)),
        ("models", check_models),
        ("embedding", check_embedding_dimension),
    ]
    failed = 0
    for name, fn in checks:
        try:
            print(f"PASS  {name}: {fn()}")
        except Exception as e:  # noqa: BLE001 - report every failure, never crash the checker
            failed += 1
            print(f"FAIL  {name}: {e}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
