"""D2 — the design graph: blocks, IR validation, designer, deck rendering."""

from __future__ import annotations

import pytest

from content_engine import service
from content_engine.design import (
    DesignPage,
    DesignPlan,
    load_design,
    save_design,
    validate_block,
    validate_plan,
)
from content_engine.design.designer import auto_plan
from content_engine.engine import Engine
from content_engine.errors import ConfigError
from content_engine.llm import MockClient
from content_engine.modules.base import SectionDraft
from content_engine.workspace import Workspace, scaffold

SECTIONS = [
    ("opening", "Opening", "We build AI copilots. Freight runs on spreadsheets. We fix that."),
    ("traction", "Traction", "Revenue grew 40% quarter over quarter."),
]


def make_engine(tmp_path) -> Engine:
    scaffold(tmp_path / "co", "Nimbus AI")
    engine = Engine(Workspace.load(tmp_path / "co"), llm=MockClient())
    for sid, title, body in SECTIONS:
        engine.save_section(
            "investor_memo", "default", SectionDraft(section_id=sid, title=title, body=body)
        )
    return engine


# ── block validation ────────────────────────────────────────────────────────


def test_unknown_block_rejected():
    assert validate_block({"type": "iframe"})  # not in the vocabulary


def test_capacity_is_validation_not_vibes():
    assert validate_block({"type": "bullets", "items": ["a"] * 7})  # > 6
    assert validate_block({"type": "stat-row", "stats": [{"value": "1", "label": "x"}]})  # < 2
    donut = {
        "type": "chart",
        "chart": "donut",
        "labels": ["a", "b", "c", "d", "e", "f"],
        "series": [{"name": "s", "values": [1, 2, 3, 4, 5, 6]}],
    }
    assert any("donut" in e for e in validate_block(donut))


def test_image_must_come_from_brand_bucket():
    assert validate_block({"type": "image", "src": "https://elsewhere.com/x.png"})
    assert validate_block({"type": "image", "src": "brand:team.png"}) == []


def test_sourced_text_block_needs_no_inline_text():
    assert validate_block({"type": "prose", "from": "section:opening"}) == []
    assert validate_block({"type": "prose", "from": "nonsense"})


def test_plan_rejects_crowded_pages():
    page = DesignPage(layout="stack", blocks=[{"type": "divider"}] * 5)
    errors = validate_plan(DesignPlan(surface="deck", pages=[page]))
    assert any("Whitespace" in e for e in errors)


# ── designer ────────────────────────────────────────────────────────────────


def test_auto_plan_is_always_valid():
    plan = auto_plan("Nimbus AI", "Investor Memo", SECTIONS)
    assert validate_plan(plan) == []
    assert plan.pages[0].blocks[0]["type"] == "logo-mark"  # cover
    assert plan.pages[-1].blocks[0]["type"] == "hero-text"  # quiet close


def test_mock_designer_falls_back_to_auto_plan(tmp_path):
    engine = make_engine(tmp_path)
    out = service.design_deck(str(engine.ws.root), "investor_memo", mock=True)
    assert out["plan"]["surface"] == "deck"
    assert len(out["plan"]["pages"]) >= 3
    assert load_design(engine.instance_dir("investor_memo", "default")) is not None


def test_design_requires_content(tmp_path):
    scaffold(tmp_path / "co", "Nimbus AI")
    engine = Engine(Workspace.load(tmp_path / "co"), llm=MockClient())
    with pytest.raises(ConfigError):
        engine.design_deck("investor_memo")


# ── rendering ───────────────────────────────────────────────────────────────


def test_render_deck_requires_a_design(tmp_path):
    engine = make_engine(tmp_path)
    with pytest.raises(ConfigError):
        engine.render_deck("investor_memo")


def test_deck_html_renders_slides_without_chart_lib(tmp_path):
    engine = make_engine(tmp_path)
    engine.design_deck("investor_memo")
    out = engine.render_deck("investor_memo", fmt="html")
    assert out.name == "investor_memo-deck-v1.html"
    html = out.read_text(encoding="utf-8")
    assert html.count('class="slide') >= 3
    assert "__charts_done=true" in html.replace(" ", "")
    assert "echarts" not in html  # no chart blocks → no vendored lib
    assert "Nimbus AI" in html


def test_deck_chart_block_inlines_echarts_and_theme_palette(tmp_path):
    engine = make_engine(tmp_path)
    plan = DesignPlan(
        surface="deck",
        pages=[
            DesignPage(
                layout="stack",
                blocks=[
                    {"type": "heading", "text": "Traction"},
                    {
                        "type": "chart",
                        "chart": "bar",
                        "labels": ["Q1", "Q2", "Q3"],
                        "series": [{"name": "Revenue", "values": [10, 14, 20]}],
                    },
                ],
            )
        ],
    )
    save_design(engine.instance_dir("investor_memo", "default"), plan)
    html = engine.render_deck("investor_memo", fmt="html").read_text(encoding="utf-8")
    assert "chart-host" in html
    assert "echarts" in html
    assert "renderer:'svg'" in html
    assert "animation:false" in html


def test_deck_preview_is_fixed_path(tmp_path):
    engine = make_engine(tmp_path)
    engine.design_deck("investor_memo")
    ws = str(engine.ws.root)
    first = service.render_deck(ws, "investor_memo", preview=True, theme="modern")
    second = service.render_deck(ws, "investor_memo", preview=True, theme="bold")
    assert first["output_path"] == second["output_path"]
    assert first["output_path"].endswith("deck-preview.html")
    real = engine.render_deck("investor_memo", fmt="html")
    assert real.name == "investor_memo-deck-v1.html"


def test_deck_wears_the_requested_theme(tmp_path):
    engine = make_engine(tmp_path)
    engine.design_deck("investor_memo")
    html = engine.render_deck("investor_memo", fmt="html", theme="boardroom").read_text(
        encoding="utf-8"
    )
    assert "#10203B".lower() in html.lower()  # boardroom ink


def test_design_yaml_roundtrip(tmp_path):
    plan = auto_plan("Nimbus AI", "Memo", SECTIONS)
    saved = save_design(tmp_path, plan)
    assert saved.updated
    loaded = load_design(tmp_path)
    assert loaded is not None
    assert [p.layout for p in loaded.pages] == [p.layout for p in plan.pages]
