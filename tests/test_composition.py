"""Composition: manifests, linked/overridden/local modes, plan, render."""

from __future__ import annotations

import pytest

from content_engine import service
from content_engine.workspace import scaffold


@pytest.fixture()
def ws(tmp_path):
    root = tmp_path / "acme"
    scaffold(root, "Acme Lodge")
    return str(root)


def _seed_library(ws):
    service.library_save(
        ws, "company_profile", "We are Acme.", kind="profile", title="Company Profile"
    )
    service.library_save(ws, "the_problem", "Bookings are chaos.", kind="problem")


MANIFEST = {
    "title": "Proposal — Lodge Co",
    "audience": "Lodge Co ops lead",
    "sections": [
        {"id": "profile", "from": "library:company_profile", "mode": "linked"},
        {"id": "pricing", "from": "local", "mode": "local"},
    ],
}


def test_document_resolves_linked_and_local(ws):
    _seed_library(ws)
    service.put_document(ws, "business_proposal", "deal-1", MANIFEST)
    service.save_section(ws, "business_proposal", "pricing", "Pricing", "$1000/mo", "deal-1")

    doc = service.get_document(ws, "business_proposal", "deal-1")
    by_id = {s["id"]: s for s in doc["sections"]}

    assert by_id["profile"]["mode"] == "linked"
    assert by_id["profile"]["body"] == "We are Acme."  # pulled from the core
    assert by_id["pricing"]["mode"] == "local"
    assert by_id["pricing"]["body"] == "$1000/mo"


def test_core_edits_flow_into_linked_documents(ws):
    _seed_library(ws)
    service.put_document(ws, "business_proposal", "deal-1", MANIFEST)

    service.library_save(ws, "company_profile", "We are Acme, bigger now.", kind="profile")

    doc = service.get_document(ws, "business_proposal", "deal-1")
    profile = next(s for s in doc["sections"] if s["id"] == "profile")
    assert profile["body"] == "We are Acme, bigger now."


def test_override_isolates_and_promote_pushes_back(ws):
    _seed_library(ws)
    service.put_document(ws, "business_proposal", "deal-1", MANIFEST)

    # Override: document gets its own body; the core is untouched.
    doc = service.override_section(
        ws, "business_proposal", "deal-1", "profile", "We are Acme, dear Lodge Co."
    )
    profile = next(s for s in doc["sections"] if s["id"] == "profile")
    assert profile["mode"] == "overridden"
    assert profile["forked_from"]  # remembers the core version it forked
    assert service.library_get(ws, "company_profile")["body"] == "We are Acme."

    # Promote: the override becomes the new core (a new library version).
    doc = service.promote_section(ws, "business_proposal", "deal-1", "profile", "Warmer tone")
    profile = next(s for s in doc["sections"] if s["id"] == "profile")
    assert profile["mode"] == "linked"
    core = service.library_get(ws, "company_profile")
    assert core["body"] == "We are Acme, dear Lodge Co."
    assert core["history"][0]["action"] == "promoted"


def test_relink_drops_the_override(ws):
    _seed_library(ws)
    service.put_document(ws, "business_proposal", "deal-1", MANIFEST)
    service.override_section(ws, "business_proposal", "deal-1", "profile", "Custom body.")

    doc = service.relink_section(ws, "business_proposal", "deal-1", "profile")
    profile = next(s for s in doc["sections"] if s["id"] == "profile")
    assert profile["mode"] == "linked"
    assert profile["body"] == "We are Acme."


def test_render_uses_manifest_order_and_live_cores(ws):
    _seed_library(ws)
    service.put_document(ws, "business_proposal", "deal-1", MANIFEST)
    service.save_section(ws, "business_proposal", "pricing", "Pricing", "$1000/mo", "deal-1")

    result = service.render_document(ws, "business_proposal", "deal-1", "markdown")
    with open(result["output_path"], encoding="utf-8") as f:
        text = f.read()
    assert "We are Acme." in text
    assert "$1000/mo" in text
    # Manifest order: profile before pricing.
    assert text.index("We are Acme.") < text.index("$1000/mo")


def test_legacy_instances_without_manifest_unchanged(ws):
    service.save_section(ws, "one_pager", "summary", "Summary", "Legacy body.", "old-doc")
    doc = service.get_document(ws, "one_pager", "old-doc")
    assert doc["manifest"] is None

    result = service.render_document(ws, "one_pager", "old-doc", "markdown")
    with open(result["output_path"], encoding="utf-8") as f:
        assert "Legacy body." in f.read()


def test_compose_plan_reports_coverage_and_extras(ws):
    _seed_library(ws)
    plan = service.get_compose_plan(ws, "business_proposal")

    assert plan["total"] == len(plan["slots"])
    by_slot = {s["section_id"]: s for s in plan["slots"]}
    # 'understanding' has no library twin; nothing should claim it.
    assert by_slot["understanding"]["library_match"] is None
    # Every slot explains why it exists.
    assert all(s["why"] for s in plan["slots"])
    # Library sections the template doesn't claim are offered as extras.
    extra_ids = {e["id"] for e in plan["extras"]}
    assert "company_profile" in extra_ids or plan["covered"] > 0


def test_missing_library_section_marks_missing_not_crash(ws):
    service.put_document(
        ws,
        "business_proposal",
        "deal-1",
        {
            "title": "Doc",
            "sections": [{"id": "profile", "from": "library:never_written", "mode": "linked"}],
        },
    )
    doc = service.get_document(ws, "business_proposal", "deal-1")
    assert doc["sections"][0]["missing"] is True
