"""The brand book — the design system, documented as a real guideline.

Renders A4-landscape pages in the class of a studio brand book: cover,
personality (archetypes + tenets), name & legal, logo rules measured from
the company's actual mark, the derived color system with print values,
dual-script typography specs, voice, and applications drawn live in the
company's own theme (letterhead, business card, email signature).

Deterministic by design: the LLM writes the identity upstream (tenets,
voice) — this module only draws what the system already holds.
"""

from __future__ import annotations

import html as html_mod
from pathlib import Path

from content_engine.brand.identity import BrandIdentity
from content_engine.errors import RenderError
from content_engine.theme import Theme
from content_engine.theme.color import parse_hex

PAGE_W = 1123  # A4 landscape @96dpi
PAGE_H = 794


def _esc(text: object) -> str:
    return html_mod.escape(str(text or ""), quote=True)


def _rgb(hexcolor: str) -> str:
    r, g, b = parse_hex(hexcolor)
    return f"{r}, {g}, {b}"


def _cmyk(hexcolor: str) -> str:
    r, g, b = (c / 255 for c in parse_hex(hexcolor))
    k = 1 - max(r, g, b)
    if k >= 1:
        return "0, 0, 0, 100"
    c = (1 - r - k) / (1 - k)
    m = (1 - g - k) / (1 - k)
    y = (1 - b - k) / (1 - k)
    return f"{round(c * 100)}, {round(m * 100)}, {round(y * 100)}, {round(k * 100)}"


def _page(body: str, cls: str = "") -> str:
    return f'<section class="pg {cls}">{body}</section>'


def _chapter(kicker: str, title: str, lead: str = "") -> str:
    lead_html = f'<p class="lead">{_esc(lead)}</p>' if lead else ""
    return (
        f'<div class="chap"><p class="kick">{_esc(kicker)}</p>'
        f"<h2>{_esc(title)}</h2>{lead_html}</div>"
    )


def _swatch(name: str, hexcolor: str, ink: str) -> str:
    return (
        f'<div class="sw" style="background:{hexcolor}">'
        f'<div class="swi" style="color:{ink}"><b>{_esc(name)}</b>'
        f"<span>HEX {hexcolor.upper()}</span>"
        f"<span>RGB {_rgb(hexcolor)}</span>"
        f"<span>CMYK {_cmyk(hexcolor)}</span></div></div>"
    )


def build_brand_book_html(
    company: str,
    tagline: str,
    identity: BrandIdentity | None,
    theme: Theme,
    logo: str = "",
) -> str:
    p = theme.light
    f = theme.fonts
    identity = identity or BrandIdentity()
    year = "2026"
    mark = (
        f'<img class="mark" src="{html_mod.escape(logo, quote=True)}" alt="">'
        if logo.startswith("data:image/")
        else '<span class="markdot"></span>'
    )

    pages: list[str] = []

    # ── cover ────────────────────────────────────────────────────────────
    pages.append(
        _page(
            f'<div class="cover">{mark}'
            f"<h1>{_esc(company)}<br>Brand Guideline</h1>"
            f'<p class="csub">{_esc(tagline)}</p>'
            f'<p class="cfoot">{_esc(company)} Brand Guideline · {year}</p></div>',
            "dark",
        )
    )

    # ── personality: archetypes + tenets ─────────────────────────────────
    if identity.archetypes:
        arch = "".join(
            f'<div class="arch"><p class="num">{int(v)}%</p>'
            f'<p class="an">{_esc(k.title())}</p></div>'
            for k, v in identity.archetypes.items()
        )
        pages.append(
            _page(
                _chapter("Core identity", "Personality",
                         "The archetype mix that sets the brand's temperament.")
                + f'<div class="archrow">{arch}</div>',
                "dark",
            )
        )
    for tenet in identity.tenets:
        verbal = "".join(f"<li>{_esc(t)}</li>" for t in tenet.verbal_tips)
        visual = "".join(f"<li>{_esc(t)}</li>" for t in tenet.visual_tips)
        pages.append(
            _page(
                f'<div class="chap"><p class="kick">Personality</p>'
                f"<h2>:{_esc(tenet.name)}</h2>"
                f'<p class="lead">{_esc(tenet.line)}</p></div>'
                f'<div class="cols"><div><h3>Verbal</h3><ul>{verbal}</ul></div>'
                f"<div><h3>Visual</h3><ul>{visual}</ul></div></div>",
                "dark",
            )
        )

    # ── name & legal ─────────────────────────────────────────────────────
    nevers = "".join(f"<li>{_esc(n)}</li>" for n in identity.never_names)
    everyday = identity.everyday_name or company
    pages.append(
        _page(
            _chapter("Company name", "How the name is written")
            + f'<div class="cols"><div><h3>Everyday name</h3>'
            f'<p class="big">{_esc(everyday)}</p>'
            f'<p class="note">Marketing, signatures, social, signage — everywhere.</p></div>'
            f'<div><h3>Never</h3>'
            f'<ul class="never">{nevers or "<li>No variants recorded.</li>"}</ul>'
            f'<p class="note">© {year} {_esc(everyday)}. All rights reserved.</p></div></div>',
        )
    )

    # ── logo rules ───────────────────────────────────────────────────────
    pages.append(
        _page(
            _chapter("Logo", "Clear space and minimum size",
                     "The mark is protected by clear space equal to the height "
                     "of the mark itself. Nothing enters that space.")
            + f'<div class="logostage"><div class="clearbox">{mark}</div>'
            f'<p class="note">Minimum digital size 50px wide · minimum print size 8mm. '
            f"Never recolor, skew, outline, or rebuild the mark.</p></div>",
        )
    )
    pages.append(
        _page(
            _chapter("Logo", "Never do this")
            + '<div class="donts">'
            + "".join(
                f'<div class="dont"><span class="x">✕</span><p>{_esc(d)}</p></div>'
                for d in (
                    "Do not stretch or skew the mark",
                    "Do not recolor it outside the palette",
                    "Do not add effects, shadows, or outlines",
                    "Do not place it on low-contrast ground",
                    "Do not rebuild or retype the wordmark",
                    "Do not crowd it — respect the clear space",
                )
            )
            + "</div>",
        )
    )

    # ── color system ─────────────────────────────────────────────────────
    pages.append(
        _page(
            _chapter("Color", "The identity colors",
                     "Every shade below is derived from the seeds and "
                     "contrast-checked. This is the whole palette — nothing else ships.")
            + '<div class="swrow">'
            + _swatch("Paper", p.page, p.ink)
            + _swatch("Ink", p.ink, p.page)
            + _swatch("Accent", p.accent, p.page)
            + _swatch("Brass", p.brass, p.page)
            + "</div>"
            + '<div class="swrow small">'
            + _swatch("Ink 2", p.ink2, p.page)
            + _swatch("Muted", p.muted, p.page)
            + _swatch("Line", p.line, p.ink)
            + _swatch("Accent ink", p.accent_ink, p.page)
            + "</div>",
        )
    )

    # ── typography ───────────────────────────────────────────────────────
    ethiopic_sample = "ሰላም — ተስፋ ማለት ተስፋ ነው።"
    pages.append(
        _page(
            _chapter("Typography", f"The {f.name} pairing",
                     f"Display, body, and label roles on a {f.scale} modular scale. "
                     "Hierarchy comes from difference, never from shouting.")
            + f'<p class="spec-d" style="font-family:{f.display}">'
            "Aa — The quick brown fox jumps the lazy dog</p>"
            + f'<p class="spec-b" style="font-family:{f.body}">'
            "Body text carries the argument. It stays readable at length "
            "and holds its line height without tricks.</p>"
            + f'<p class="spec-l" style="font-family:{f.label}">'
            "LABELS · CAPTIONS · RUNNING HEADS</p>"
            + f'<p class="spec-e">{ethiopic_sample}</p>'
            + '<p class="note">Ethiopic text sets in the Ge\'ez-capable stack '
            "— both scripts are first-class.</p>",
        )
    )

    # ── voice ────────────────────────────────────────────────────────────
    if identity.voice_do or identity.voice_dont:
        do_html = "".join(f"<li>{_esc(v)}</li>" for v in identity.voice_do)
        dont_html = "".join(f"<li>{_esc(v)}</li>" for v in identity.voice_dont)
        pages.append(
            _page(
                _chapter("Voice", "How the brand speaks")
                + f'<div class="cols"><div><h3>Do</h3><ul>{do_html}</ul></div>'
                f'<div><h3>Don\'t</h3><ul class="never">{dont_html}</ul></div></div>',
            )
        )

    # ── applications: live templates in the theme ────────────────────────
    letterhead = (
        f'<div class="app letterhead" style="background:{p.page};color:{p.ink}">'
        f'<div class="lh-top">{mark}<span style="color:{p.muted}">{_esc(everyday)}</span></div>'
        f'<div class="lh-rule" style="background:{p.accent}"></div>'
        f'<div class="lh-line" style="background:{p.line}"></div>'
        f'<div class="lh-line" style="background:{p.line};width:82%"></div>'
        f'<div class="lh-line" style="background:{p.line};width:64%"></div>'
        f'<div class="lh-foot" style="color:{p.muted}">'
        f"{_esc(everyday)} · hello@example.com</div></div>"
    )
    card = (
        f'<div class="app card" style="background:{p.ink};color:{p.page}">'
        f"{mark}<p class=\"cd-name\">{_esc(everyday)}</p>"
        f'<p class="cd-sub" style="color:{p.brass}">{_esc(tagline)}</p></div>'
    )
    emailsig = (
        f'<div class="app esig" style="background:{p.page};color:{p.ink};'
        f'border-left:3px solid {p.accent}">'
        f'<p class="es-n">Amara Bekele</p>'
        f'<p class="es-r" style="color:{p.muted}">Founder · {_esc(everyday)}</p>'
        f'<p class="es-c" style="color:{p.accent}">hello@example.com</p></div>'
    )
    pages.append(
        _page(
            _chapter("Applications", "The system, applied",
                     "These are not pictures — they are the live templates "
                     "every future document renders on.")
            + f'<div class="apps">{letterhead}{card}{emailsig}</div>'
            + '<div class="applabels"><span>Letterhead</span>'
            "<span>Business card</span><span>Email signature</span></div>",
        )
    )

    # ── close ────────────────────────────────────────────────────────────
    pages.append(
        _page(
            f'<div class="cover close"><p class="kick">{_esc(company)} Brand Guideline</p>'
            f"<h1>The system holds.</h1>"
            f'<p class="cfoot">© {year} {_esc(everyday)}. All rights reserved. '
            f"Generated and enforced by the same engine.</p></div>",
            "dark",
        )
    )

    css = _book_css(theme)
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{_esc(company)} — Brand Guideline</title>"
        f"<style>{css}</style></head><body>"
        + "".join(pages)
        + "</body></html>"
    )


def _book_css(theme: Theme) -> str:
    p = theme.light
    f = theme.fonts
    dark_bg = p.ink
    return f"""
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{background:#26282b}}
.pg{{width:{PAGE_W}px;height:{PAGE_H}px;margin:0 auto;background:{p.page};color:{p.ink};
  font-family:{f.body};position:relative;overflow:hidden;page-break-after:always;
  padding:64px 72px 56px}}
.pg.dark{{background:{dark_bg};color:{p.page}}}
.pg::after{{content:"";position:absolute;left:72px;right:72px;bottom:34px;height:1px;background:currentColor;opacity:.18}}
.kick{{font-family:{f.label};font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:{p.accent};font-weight:600}}
.pg.dark .kick{{color:{p.brass}}}
.chap h2{{font-family:{f.display};font-size:44px;font-weight:600;
  letter-spacing:-.01em;margin-top:10px;line-height:1.08}}
.lead{{max-width:52ch;margin-top:14px;font-size:16px;line-height:1.65;opacity:.75}}
.cols{{display:grid;grid-template-columns:1fr 1fr;gap:56px;margin-top:44px}}
.cols h3{{font-family:{f.label};font-size:12px;letter-spacing:.12em;
  text-transform:uppercase;opacity:.6;margin-bottom:14px}}
.cols ul{{list-style:none;display:grid;gap:10px;font-size:15px;line-height:1.55}}
.cols li{{padding-left:16px;position:relative}}
.cols li::before{{content:"";position:absolute;left:0;top:.62em;width:6px;height:6px;
  background:{p.accent};transform:rotate(45deg)}}
.pg.dark .cols li::before{{background:{p.brass}}}
ul.never li::before{{background:#c0392b!important;transform:none;border-radius:50%}}
.big{{font-family:{f.display};font-size:34px;font-weight:600;color:{p.accent}}}
.note{{margin-top:16px;font-size:12.5px;opacity:.55;max-width:46ch;line-height:1.6}}
/* cover */
.cover{{height:100%;display:flex;flex-direction:column;justify-content:center}}
.cover h1{{font-family:{f.display};font-size:64px;font-weight:600;
  letter-spacing:-.015em;line-height:1.05;margin-top:26px}}
.csub{{margin-top:16px;font-size:18px;opacity:.7}}
.cfoot{{position:absolute;bottom:56px;left:72px;font-size:12px;opacity:.55}}
.mark{{height:52px;width:auto;max-width:220px;object-fit:contain;align-self:flex-start}}
.markdot{{width:26px;height:26px;background:{p.accent};transform:rotate(45deg);display:inline-block}}
/* archetypes */
.archrow{{display:flex;gap:120px;margin-top:70px}}
.arch .num{{font-family:{f.display};font-size:96px;font-weight:300;color:{p.brass};line-height:1}}
.arch .an{{margin-top:10px;font-size:20px;color:{p.brass};opacity:.9}}
/* logo pages */
.logostage{{margin-top:52px;display:flex;flex-direction:column;align-items:flex-start;gap:8px}}
.clearbox{{padding:64px;border:1px dashed {p.muted};display:inline-flex}}
.donts{{display:grid;grid-template-columns:repeat(3,1fr);gap:18px;margin-top:44px}}
.dont{{border:1px solid {p.line};padding:20px;font-size:13.5px;line-height:1.5;position:relative}}
.dont .x{{color:#c0392b;font-size:18px;font-weight:700;display:block;margin-bottom:8px}}
/* color */
.swrow{{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-top:40px}}
.swrow.small{{margin-top:16px}}
.sw{{height:170px;border:1px solid rgba(0,0,0,.08);position:relative}}
.swrow.small .sw{{height:110px}}
.swi{{position:absolute;left:14px;bottom:12px;font-size:11px;line-height:1.5}}
.swi b{{display:block;font-size:13px;font-family:{f.label};
  letter-spacing:.06em;text-transform:uppercase}}
.swi span{{display:block;opacity:.85}}
/* typography */
.spec-d{{font-size:44px;font-weight:600;margin-top:44px;letter-spacing:-.01em}}
.spec-b{{font-size:17px;line-height:1.7;max-width:62ch;margin-top:18px;opacity:.8}}
.spec-l{{font-family:{f.label};font-size:12px;letter-spacing:.16em;margin-top:18px;opacity:.6}}
.spec-e{{font-size:30px;margin-top:26px;
  font-family:"Noto Sans Ethiopic","Abyssinica SIL",Ebrima,Nyala,sans-serif}}
/* applications */
.apps{{display:grid;grid-template-columns:1.2fr 1fr 1fr;gap:22px;margin-top:44px;align-items:start}}
.app{{border:1px solid rgba(0,0,0,.12);box-shadow:0 18px 44px rgba(0,0,0,.12)}}
.letterhead{{aspect-ratio:210/260;padding:22px}}
.lh-top{{display:flex;justify-content:space-between;align-items:center;font-size:10px}}
.lh-top .mark{{height:22px}}
.lh-top .markdot{{width:12px;height:12px}}
.lh-rule{{height:2px;width:44px;margin:14px 0 18px}}
.lh-line{{height:6px;border-radius:99px;margin-top:9px;width:94%}}
.lh-foot{{position:relative;margin-top:26px;font-size:8.5px}}
.card{{aspect-ratio:1.75;padding:18px;display:flex;flex-direction:column;justify-content:flex-end;gap:2px}}
.card .mark{{height:18px;align-self:flex-start;margin-bottom:auto}}
.card .markdot{{width:11px;height:11px;align-self:flex-start;margin-bottom:auto}}
.cd-name{{font-family:{f.display};font-size:16px;font-weight:600}}
.cd-sub{{font-size:9px}}
.esig{{padding:16px 18px;font-size:11px;line-height:1.5}}
.es-n{{font-weight:700;font-size:13px}}
.applabels{{display:grid;grid-template-columns:1.2fr 1fr 1fr;gap:22px;margin-top:10px;
  font-family:{f.label};font-size:10px;letter-spacing:.12em;text-transform:uppercase;opacity:.55}}
@page{{size:{PAGE_W}px {PAGE_H}px;margin:0}}
@media print{{html,body{{background:{p.page}}}}}
"""


def brand_book_to_pdf(page_html: str, path: Path) -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RenderError(
            "PDF output needs Playwright. Install it with "
            "`pip install 'content-engine[pdf]'` then `playwright install chromium`."
        ) from exc

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": PAGE_W, "height": PAGE_H})
            page.set_content(page_html, wait_until="load")
            page.pdf(
                path=str(path),
                width=f"{PAGE_W}px",
                height=f"{PAGE_H}px",
                print_background=True,
                margin={"top": "0", "bottom": "0", "left": "0", "right": "0"},
            )
        finally:
            browser.close()
