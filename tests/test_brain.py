"""Brain behaviour: write semantics, persistence, provenance, visibility."""

from __future__ import annotations

import pytest

from content_engine.brain import Brain, Confidence, SetResult, Visibility
from content_engine.errors import BrainError


def make_brain(tmp_path) -> Brain:
    return Brain(tmp_path / "brain")


def set_fact(brain: Brain, key, value, *, source="founder", visibility=Visibility.INTERNAL, **kw):
    return brain.set(
        key,
        value,
        source=source,
        confidence=kw.get("confidence", Confidence.HIGH),
        asserted=kw.get("asserted", "2026-07-03"),
        visibility=visibility,
        force=kw.get("force", False),
    )


def test_set_and_get_roundtrip(tmp_path):
    brain = make_brain(tmp_path)
    assert set_fact(brain, "market.size", "$800M") is SetResult.CREATED

    fact = brain.get("market.size")
    assert fact is not None
    assert fact.value == "$800M"
    assert fact.source == "founder"
    assert fact.confidence is Confidence.HIGH


def test_persistence_survives_new_instance(tmp_path):
    set_fact(make_brain(tmp_path), "company.name", "Acme")
    # A fresh Brain over the same root must see the persisted fact.
    reloaded = make_brain(tmp_path).get("company.name")
    assert reloaded is not None and reloaded.value == "Acme"


def test_same_source_new_value_updates(tmp_path):
    brain = make_brain(tmp_path)
    set_fact(brain, "market.size", "$500M", source="founder")
    result = set_fact(brain, "market.size", "$800M", source="founder")
    assert result is SetResult.UPDATED
    assert brain.get("market.size").value == "$800M"
    assert not brain.get("market.size").is_disputed


def test_same_value_confirms_and_refreshes_provenance(tmp_path):
    brain = make_brain(tmp_path)
    set_fact(brain, "market.size", "$800M", source="founder")
    result = set_fact(brain, "market.size", "$800M", source="research/gartner")
    assert result is SetResult.CONFIRMED
    assert brain.get("market.size").source == "research/gartner"


def test_different_source_different_value_creates_conflict(tmp_path):
    brain = make_brain(tmp_path)
    set_fact(brain, "market.size", "$2B", source="founder")
    result = set_fact(brain, "market.size", "$800M", source="research/gartner")
    assert result is SetResult.CONFLICT

    fact = brain.get("market.size")
    assert fact.value == "$2B"  # primary retained
    assert fact.is_disputed
    assert fact.disputed_by[0].value == "$800M"
    assert brain.conflicts() and brain.conflicts()[0].key == "market.size"


def test_force_overrides_and_clears_dispute(tmp_path):
    brain = make_brain(tmp_path)
    set_fact(brain, "market.size", "$2B", source="founder")
    set_fact(brain, "market.size", "$800M", source="research/gartner")  # conflict
    result = set_fact(brain, "market.size", "$800M", source="research/gartner", force=True)
    assert result is SetResult.FORCED
    assert brain.get("market.size").value == "$800M"
    assert not brain.get("market.size").is_disputed
    assert brain.conflicts() == []


def test_resolve_clears_dispute_keeping_primary(tmp_path):
    brain = make_brain(tmp_path)
    set_fact(brain, "market.size", "$2B", source="founder")
    set_fact(brain, "market.size", "$800M", source="research/gartner")
    assert brain.resolve("market.size") is True
    assert brain.get("market.size").value == "$2B"
    assert brain.conflicts() == []


def test_visibility_query_filters(tmp_path):
    brain = make_brain(tmp_path)
    set_fact(brain, "company.tagline", "AI departments", visibility=Visibility.EXTERNAL_SAFE)
    set_fact(brain, "market.size", "$800M", visibility=Visibility.INVESTOR_ONLY)
    set_fact(brain, "finance.burn", "$40k/mo", visibility=Visibility.INTERNAL)

    external = {f.key for f in brain.query(max_visibility=Visibility.EXTERNAL_SAFE)}
    investor = {f.key for f in brain.query(max_visibility=Visibility.INVESTOR_ONLY)}
    internal = {f.key for f in brain.query(max_visibility=Visibility.INTERNAL)}

    assert external == {"company.tagline"}
    assert investor == {"company.tagline", "market.size"}
    assert internal == {"company.tagline", "market.size", "finance.burn"}


def test_non_dotted_key_rejected(tmp_path):
    brain = make_brain(tmp_path)
    with pytest.raises(BrainError):
        set_fact(brain, "tagline", "oops")


def test_domain_and_all_listing(tmp_path):
    brain = make_brain(tmp_path)
    set_fact(brain, "market.size", "$800M")
    set_fact(brain, "market.competition", "none")
    set_fact(brain, "company.name", "Acme")
    assert {f.key for f in brain.domain("market")} == {"market.size", "market.competition"}
    assert len(brain.all()) == 3
