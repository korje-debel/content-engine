"""Collector: gap-fill auto-writes, corroboration is a no-op, conflicts wait."""

from __future__ import annotations

from content_engine.brain import Visibility
from content_engine.engine import Engine
from content_engine.llm import MockClient
from content_engine.research import FactRequest, MockResearcher
from content_engine.workspace import Workspace, scaffold

REQS = [
    FactRequest("market.size", "Market size"),
    FactRequest("market.competition", "Competitors"),
]


def make_engine(tmp_path) -> Engine:
    scaffold(tmp_path / "co", "Nimbus AI")
    return Engine(Workspace.load(tmp_path / "co"), llm=MockClient())


def test_gap_is_auto_filled_with_source(tmp_path):
    engine = make_engine(tmp_path)
    researcher = MockResearcher({"market.size": "780M SAM", "market.competition": "Acme, Globex"})

    outcome = engine.research("freight", REQS, researcher=researcher, asserted="2026-07-04")

    assert {f.key for f in outcome.applied} == {"market.size", "market.competition"}
    fact = engine.ws.brain.get("market.size")
    assert fact is not None and fact.value == "780M SAM"
    assert fact.source.startswith("http")  # provenance is the URL, not "founder"
    assert not outcome.conflicts


def test_matching_value_is_corroborated_not_rewritten(tmp_path):
    engine = make_engine(tmp_path)
    engine.ws.brain.set(
        "market.size",
        "780M SAM",
        source="founder",
        confidence="high",
        asserted="2026-07-03",
        visibility=Visibility.INVESTOR_ONLY,
    )
    researcher = MockResearcher({"market.size": "780M SAM"})

    outcome = engine.research("freight", REQS, researcher=researcher, asserted="2026-07-04")

    assert [f.key for f in outcome.corroborated] == ["market.size"]
    # Unchanged: still the founder's assertion, sensitivity preserved.
    fact = engine.ws.brain.get("market.size")
    assert fact.source == "founder" and fact.visibility is Visibility.INVESTOR_ONLY


def test_contradiction_is_held_not_written(tmp_path):
    engine = make_engine(tmp_path)
    engine.ws.brain.set(
        "market.size",
        "2B SAM",
        source="founder",
        confidence="low",
        asserted="2026-07-03",
        visibility=Visibility.INVESTOR_ONLY,
    )
    researcher = MockResearcher({"market.size": "780M SAM"})

    outcome = engine.research("freight", REQS, researcher=researcher, asserted="2026-07-04")

    assert len(outcome.conflicts) == 1
    c = outcome.conflicts[0]
    assert c.existing_value == "2B SAM" and c.researched.value == "780M SAM"
    # Brain is untouched until the human decides.
    assert engine.ws.brain.get("market.size").value == "2B SAM"
    assert not engine.ws.brain.get("market.size").is_disputed


def test_accept_researched_overwrites_preserving_visibility(tmp_path):
    engine = make_engine(tmp_path)
    engine.ws.brain.set(
        "market.size",
        "2B SAM",
        source="founder",
        confidence="low",
        asserted="2026-07-03",
        visibility=Visibility.INVESTOR_ONLY,
    )
    outcome = engine.research(
        "f", REQS, researcher=MockResearcher({"market.size": "780M SAM"}), asserted="2026-07-04"
    )

    engine.accept_researched(outcome.conflicts[0], asserted="2026-07-04")

    fact = engine.ws.brain.get("market.size")
    assert fact.value == "780M SAM"
    assert fact.source.startswith("http")
    assert fact.visibility is Visibility.INVESTOR_ONLY  # sensitivity preserved
    assert not fact.is_disputed


def test_record_dispute_keeps_both(tmp_path):
    engine = make_engine(tmp_path)
    engine.ws.brain.set(
        "market.size",
        "2B SAM",
        source="founder",
        confidence="low",
        asserted="2026-07-03",
        visibility=Visibility.INVESTOR_ONLY,
    )
    outcome = engine.research(
        "f", REQS, researcher=MockResearcher({"market.size": "780M SAM"}), asserted="2026-07-04"
    )

    engine.record_dispute(outcome.conflicts[0], asserted="2026-07-04")

    fact = engine.ws.brain.get("market.size")
    assert fact.value == "2B SAM" and fact.is_disputed
    assert fact.disputed_by[0].value == "780M SAM"
