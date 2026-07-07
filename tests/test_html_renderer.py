"""HTML renderer + markdown→HTML conversion + end-to-end branded output."""

from __future__ import annotations

from content_engine.brain import Visibility
from content_engine.engine import Engine
from content_engine.llm import MockClient
from content_engine.renderers.markdown_to_html import markdown_to_html
from content_engine.workspace import Workspace, scaffold


def make_engine(tmp_path) -> Engine:
    scaffold(tmp_path / "co", "Nimbus AI")
    engine = Engine(Workspace.load(tmp_path / "co"), llm=MockClient())
    b = engine.ws.brain
    for k, v in {
        "company.tagline": "AI copilots for logistics teams",
        "problem.headline": "Freight ops run on spreadsheets",
        "solution.description": "An AI copilot that drafts shipment updates",
    }.items():
        b.set(
            k,
            v,
            source="founder",
            confidence="high",
            asserted="2026-07-06",
            visibility=Visibility.EXTERNAL_SAFE,
        )
    return engine


# ---- markdown conversion ----


def test_markdown_paragraphs_and_emphasis():
    out = markdown_to_html("First **bold** para.\n\nSecond *em* para.")
    assert out.count("<p>") == 2
    assert "<strong>bold</strong>" in out and "<em>em</em>" in out


def test_markdown_list_and_blockquote():
    assert "<ul><li>a</li><li>b</li></ul>" in markdown_to_html("- a\n- b")
    assert "<blockquote>" in markdown_to_html("> a quote")


def test_markdown_escapes_html():
    assert "<script>" not in markdown_to_html("<script>alert(1)</script>")
    assert "&lt;script&gt;" in markdown_to_html("<script>alert(1)</script>")


# ---- end-to-end ----


def test_generate_html_is_self_contained_and_branded(tmp_path):
    engine = make_engine(tmp_path)
    result = engine.generate("investor_memo", renderer="html", asserted="2026-07-06")

    assert result.output_path.suffix == ".html"
    html = result.output_path.read_text(encoding="utf-8")
    assert html.startswith("<!doctype html>")
    assert "<style>" in html and "http" not in html.split("<style>")[1].split("</style>")[0]
    # Branded chrome + theme tokens present.
    assert "Nimbus AI" in html
    assert "Investor Memo" in html
    assert "--accent:" in html
    assert "page cover" in html  # branded cover page present
    # Real content made it in.
    assert "shipment updates" in html


def test_theme_yaml_reskins_output(tmp_path):
    engine = make_engine(tmp_path)
    (engine.ws.root / "brand").mkdir(exist_ok=True)
    (engine.ws.root / "brand" / "theme.yaml").write_text(
        "palette: { paper: '#FFFFFF', ink: '#0A0A0A', accent: '#8A1538' }\n", encoding="utf-8"
    )
    engine.ws._theme = None  # drop cache
    result = engine.generate("investor_memo", renderer="html", asserted="2026-07-06")
    html = result.output_path.read_text(encoding="utf-8")
    assert "#8A1538" in html or "#8a1538" in html.lower()  # accent token applied
