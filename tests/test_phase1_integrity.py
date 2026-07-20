"""Phase 1 integrity: versioned renders, section read-back, workspace confinement."""

from __future__ import annotations

import pytest

from content_engine import service
from content_engine.workspace import scaffold


@pytest.fixture()
def ws(tmp_path):
    root = tmp_path / "acme"
    scaffold(root, "Acme Lodge")
    return str(root)


def _save(ws_path, body="Hello.", section="summary", status="approved"):
    return service.save_section(
        ws_path, "one_pager", section, section.title(), body, "default", status
    )


def test_each_render_gets_its_own_file(ws):
    _save(ws, body="First body.")
    first = service.render_document(ws, "one_pager", "default", "markdown")
    _save(ws, body="Second body.")
    second = service.render_document(ws, "one_pager", "default", "markdown")

    assert first["output_path"] != second["output_path"]
    assert first["output_path"].endswith("one_pager-v1.md")
    assert second["output_path"].endswith("one_pager-v2.md")
    # v1's bytes survive v2's render — the whole point.
    with open(first["output_path"], encoding="utf-8") as f:
        assert "First body." in f.read()


def test_section_read_back_round_trips(ws):
    _save(ws, body="The summary.", section="summary")
    _save(ws, body="Skip me.", section="ask", status="skipped")

    sections = service.list_saved_sections(ws, "one_pager", "default")
    by_id = {s["id"]: s for s in sections}
    assert by_id["summary"]["body"] == "The summary."
    assert by_id["summary"]["status"] == "approved"
    assert by_id["ask"]["status"] == "skipped"


def test_invalid_section_status_rejected(ws):
    from content_engine.errors import ContentEngineError

    with pytest.raises(ContentEngineError):
        _save(ws, status="published")


def test_workspace_confinement(tmp_path, monkeypatch):
    fastapi_testclient = pytest.importorskip("fastapi.testclient")

    inside = tmp_path / "workspaces" / "company-a"
    scaffold(inside, "Company A")
    outside = tmp_path / "elsewhere"
    scaffold(outside, "Escapee")

    monkeypatch.setenv("CE_WORKSPACE_ROOT", str(tmp_path / "workspaces"))
    from content_engine.http_api import build_app

    client = fastapi_testclient.TestClient(build_app())

    ok = client.get("/status", params={"workspace": str(inside)})
    assert ok.status_code == 200

    # Relative paths resolve under the root.
    rel = client.get("/status", params={"workspace": "company-a"})
    assert rel.status_code == 200

    escape = client.get("/status", params={"workspace": str(outside)})
    assert escape.status_code == 400
    assert "workspace root" in escape.json()["detail"]

    traversal = client.get(
        "/status", params={"workspace": str(tmp_path / "workspaces" / ".." / "elsewhere")}
    )
    assert traversal.status_code == 400
