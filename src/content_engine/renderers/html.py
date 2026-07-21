"""HTML renderer — wraps generated content in the branded design system.

Produces a self-contained HTML document: theme tokens as CSS variables + the
stable component grammar + the content. It doubles as the web artifact and, in a
later phase, the source Chromium turns into a PDF. The output is forced to the
light ('paper') theme — a document should look like paper regardless of the
viewer's OS setting.
"""

from __future__ import annotations

import html
from pathlib import Path

from content_engine.renderers.base import AssembledDoc
from content_engine.renderers.markdown_to_html import markdown_to_html
from content_engine.theme import Theme, theme_to_css

# The stable grammar — components consume the theme's CSS variables. It never
# hard-codes a colour or font; those all come from --tokens.
COMPONENTS_CSS = """
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--ground);color:var(--ink);font-family:var(--font-body);
  font-size:var(--s-0);line-height:1.62;-webkit-font-smoothing:antialiased}
.doc{max-width:860px;margin:0 auto;padding:clamp(1.5rem,4vw,3rem) 1rem 4rem}
.page{background:var(--page);border:1px solid var(--line-soft);border-radius:var(--radius);
  box-shadow:0 1px 2px rgba(0,0,0,.05),0 18px 44px -22px rgba(0,0,0,.28);
  padding:var(--page-pad);margin:0 auto 2rem;max-width:820px;position:relative}
.label{font-family:var(--font-label);font-size:var(--s--1);letter-spacing:.16em;
  text-transform:uppercase;font-weight:600;color:var(--muted)}
/* running header / footer */
.runhead,.runfoot{display:flex;justify-content:space-between;align-items:center;
  font-family:var(--font-label);font-size:.72rem;color:var(--muted);letter-spacing:.04em}
.runhead{padding-bottom:.8rem;border-bottom:1px solid var(--line);margin-bottom:2.4rem}
.runfoot{padding-top:.85rem;border-top:1px solid var(--line);margin-top:3rem}
.runfoot .conf{text-transform:uppercase;letter-spacing:.14em}
.brandmark{display:inline-flex;align-items:center;gap:.55rem}
.brandmark .dot{width:.62rem;height:.62rem;background:var(--accent);transform:rotate(45deg);
  border-radius:1px;flex:none}
.brandmark .logo{height:1.5rem;width:auto;max-width:9rem;object-fit:contain;flex:none}
.brandmark .wm{font-family:var(--font-display);font-size:.96rem;color:var(--ink);font-weight:600}
/* cover */
.cover{min-height:60vh;display:flex;flex-direction:column}
.cover .top{display:flex;justify-content:space-between;align-items:flex-start}
.cover .center{margin:auto 0;padding:3rem 0}
.cover .kicker{display:inline-flex;align-items:center;gap:.8rem;margin-bottom:1.3rem}
.cover .kicker::before{content:"";width:2.2rem;height:1px;background:var(--brass)}
.cover h1{font-family:var(--font-display);font-weight:500;font-size:var(--s-4);line-height:1.03;
  letter-spacing:-.02em;margin:0 0 1rem;text-wrap:balance}
.cover .sub{font-family:var(--font-display);font-size:var(--s-1);color:var(--ink-2);
  max-width:42ch;margin:0;font-style:italic}
.cover .meta{display:flex;gap:2.6rem;flex-wrap:wrap;padding-top:1.5rem;
  border-top:1px solid var(--line)}
.cover .meta .k{font-family:var(--font-label);font-size:.66rem;letter-spacing:.16em;
  text-transform:uppercase;color:var(--muted)}
.cover .meta .v{font-family:var(--font-display);font-size:var(--s-0);margin-top:.2rem}
/* content */
.content{max-width:66ch}
h2.sec{font-family:var(--font-display);font-weight:600;font-size:var(--s-2);letter-spacing:-.01em;
  margin:2.4rem 0 .85rem;display:flex;align-items:baseline;gap:.7rem}
h2.sec:first-child{margin-top:0}
h2.sec::before{content:"";width:.5rem;height:.5rem;background:var(--accent);transform:rotate(45deg);flex:none}
.content h3{font-family:var(--font-display);font-size:var(--s-1);margin:1.6rem 0 .5rem}
.content p{margin:0 0 1rem;max-width:66ch}
.content .lead{font-size:var(--s-1);line-height:1.5;color:var(--ink-2)}
.content ul,.content ol{margin:0 0 1rem;padding-left:1.2rem}
.content li{margin:.3rem 0}
.content blockquote{margin:1.8rem 0;padding:.2rem 0 .2rem 1.4rem;
  border-left:2px solid var(--accent);font-family:var(--font-display);font-size:var(--s-1);
  font-style:italic;color:var(--ink);text-wrap:balance}
.content strong{font-weight:600;color:var(--ink)}
.content code{font-family:var(--font-label);font-size:.9em;background:var(--accent-soft);
  padding:.1em .35em;border-radius:3px}
.content a{color:var(--accent-ink)}
:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
"""

# Print variant: the running header/footer come from Chromium's page templates
# (they repeat on every page), so the in-document chrome is dropped. The cover
# takes its own page; sections avoid breaking across a heading.
PRINT_CSS = """
@page{size:A4;margin:22mm 16mm 18mm}
body{background:#fff}
.doc{max-width:none;margin:0;padding:0}
.page{box-shadow:none;border:none;border-radius:0;margin:0;padding:0;max-width:none;background:transparent}
.cover{min-height:238mm;break-after:page}
.content{max-width:none}
h2.sec{break-after:avoid}
.content h3{break-after:avoid}
.content blockquote,.content li{break-inside:avoid}
"""


class HtmlRenderer:
    name = "html"
    extension = "html"

    def render(self, doc: AssembledDoc, theme: Theme, out_dir: Path, basename: str) -> Path:
        page = build_html(doc, theme)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{basename}.{self.extension}"
        path.write_text(page, encoding="utf-8")
        return path


def build_html(doc: AssembledDoc, theme: Theme, *, print_mode: bool = False) -> str:
    css = theme_to_css(theme) + COMPONENTS_CSS + (PRINT_CSS if print_mode else "")
    return (
        "<!doctype html>\n"
        f'<html lang="en" data-theme="light">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{_esc(doc.title)}</title>\n"
        f"<style>{css}</style>\n</head>\n<body>\n"
        f'<div class="doc">\n{_cover(doc)}\n{_content(doc, chrome=not print_mode)}\n</div>\n'
        "</body>\n</html>\n"
    )


def _cover(doc: AssembledDoc) -> str:
    conf = doc.meta.get("confidentiality", "Confidential")
    metas = [
        ("Prepared for", doc.meta.get("prepared_for")),
        ("Stage", doc.meta.get("stage")),
        ("Date", doc.meta.get("date")),
        ("Contact", doc.meta.get("contact")),
    ]
    cells = "".join(
        f'<div class="m"><div class="k">{_esc(k)}</div><div class="v">{_esc(v)}</div></div>'
        for k, v in metas
        if v
    )
    sub = f'<p class="sub">{_esc(doc.subtitle)}</p>' if doc.subtitle else ""
    return (
        '<section class="page cover">'
        f'<div class="top">{_brand(doc)}<span class="label">{_esc(conf)}</span></div>'
        '<div class="center">'
        f'<span class="kicker label">{_esc(doc.doc_title)}</span>'
        f"<h1>{_esc(doc.company)}</h1>{sub}</div>"
        f'<div class="meta">{cells}</div>'
        "</section>"
    )


def _content(doc: AssembledDoc, *, chrome: bool = True) -> str:
    conf = doc.meta.get("confidentiality", "Confidential")
    blocks = []
    for i, sec in enumerate(doc.sections):
        body = markdown_to_html(sec.body)
        if i == 0:
            body = body.replace("<p>", '<p class="lead">', 1)
        blocks.append(f'<h2 class="sec">{_esc(sec.title)}</h2>\n{body}')
    head = (
        f'<div class="runhead">{_brand(doc)}<span>{_esc(doc.doc_title)}</span></div>'
        if chrome
        else ""
    )
    foot = (
        f'<div class="runfoot"><span class="conf">{_esc(conf)}</span>'
        f"<span>{_esc(doc.company)}</span></div>"
        if chrome
        else ""
    )
    body = "".join(blocks)
    return f'<section class="page">{head}<div class="content">{body}</div>{foot}</section>'


def _brand(doc: AssembledDoc) -> str:
    # An uploaded logo replaces the accent dot; the wordmark stays either way.
    if doc.logo.startswith("data:image/"):
        mark = f'<img class="logo" src="{html.escape(doc.logo, quote=True)}" alt="">'
    else:
        mark = '<span class="dot"></span>'
    return f'<span class="brandmark">{mark}<span class="wm">{_esc(doc.company)}</span></span>'


def _esc(text: str | None) -> str:
    return html.escape(text or "", quote=True)
