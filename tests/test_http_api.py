"""HTTP API — the TS/web seam. Skips cleanly if FastAPI isn't installed."""

from __future__ import annotations

import pytest

from content_engine import service
from content_engine.workspace import scaffold


def _client():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from content_engine.http_api import build_app

    return TestClient(build_app())


def _workspace(tmp_path) -> str:
    scaffold(tmp_path / "co", "Nimbus AI")
    ws = str(tmp_path / "co")
    for k, v in {
        "company.name": "Nimbus AI",
        "company.tagline": "AI for logistics",
        "solution.description": "A copilot",
        "fundraising.ask": "$1.5M",
    }.items():
        service.set_fact(ws, k, v, visibility="external_safe")
    return ws


def test_recipes_endpoint():
    resp = _client().get("/recipes")
    assert resp.status_code == 200
    assert any(r["id"] == "investor_memo" for r in resp.json())


def test_generate_endpoint(tmp_path):
    ws = _workspace(tmp_path)
    resp = _client().post(
        "/generate", json={"workspace": ws, "recipe": "one_pager", "format": "html", "mock": True}
    )
    assert resp.status_code == 200
    assert resp.json()["output_path"].endswith(".html")


def test_facts_roundtrip_and_status(tmp_path):
    ws = _workspace(tmp_path)
    client = _client()
    assert (
        client.post(
            "/facts", json={"workspace": ws, "key": "market.size", "value": "$800M"}
        ).status_code
        == 200
    )
    facts = {f["key"] for f in client.get("/facts", params={"workspace": ws}).json()}
    assert "market.size" in facts
    status = client.get("/status", params={"workspace": ws, "stage": "pre_seed"}).json()
    assert 0 <= status["completeness"] <= 1


def test_unknown_recipe_returns_400(tmp_path):
    ws = _workspace(tmp_path)
    resp = _client().post("/generate", json={"workspace": ws, "recipe": "nope", "mock": True})
    assert resp.status_code == 400


def test_module_imports_without_fastapi():
    from content_engine import http_api

    assert callable(http_api.main)
