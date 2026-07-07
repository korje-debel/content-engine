"""PDF renderer: print-HTML building and header/footer templates.

The Chromium render itself needs Playwright + a browser binary, so the live
render is guarded and skips cleanly where those aren't available.
"""

from __future__ import annotations

import pytest

from content_engine.renderers.base import AssembledDoc, RenderSection
from content_engine.renderers.html import build_html
from content_engine.renderers.pdf import PdfRenderer, _footer, _header
from content_engine.theme import default_theme

DOC = AssembledDoc(
    company="Nimbus AI",
    doc_title="Investor Memo",
    subtitle="AI copilots for logistics teams",
    sections=[RenderSection("Problem", "Freight ops run on **spreadsheets**.")],
    meta={"confidentiality": "Confidential", "stage": "Pre-Seed"},
)


def test_print_html_has_page_rules_and_drops_in_doc_chrome():
    out = build_html(DOC, default_theme(), print_mode=True)
    assert "@page" in out
    assert "break-after:page" in out
    # The chrome ELEMENTS are omitted (Chromium adds running header/footer);
    # the CSS class names still appear in the stylesheet, so check the markup.
    assert '<div class="runhead">' not in out and '<div class="runfoot">' not in out


def test_screen_html_keeps_in_doc_chrome():
    out = build_html(DOC, default_theme())  # screen mode
    assert '<div class="runhead">' in out and '<div class="runfoot">' in out


def test_footer_has_page_number_placeholders():
    foot = _footer(DOC)
    assert 'class="pageNumber"' in foot and 'class="totalPages"' in foot
    assert "Confidential" in foot


def test_header_has_brand_and_title_escaped():
    doc = AssembledDoc(company="A & B", doc_title="Memo")
    assert "A &amp; B" in _header(doc)
    assert "Memo" in _header(doc)


def test_live_pdf_render_when_chromium_available(tmp_path):
    from content_engine.errors import RenderError

    pytest.importorskip("playwright.sync_api")
    try:
        path = PdfRenderer().render(DOC, default_theme(), tmp_path / "out", "memo")
    except RenderError as exc:
        pytest.skip(f"Chromium unavailable: {exc}")
    assert path.exists()
    assert path.read_bytes().startswith(b"%PDF")  # a real PDF file
