"""PDF renderer — the sendable document.

Renders the print variant of the branded HTML, then drives headless Chromium
(via Playwright) to produce a paginated PDF with a running header and footer on
every page. Playwright is an optional dependency (``pip install
'content-engine[pdf]'`` then ``playwright install chromium``), imported lazily.
"""

from __future__ import annotations

import html
from pathlib import Path

from content_engine.errors import RenderError
from content_engine.renderers.base import AssembledDoc
from content_engine.renderers.html import build_html
from content_engine.theme import Theme


class PdfRenderer:
    name = "pdf"
    extension = "pdf"

    def render(self, doc: AssembledDoc, theme: Theme, out_dir: Path, basename: str) -> Path:
        page_html = build_html(doc, theme, print_mode=True)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{basename}.{self.extension}"
        _html_to_pdf(page_html, path, doc)
        return path


def _html_to_pdf(page_html: str, path: Path, doc: AssembledDoc) -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RenderError(
            "PDF output needs Playwright. Install it with "
            "`pip install 'content-engine[pdf]'` then `playwright install chromium`. "
            "Or render to HTML with --format html."
        ) from exc

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                page = browser.new_page()
                page.set_content(page_html, wait_until="load")
                page.pdf(
                    path=str(path),
                    format="A4",
                    print_background=True,
                    display_header_footer=True,
                    header_template=_header(doc),
                    footer_template=_footer(doc),
                    margin={"top": "22mm", "bottom": "18mm", "left": "16mm", "right": "16mm"},
                )
            finally:
                browser.close()
    except RenderError:
        raise
    except Exception as exc:  # noqa: BLE001 — surface any Chromium/launch failure uniformly
        raise RenderError(
            f"Chromium could not render the PDF ({exc}). "
            "If this is a fresh install, run `playwright install chromium`."
        ) from exc


_TPL = (
    'font-family:-apple-system,"Segoe UI",sans-serif;font-size:8px;color:#9AA09A;'
    "width:100%;padding:0 16mm;box-sizing:border-box;display:flex;"
    "justify-content:space-between;letter-spacing:.05em;"
)


def _header(doc: AssembledDoc) -> str:
    return (
        f'<div style="{_TPL}"><span>{_esc(doc.company)}</span>'
        f"<span>{_esc(doc.doc_title)}</span></div>"
    )


def _footer(doc: AssembledDoc) -> str:
    conf = doc.meta.get("confidentiality", "Confidential")
    return (
        f'<div style="{_TPL}text-transform:uppercase;">'
        f"<span>{_esc(conf)}</span>"
        '<span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>'
    )


def _esc(text: str | None) -> str:
    return html.escape(text or "", quote=True)
