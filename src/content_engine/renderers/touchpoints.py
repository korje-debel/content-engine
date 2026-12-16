"""Touchpoint assets — the system, out in the world as usable files.

The book DOCUMENTS the touchpoints; this module PRODUCES them from the
same system: real files a founder can hand to a printer or upload to a
platform. Print pieces render to PDF, screen pieces to PNG, the email
signature stays HTML. Every builder is a pure HTML function (testable
without a browser); Playwright turns them into files.

Output layout: ``brand/touchpoints/<id>.<ext>`` per asset.
"""

from __future__ import annotations

import html as html_mod
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from content_engine.brand.identity import BrandIdentity
from content_engine.brand.pattern import pattern_data_uri
from content_engine.errors import RenderError
from content_engine.theme import Theme


def _esc(text: object) -> str:
    return html_mod.escape(str(text or ""), quote=True)


@dataclass(frozen=True)
class TouchpointSpec:
    id: str
    title: str
    kind: str  # "pdf" | "png" | "html"
    width: int
    height: int


@dataclass
class _Ctx:
    company: str
    tagline: str
    everyday: str
    essence: str
    say: str
    theme: Theme
    mark: str
    band: str


def _make_ctx(
    company: str, tagline: str, identity: BrandIdentity | None, theme: Theme, logo: str
) -> _Ctx:
    ident = identity or BrandIdentity()
    mark = (
        f'<img class="mark" src="{html_mod.escape(logo, quote=True)}" alt="">'
        if logo.startswith("data:image/")
        else '<span class="markdot"></span>'
    )
    return _Ctx(
        company=company,
        tagline=ident.tagline or tagline,
        everyday=ident.everyday_name or company,
        essence=ident.essence or ident.tagline or tagline,
        say=ident.say_example or ident.tagline or tagline,
        theme=theme,
        mark=mark,
        band=pattern_data_uri(theme.light.brass, seed=company, width=1200, height=64),
    )


def _base_css(c: _Ctx, w: int, h: int) -> str:
    p = c.theme.light
    f = c.theme.fonts
    return (
        "*{margin:0;padding:0;box-sizing:border-box}"
        f"body{{width:{w}px;height:{h}px;background:{p.page};color:{p.ink};"
        f"font-family:{f.body};position:relative;overflow:hidden}}"
        f".display{{font-family:{f.display}}}"
        f".label{{font-family:{f.label};text-transform:uppercase;letter-spacing:.14em}}"
        ".mark{height:48px;width:auto;max-width:200px;object-fit:contain}"
        f".markdot{{width:24px;height:24px;background:{p.accent};"
        "transform:rotate(45deg);display:inline-block}"
        ".band{position:absolute;left:0;right:0;bottom:0;background-repeat:repeat-x}"
    )


def _doc(c: _Ctx, w: int, h: int, extra_css: str, body: str) -> str:
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<style>{_base_css(c, w, h)}{extra_css}</style></head>"
        f"<body>{body}</body></html>"
    )


# ── builders ────────────────────────────────────────────────────────────

LETTERHEAD = TouchpointSpec("letterhead", "Letterhead", "pdf", 794, 1123)


def letterhead_html(c: _Ctx) -> str:
    p = c.theme.light
    css = (
        ".head{display:flex;justify-content:space-between;align-items:center;"
        "padding:56px 64px 0}"
        f".co{{font-size:12px;color:{p.muted}}}"
        f".rule{{height:2px;width:52px;background:{p.accent};margin:22px 64px 0}}"
        ".band{height:34px;background-size:auto 34px;opacity:.85}"
        f".foot{{position:absolute;bottom:52px;left:64px;right:64px;font-size:10.5px;"
        f"color:{p.muted};display:flex;justify-content:space-between}}"
    )
    body = (
        f'<div class="head">{c.mark}<span class="co label">{_esc(c.everyday)}</span></div>'
        '<div class="rule"></div>'
        f'<div class="foot"><span>{_esc(c.everyday)}</span>'
        f"<span>hello@example.com · Addis Ababa</span></div>"
        f'<div class="band" style="background-image:url({c.band})"></div>'
    )
    return _doc(c, LETTERHEAD.width, LETTERHEAD.height, css, body)


BUSINESS_CARD = TouchpointSpec("business-card", "Business card", "pdf", 1050, 600)


def business_card_html(c: _Ctx) -> str:
    p = c.theme.light
    css = (
        f"body{{background:{p.ink};color:{p.page}}}"
        ".wrap{height:100%;padding:52px;display:flex;flex-direction:column}"
        ".name{font-size:44px;font-weight:600;margin-top:auto}"
        f".tag{{font-size:20px;color:{p.brass};margin-top:10px}}"
        ".band{height:26px;background-size:auto 26px}"
    )
    body = (
        f'<div class="wrap">{c.mark}'
        f'<p class="name display">{_esc(c.everyday)}</p>'
        f'<p class="tag">{_esc(c.tagline)}</p></div>'
        f'<div class="band" style="background-image:url({c.band})"></div>'
    )
    return _doc(c, BUSINESS_CARD.width, BUSINESS_CARD.height, css, body)


EMAIL_SIGNATURE = TouchpointSpec("email-signature", "Email signature", "html", 520, 140)


def email_signature_html(c: _Ctx) -> str:
    p = c.theme.light
    f = c.theme.fonts
    # Table-based and inline-styled — email clients accept nothing better.
    return (
        '<table cellpadding="0" cellspacing="0" '
        f'style="font-family:{f.body};border-left:3px solid {p.accent};">'
        '<tr><td style="padding:10px 16px">'
        f'<p style="margin:0;font-weight:700;font-size:15px;color:{p.ink}">'
        "Your Name</p>"
        f'<p style="margin:2px 0 0;font-size:12px;color:{p.muted}">'
        f"Founder · {_esc(c.everyday)}</p>"
        f'<p style="margin:6px 0 0;font-size:12px;color:{p.accent}">'
        "hello@example.com</p>"
        "</td></tr></table>"
    )


SOCIAL_AVATAR = TouchpointSpec("social-avatar", "Social avatar", "png", 800, 800)


def social_avatar_html(c: _Ctx) -> str:
    p = c.theme.light
    css = (
        f"body{{background:{p.ink};display:flex;align-items:center;"
        "justify-content:center}"
        ".mark{height:280px;max-width:520px}"
        f".markdot{{width:200px;height:200px;background:{p.brass}}}"
    )
    return _doc(c, SOCIAL_AVATAR.width, SOCIAL_AVATAR.height, css, c.mark)


SOCIAL_COVER = TouchpointSpec("social-cover", "Social cover", "png", 1500, 500)


def social_cover_html(c: _Ctx) -> str:
    p = c.theme.light
    css = (
        ".wrap{height:100%;padding:64px 80px;display:flex;flex-direction:column;"
        "justify-content:center}"
        ".name{font-size:64px;font-weight:600;margin-top:18px}"
        f".tag{{font-size:24px;color:{p.muted};margin-top:10px}}"
        ".mark{height:64px}"
        ".band{height:36px;background-size:auto 36px}"
    )
    body = (
        f'<div class="wrap">{c.mark}'
        f'<p class="name display">{_esc(c.everyday)}</p>'
        f'<p class="tag">{_esc(c.tagline)}</p></div>'
        f'<div class="band" style="background-image:url({c.band})"></div>'
    )
    return _doc(c, SOCIAL_COVER.width, SOCIAL_COVER.height, css, body)


SOCIAL_POST = TouchpointSpec("social-post", "Post frame", "png", 1080, 1080)


def social_post_html(c: _Ctx) -> str:
    p = c.theme.light
    css = (
        f"body{{background:{p.accent};color:{p.page}}}"
        ".wrap{height:100%;padding:88px;display:flex;flex-direction:column;"
        "justify-content:space-between}"
        ".q{font-size:58px;line-height:1.3;font-weight:600;max-width:16ch}"
        ".foot{display:flex;align-items:center;gap:18px;font-size:22px}"
        ".foot .mark{height:44px}"
        f".foot .markdot{{width:26px;height:26px;background:{p.page}}}"
        ".band{height:30px;background-size:auto 30px;opacity:.7}"
    )
    body = (
        '<div class="wrap">'
        f'<p class="q display">&ldquo;{_esc(c.say)}&rdquo;</p>'
        f'<div class="foot">{c.mark}<span>{_esc(c.everyday)}</span></div></div>'
        f'<div class="band" style="background-image:url({c.band})"></div>'
    )
    return _doc(c, SOCIAL_POST.width, SOCIAL_POST.height, css, body)


ROLLUP_BANNER = TouchpointSpec("rollup-banner", "Roll-up banner", "pdf", 800, 1867)


def rollup_banner_html(c: _Ctx) -> str:
    p = c.theme.light
    css = (
        f"body{{background:{p.ink};color:{p.page}}}"
        ".wrap{height:100%;padding:90px 72px;display:flex;flex-direction:column}"
        ".head{font-size:64px;font-weight:600;line-height:1.15;margin-top:110px;"
        "max-width:14ch}"
        f".sub{{font-size:26px;color:{p.brass};margin-top:34px}}"
        ".mark{height:72px}"
        ".band{height:44px;background-size:auto 44px}"
    )
    body = (
        f'<div class="wrap">{c.mark}'
        f'<p class="head display">{_esc(c.essence)}</p>'
        f'<p class="sub">{_esc(c.everyday)}</p></div>'
        f'<div class="band" style="background-image:url({c.band})"></div>'
    )
    return _doc(c, ROLLUP_BANNER.width, ROLLUP_BANNER.height, css, body)


POSTER_A3 = TouchpointSpec("poster-a3", "A3 poster", "pdf", 1123, 1587)


def poster_a3_html(c: _Ctx) -> str:
    p = c.theme.light
    css = (
        ".wrap{height:100%;padding:110px 96px;display:flex;flex-direction:column}"
        ".head{font-size:84px;font-weight:600;line-height:1.12;max-width:13ch}"
        f".rule{{height:5px;width:64px;background:{p.accent};margin-top:44px}}"
        f".sub{{font-size:24px;color:{p.muted};margin-top:28px}}"
        ".mark{height:56px;margin-top:auto}"
        f".markdot{{margin-top:auto}}"
        ".band{height:40px;background-size:auto 40px}"
    )
    body = (
        '<div class="wrap">'
        f'<p class="head display">{_esc(c.tagline or c.everyday)}</p>'
        '<div class="rule"></div>'
        f'<p class="sub">{_esc(c.everyday)}</p>'
        f"{c.mark}</div>"
        f'<div class="band" style="background-image:url({c.band})"></div>'
    )
    return _doc(c, POSTER_A3.width, POSTER_A3.height, css, body)


PRESENTATION_COVER = TouchpointSpec("presentation-cover", "Presentation cover", "png", 1280, 720)


def presentation_cover_html(c: _Ctx) -> str:
    p = c.theme.light
    css = (
        f"body{{background:{p.ink};color:{p.page}}}"
        ".wrap{height:100%;padding:64px;display:flex;flex-direction:column}"
        ".title{font-size:54px;font-weight:600;line-height:1.15;margin-top:auto;"
        "max-width:20ch}"
        f".sub{{font-size:19px;color:{p.brass};margin-top:16px;margin-bottom:26px}}"
        ".mark{height:44px}"
        ".band{height:26px;background-size:auto 26px;opacity:.85}"
    )
    body = (
        f'<div class="wrap">{c.mark}'
        f'<p class="title display">{_esc(c.tagline or c.everyday)}</p>'
        f'<p class="sub">{_esc(c.everyday)} · 2026</p></div>'
        f'<div class="band" style="background-image:url({c.band})"></div>'
    )
    return _doc(c, PRESENTATION_COVER.width, PRESENTATION_COVER.height, css, body)


#: Every touchpoint the generator produces, with its builder.
TOUCHPOINTS: list[tuple[TouchpointSpec, Callable[[_Ctx], str]]] = [
    (LETTERHEAD, letterhead_html),
    (BUSINESS_CARD, business_card_html),
    (EMAIL_SIGNATURE, email_signature_html),
    (SOCIAL_AVATAR, social_avatar_html),
    (SOCIAL_COVER, social_cover_html),
    (SOCIAL_POST, social_post_html),
    (ROLLUP_BANNER, rollup_banner_html),
    (POSTER_A3, poster_a3_html),
    (PRESENTATION_COVER, presentation_cover_html),
]


def render_touchpoints(
    out_dir: Path,
    company: str,
    tagline: str,
    identity: BrandIdentity | None,
    theme: Theme,
    logo: str = "",
) -> list[dict]:
    """Render every touchpoint into ``out_dir``; returns the file manifest."""

    ctx = _make_ctx(company, tagline, identity, theme, logo)
    out_dir.mkdir(parents=True, exist_ok=True)

    html_specs = [(s, fn) for s, fn in TOUCHPOINTS if s.kind == "html"]
    browser_specs = [(s, fn) for s, fn in TOUCHPOINTS if s.kind != "html"]

    results: list[dict] = []
    for spec, builder in html_specs:
        path = out_dir / f"{spec.id}.html"
        path.write_text(builder(ctx), encoding="utf-8")
        results.append(
            {"id": spec.id, "title": spec.title, "filename": path.name, "kind": spec.kind}
        )

    if browser_specs:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise RenderError(
                "Touchpoint rendering needs Playwright. Install it with "
                "`pip install 'content-engine[pdf]'` then `playwright install chromium`."
            ) from exc

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                for spec, builder in browser_specs:
                    page = browser.new_page(viewport={"width": spec.width, "height": spec.height})
                    page.set_content(builder(ctx), wait_until="load")
                    if spec.kind == "pdf":
                        path = out_dir / f"{spec.id}.pdf"
                        page.pdf(
                            path=str(path),
                            width=f"{spec.width}px",
                            height=f"{spec.height}px",
                            print_background=True,
                            margin={"top": "0", "bottom": "0", "left": "0", "right": "0"},
                        )
                    else:
                        path = out_dir / f"{spec.id}.png"
                        page.screenshot(path=str(path))
                    page.close()
                    results.append(
                        {
                            "id": spec.id,
                            "title": spec.title,
                            "filename": path.name,
                            "kind": spec.kind,
                        }
                    )
            finally:
                browser.close()

    return results
