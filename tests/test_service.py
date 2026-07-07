"""Service layer — the shared core the MCP server wraps. No MCP client needed."""

from __future__ import annotations

from content_engine import service
from content_engine.workspace import scaffold


def workspace(tmp_path) -> str:
    scaffold(tmp_path / "co", "Nimbus AI")
    return str(tmp_path / "co")


def test_list_recipes_returns_ids():
    ids = {r["id"] for r in service.list_recipes()}
    assert "investor_memo" in ids


def test_set_and_list_facts(tmp_path):
    ws = workspace(tmp_path)
    out = service.set_fact(ws, "company.tagline", "AI for logistics", visibility="external_safe")
    assert out["result"] in {"created", "updated", "confirmed"}
    facts = {f["key"]: f for f in service.list_facts(ws)}
    assert facts["company.tagline"]["value"] == "AI for logistics"
    assert facts["company.tagline"]["source"] == "founder"


def test_brain_status(tmp_path):
    ws = workspace(tmp_path)
    service.set_fact(ws, "company.name", "Nimbus AI")
    status = service.brain_status(ws, stage="pre_seed")
    assert status["stage"] == "pre_seed"
    assert 0 <= status["completeness"] <= 1
    assert "team.founders" in status["missing"]


def test_generate_document_returns_path(tmp_path):
    ws = workspace(tmp_path)
    for k, v in {
        "company.tagline": "AI for logistics",
        "problem.headline": "Manual ops",
        "solution.description": "A copilot",
    }.items():
        service.set_fact(ws, k, v, visibility="external_safe")
    out = service.generate_document(ws, "investor_memo", format="html", mock=True)
    assert out["output_path"].endswith(".html")
    assert "problem" in out["sections"]


def test_generate_theme_saves(tmp_path):
    ws = workspace(tmp_path)
    out = service.generate_theme(ws, "warm editorial", save=True, mock=True)
    assert out["saved"] is True
    assert out["spec"]["palette"]["accent"].startswith("#")
    # A saved theme is picked up on next load.
    from content_engine.workspace import Workspace

    assert Workspace.load(ws).theme  # loads without error


def test_mcp_module_imports_without_sdk():
    # The server module must import even when the MCP SDK is absent.
    from content_engine import mcp_server

    assert callable(mcp_server.main)
    assert service.list_recipes in mcp_server.TOOLS
