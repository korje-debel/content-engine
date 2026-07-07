"""Advisor: cumulative stage expectations and gap reporting."""

from __future__ import annotations

import pytest

from content_engine.brain.advisor import expected_for, stage_report


def test_stages_are_cumulative():
    idea = set(expected_for("idea"))
    pre_seed = set(expected_for("pre_seed"))
    assert idea < pre_seed  # strict subset
    assert "company.name" in pre_seed
    assert "fundraising.ask" in pre_seed and "fundraising.ask" not in idea


def test_report_completeness_and_missing():
    present = {"company.name", "company.tagline"}
    report = stage_report(present, "idea")
    assert set(report.present) == present
    assert "problem.headline" in report.missing
    assert 0.0 < report.completeness < 1.0


def test_full_stage_is_complete():
    present = set(expected_for("idea"))
    report = stage_report(present, "idea")
    assert report.missing == []
    assert report.completeness == 1.0


def test_unknown_stage_raises():
    with pytest.raises(KeyError):
        expected_for("mega_round")
