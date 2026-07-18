"""Section library: canonical sections, bounded history, restore, archive."""

from __future__ import annotations

import pytest

from content_engine.errors import LibraryError
from content_engine.library import LibraryStore, SectionRecord
from content_engine.library.store import MAX_HISTORY


@pytest.fixture()
def store(tmp_path):
    return LibraryStore(tmp_path / "library")


def _record(section_id="company_profile", body="We build lodges.", **kwargs):
    defaults = dict(kind="profile", title="Company Profile", facts=["company.mission"])
    defaults.update(kwargs)
    return SectionRecord(id=section_id, body=body, **defaults)


def test_save_and_get_roundtrip(store):
    saved = store.save(_record(), summary="First draft", actor="founder")
    assert saved.updated  # stamped

    got = store.get("company_profile")
    assert got.body == "We build lodges."
    assert got.kind == "profile"
    assert got.facts == ["company.mission"]

    (entry,) = store.history("company_profile")
    assert entry.action == "created"
    assert entry.summary == "First draft"
    assert entry.snapshot is None  # nothing existed before


def test_update_snapshots_prior_body(store):
    store.save(_record(body="v1"), summary="First", actor="founder")
    store.save(_record(body="v2"), summary="Second", actor="founder")

    entries = store.history("company_profile")
    assert [e.action for e in entries] == ["updated", "created"]
    assert entries[0].snapshot is not None
    assert store.snapshot_body("company_profile", entries[0].snapshot) == "v1"
    assert store.get("company_profile").body == "v2"


def test_history_is_bounded_and_snapshots_pruned(store):
    for n in range(MAX_HISTORY + 5):
        store.save(_record(body=f"v{n}"), summary=f"rev {n}", actor="founder")

    entries = store.history("company_profile")
    assert len(entries) == MAX_HISTORY

    versions = list((store.root / "company_profile.versions").glob("*.md"))
    live_snapshots = [e.snapshot for e in entries if e.snapshot]
    assert len(versions) == len(live_snapshots)


def test_restore_brings_back_old_body_as_new_entry(store):
    store.save(_record(body="original"), summary="First", actor="founder")
    store.save(_record(body="changed"), summary="Second", actor="founder")

    snapshot = store.history("company_profile")[0].snapshot
    assert snapshot
    restored = store.restore("company_profile", snapshot, actor="founder")

    assert restored.body == "original"
    assert store.history("company_profile")[0].action == "restored"


def test_archive_removes_from_list_but_keeps_content(store):
    store.save(_record(), summary="First", actor="founder")
    store.archive("company_profile", actor="founder")

    assert store.list() == []
    archived = store.root / ".archived" / "company_profile.md"
    assert archived.exists()


def test_invalid_ids_and_empty_bodies_rejected(store):
    with pytest.raises(LibraryError):
        store.save(_record(section_id="../escape"), summary="", actor="x")
    with pytest.raises(LibraryError):
        store.save(_record(section_id="No Spaces"), summary="", actor="x")
    with pytest.raises(LibraryError):
        store.save(_record(body="   "), summary="", actor="x")
    with pytest.raises(LibraryError):
        store.get("missing_section")


def test_snapshot_reference_cannot_escape(store):
    store.save(_record(), summary="First", actor="founder")
    with pytest.raises(LibraryError):
        store.snapshot_body("company_profile", "../../engine.yaml")


def test_front_matter_roundtrip_without_metadata(tmp_path):
    # A hand-dropped bare markdown file still loads with sane defaults.
    root = tmp_path / "library"
    root.mkdir()
    (root / "notes.md").write_text("Just a body.", encoding="utf-8")

    record = LibraryStore(root).get("notes")
    assert record.body == "Just a body."
    assert record.kind == "custom"
    assert record.title == "Notes"
