"""Recipes load from YAML data, carry a category, and can be added per workspace."""

from __future__ import annotations

from content_engine.engine import Engine
from content_engine.llm import MockClient
from content_engine.recipes import get_recipe, list_recipes
from content_engine.workspace import Workspace, scaffold

_CUSTOM = """\
id: custom_doc
category: business
type: projector
title: Custom Doc
sections:
  - id: intro
    title: Intro
    facts: [company.name]
    instruction: "Introduce it."
"""


def test_builtin_recipes_load_from_yaml():
    ids = {r.id for r in list_recipes()}
    assert {"investor_memo", "event_proposal", "cold_email", "company_profile"} <= ids


def test_recipe_carries_category():
    assert get_recipe("event_proposal").category == "proposals"
    assert get_recipe("cold_email").category == "fundraising"


def test_workspace_recipe_overrides_and_extends(tmp_path):
    scaffold(tmp_path / "co", "Nimbus AI")
    (tmp_path / "co" / "recipes").mkdir()
    (tmp_path / "co" / "recipes" / "custom.yaml").write_text(_CUSTOM, encoding="utf-8")
    engine = Engine(Workspace.load(tmp_path / "co"), llm=MockClient())
    assert engine.recipe("custom_doc").title == "Custom Doc"
    assert engine.recipe("investor_memo")  # built-ins still available


def test_output_is_filed_by_category(tmp_path):
    scaffold(tmp_path / "co", "Nimbus AI")
    engine = Engine(Workspace.load(tmp_path / "co"), llm=MockClient())
    engine.ws.brain.set(
        "company.name",
        "Nimbus",
        source="founder",
        confidence="high",
        asserted="2026-07-06",
        visibility="external_safe",
    )
    result = engine.generate("event_proposal", renderer="markdown", asserted="2026-07-06")
    assert "proposals" in result.output_path.parts  # filed under its category
