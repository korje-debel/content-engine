"""End-to-end generation with the deterministic MockClient — no network."""

from __future__ import annotations

import pytest

from content_engine.brain import Visibility
from content_engine.engine import Engine
from content_engine.errors import RecipeError
from content_engine.llm import MockClient
from content_engine.workspace import Workspace, scaffold


def make_engine(tmp_path) -> Engine:
    scaffold(tmp_path / "co", "Nimbus AI")
    ws = Workspace.load(tmp_path / "co")
    return Engine(ws, llm=MockClient())


def seed(engine: Engine):
    b = engine.ws.brain
    facts = {
        "company.name": "Nimbus AI",
        "company.tagline": "AI copilots for logistics teams",
        "problem.headline": "Freight ops run on spreadsheets",
        "solution.description": "An AI copilot that drafts shipment updates",
        "market.target_customer": "Mid-size freight forwarders",
    }
    for k, v in facts.items():
        b.set(
            k,
            v,
            source="founder",
            confidence="high",
            asserted="2026-07-03",
            visibility=Visibility.EXTERNAL_SAFE,
        )


def test_generate_produces_document(tmp_path):
    engine = make_engine(tmp_path)
    seed(engine)
    result = engine.generate("investor_memo", asserted="2026-07-03")

    assert result.output_path is not None and result.output_path.exists()
    text = result.output_path.read_text(encoding="utf-8")
    # Title + a heading per section + real fact content woven in.
    assert "Nimbus AI — Investor Memo" in text
    assert "## Problem" in text
    assert "Freight ops run on spreadsheets" in text
    # Sections are saved individually with frontmatter.
    sections = engine.instance_dir("investor_memo", "default") / "sections"
    assert (sections / "problem.md").exists()


def test_missing_facts_become_tbd(tmp_path):
    engine = make_engine(tmp_path)
    seed(engine)  # no fundraising.ask, no traction.summary
    result = engine.generate("investor_memo", asserted="2026-07-03")

    assert "fundraising.ask" in result.missing_facts
    text = result.output_path.read_text(encoding="utf-8")
    assert "[TBD]" in text  # the ask section had no fact


def test_answers_are_written_to_brain(tmp_path):
    engine = make_engine(tmp_path)
    seed(engine)
    engine.generate(
        "investor_memo",
        answers={"fundraising.ask": "$1.5M SAFE"},
        asserted="2026-07-03",
    )
    fact = engine.ws.brain.get("fundraising.ask")
    assert fact is not None and fact.value == "$1.5M SAFE"
    assert "fundraising.ask" not in engine.missing_facts("investor_memo")


def test_unknown_recipe_raises(tmp_path):
    engine = make_engine(tmp_path)
    with pytest.raises(RecipeError):
        engine.generate("nonexistent")


def test_render_is_repeatable_without_llm(tmp_path):
    engine = make_engine(tmp_path)
    seed(engine)
    engine.generate("investor_memo", asserted="2026-07-03")
    # A fresh engine with no usable LLM can still re-render saved sections.
    re_render = Engine(engine.ws, llm=MockClient()).render("investor_memo", "default")
    assert re_render.exists()
