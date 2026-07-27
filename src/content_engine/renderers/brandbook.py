"""The brand book — the design system, documented as a real guideline.

A4-landscape pages in the class of a studio brand book (references: the
ArtEthio and Digaf guidelines): cover, table of contents, section
dividers, the named archetype, personality, vision/purpose, mission and
values, essence and tagline, tenets, voice tones with say/avoid, name
rules, the logo system, the derived color system with print values and
usage ratios, dual-script typography, type commandments, the generative
brand pattern, the imagery brief, and applications drawn live in the
company's own theme.

Deterministic by design: the LLM writes the identity upstream — this
module only draws what the system already holds. Pages appear only when
their chapter has content; the book grows as the studio fills the system.
"""

from __future__ import annotations

import html as html_mod
from pathlib import Path

from content_engine.brand.identity import BrandIdentity
from content_engine.brand.pattern import family_for, pattern_data_uri
from content_engine.errors import RenderError
from content_engine.theme import Theme
from content_engine.theme.color import darken, lighten, parse_hex

PAGE_W = 1123  # A4 landscape @96dpi
PAGE_H = 794

YEAR = "2026"


def _esc(text: object) -> str:
    return html_mod.escape(str(text or ""), quote=True)


def _rgb(hexcolor: str) -> str:
    r, g, b = parse_hex(hexcolor)
    return f"{r} {g} {b}"


def _cmyk(hexcolor: str) -> str:
    r, g, b = (c / 255 for c in parse_hex(hexcolor))
    k = 1 - max(r, g, b)
    if k >= 1:
        return "0 0 0 100"
    c = (1 - r - k) / (1 - k)
    m = (1 - g - k) / (1 - k)
    y = (1 - b - k) / (1 - k)
    return f"{round(c * 100)} {round(m * 100)} {round(y * 100)} {round(k * 100)}"


class _Book:
    """Collects chapters so the table of contents can number them."""

    def __init__(self) -> None:
        self.pages: list[tuple[str, str, str]] = []  # (section, title, html)

    def add(self, section: str, title: str, body: str, cls: str = "") -> None:
        page = f'<section class="pg {cls}">{body}</section>'
        self.pages.append((section, title, page))


def _chapter(kicker: str, title: str, lead: str = "") -> str:
    lead_html = f'<p class="lead">{_esc(lead)}</p>' if lead else ""
    return (
        f'<div class="chap"><p class="kick">{_esc(kicker)}</p>'
        f"<h2>{_esc(title)}</h2>{lead_html}</div>"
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
    ident = identity or BrandIdentity()
    everyday = ident.everyday_name or company
    tagline = ident.tagline or tagline
    has_logo = logo.startswith("data:image/")
    mark = (
        f'<img class="mark" src="{html_mod.escape(logo, quote=True)}" alt="">'
        if has_logo
        else '<span class="markdot"></span>'
    )
    band = pattern_data_uri(p.brass, seed=company, width=PAGE_W, height=64)
    band_ink = pattern_data_uri(p.ink, seed=company, width=PAGE_W, height=64)

    book = _Book()

    # ── cover ────────────────────────────────────────────────────────────
    book.add(
        "",
        "Welcome",
        f'<div class="cover">{mark}'
        f"<h1>{_esc(company)}<br>Brand Guidelines</h1>"
        + (f'<p class="csub">{_esc(tagline)}</p>' if tagline else "")
        + f'<p class="cfoot">{_esc(company)} · Brand Guidelines · {YEAR}</p>'
        f'<div class="coverband" style="background-image:url({band})"></div></div>',
        "dark",
    )

    # ── who we are ───────────────────────────────────────────────────────
    if ident.personality or ident.archetype_name or ident.archetypes:
        chips = "".join(
            f'<span class="chip {"solid" if i % 2 == 0 else ""}">{_esc(t)}</span>'
            for i, t in enumerate(ident.personality)
        )
        mix = "".join(
            f'<div class="arch"><p class="num">{int(v)}%</p>'
            f'<p class="an">{_esc(k.title())}</p></div>'
            for k, v in ident.archetypes.items()
        )
        panel = (
            f'<div class="archpanel">'
            f'<h3 class="archname">{_esc(ident.archetype_name or "—")}</h3>'
            f"{mark}"
            f'<p class="archrole">Primary archetype</p>'
            f'<p class="archline">{_esc(ident.archetype_meaning)}</p>'
            + (f'<div class="archrow">{mix}</div>' if mix else "")
            + "</div>"
        )
        book.add(
            "Who We Are",
            "Personality & Archetype",
            _chapter("Who we are", f"About {everyday}")
            + '<div class="cols"><div>'
            + (
                f'<p class="lead">{_esc(ident.descriptor or tagline)}</p>'
                if (ident.descriptor or tagline)
                else ""
            )
            + (
                f'<p class="sublabel">Our personality</p><div class="chips">{chips}</div>'
                if chips
                else ""
            )
            + f"</div>{panel}</div>",
        )

    if ident.vision or ident.purpose:
        book.add(
            "Who We Are",
            "Vision & Purpose",
            '<div class="cols editorial">'
            f'<div><p class="sublabel">Our vision</p>'
            f'<p class="serif-big">{_esc(ident.vision)}</p></div>'
            f'<div class="leftline"><p class="sublabel">Our purpose</p>'
            f'<p class="serif-big">{_esc(ident.purpose)}</p></div></div>',
        )

    if ident.mission or ident.values:
        values = "".join(
            f'<div class="val"><p class="valname">{_esc(v.name)}</p>'
            f'<p class="valline">{_esc(v.line)}</p></div>'
            for v in ident.values
        )
        book.add(
            "Who We Are",
            "Mission & Values",
            f'<p class="sublabel">Our mission</p>'
            f'<p class="serif-big missionline">{_esc(ident.mission)}</p>'
            + (
                f'<p class="sublabel valhead">Our values</p><div class="vals">{values}</div>'
                if values
                else ""
            ),
        )

    if ident.essence or tagline:
        book.add(
            "Who We Are",
            "Brand Essence",
            '<div class="cols">'
            f'<div><p class="kick">Brand essence</p>'
            f'<p class="essence">{_esc(ident.essence)}</p>'
            + (
                f'<p class="sublabel desclabel">Brand descriptor</p>'
                f'<p class="desc">{_esc(ident.descriptor)}</p>'
                if ident.descriptor
                else ""
            )
            + "</div>"
            f'<div><p class="kick">Recommended tagline</p>'
            f'<p class="essence">{_esc(tagline)}</p>'
            + (f'<p class="note">{_esc(ident.tagline_note)}</p>' if ident.tagline_note else "")
            + "</div></div>",
            "dark",
        )

    for tenet in ident.tenets:
        verbal = "".join(f"<li>{_esc(t)}</li>" for t in tenet.verbal_tips)
        visual = "".join(f"<li>{_esc(t)}</li>" for t in tenet.visual_tips)
        book.add(
            "Who We Are",
            f"Tenet: {tenet.name}",
            f'<div class="chap"><p class="kick">Personality</p>'
            f"<h2>:{_esc(tenet.name)}</h2>"
            f'<p class="lead">{_esc(tenet.line)}</p></div>'
            f'<div class="cols"><div><h3>Verbal</h3><ul>{verbal}</ul></div>'
            f"<div><h3>Visual</h3><ul>{visual}</ul></div></div>",
            "dark",
        )

    # ── voice ────────────────────────────────────────────────────────────
    if ident.voice_tones or ident.say_example or ident.voice_do or ident.voice_dont:
        book.add("Our Voice", "divider", _divider_body(mark, "Our Voice",
                 "how the brand sounds, everywhere it speaks"), "dark divider")
        tones = "".join(
            f'<div class="tone"><p class="tonename">{_esc(t.name)}</p>'
            f'<p class="tonerule">{_esc(t.rule)}</p></div>'
            for t in ident.voice_tones
        )
        do_html = "".join(f"<li>{_esc(v)}</li>" for v in ident.voice_do)
        dont_html = "".join(f"<li>{_esc(v)}</li>" for v in ident.voice_dont)
        say_panel = (
            f'<div class="saypanel"><p class="sublabel inv">Say</p>'
            f'<p class="sayline">&ldquo;{_esc(ident.say_example)}&rdquo;</p>'
            f'<p class="sublabel inv avoidhead">Avoid</p>'
            f'<p class="avoidline">{_esc(ident.avoid_note)}</p></div>'
            if (ident.say_example or ident.avoid_note)
            else ""
        )
        book.add(
            "Our Voice",
            "Brand Tone",
            _chapter("Our voice", f"How {everyday} sounds")
            + f'<div class="cols voicecols"><div class="tones">{tones}'
            + (
                f'<div class="cols mini"><div><h3>Do</h3><ul>{do_html}</ul></div>'
                f'<div><h3>Don&rsquo;t</h3><ul class="never">{dont_html}</ul></div></div>'
                if (do_html or dont_html)
                else ""
            )
            + f"</div>{say_panel}</div>",
        )

    # ── name rules ───────────────────────────────────────────────────────
    nevers = "".join(f"<li>{_esc(n)}</li>" for n in ident.never_names)
    book.add(
        "Our Voice",
        "Company Name",
        _chapter("Company name", "How the name is written")
        + f'<div class="cols"><div><h3>Everyday name</h3>'
        f'<p class="big">{_esc(everyday)}</p>'
        f'<p class="note">Marketing, signatures, social, signage — everywhere.</p></div>'
        f"<div><h3>Never</h3>"
        f'<ul class="never">{nevers or "<li>No variants recorded.</li>"}</ul>'
        f'<p class="note">&copy; {YEAR} {_esc(everyday)}. All rights reserved.</p></div></div>',
    )

    # ── logo system ──────────────────────────────────────────────────────
    book.add("Logo System", "divider", _divider_body(mark, "Logo System",
             "the mark, protected and consistent"), "dark divider")
    grounds = (
        f'<div class="lg" style="background:{p.page};color:{p.ink}">{mark}'
        f'<p class="lgl">On paper</p></div>'
        f'<div class="lg" style="background:{p.ink};color:{p.page}">{mark}'
        f'<p class="lgl">Reverse</p></div>'
        f'<div class="lg" style="background:{p.accent};color:{p.page}">{mark}'
        f'<p class="lgl">On accent</p></div>'
    )
    book.add(
        "Logo System",
        "Approved Backgrounds",
        _chapter("Logo", "Approved backgrounds",
                 "The mark lives on the brand's own grounds — never on noise.")
        + f'<div class="lgrow">{grounds}</div>'
        + '<p class="note">On photography: place the mark in a quiet area, '
        "or on a subtle solid panel when the background is busy.</p>",
    )
    book.add(
        "Logo System",
        "Clear Space & Size",
        _chapter("Logo", "Clear space and minimum size",
                 "Clear space equal to the height of the mark on every side. "
                 "Nothing enters that space.")
        + f'<div class="cols"><div class="logostage">'
        f'<div class="clearbox">{mark}</div></div>'
        '<div><h3>Minimum sizes</h3><table class="sizes">'
        "<tr><td>Mark</td><td>print 8 mm</td><td>digital 24 px</td></tr>"
        "<tr><td>With wordmark</td><td>print 30 mm</td><td>digital 120 px</td></tr>"
        "</table>"
        '<p class="note">Never recolor, skew, outline, or rebuild the mark.</p></div></div>',
    )
    donts = "".join(
        f'<div class="dont"><span class="x">&#10005;</span><p>{_esc(d)}</p></div>'
        for d in (
            "Do not stretch or skew the mark",
            "Do not recolor it outside the palette",
            "Do not add shadows, strokes, or effects",
            "Do not place it on low-contrast ground",
            "Do not rebuild or retype the wordmark",
            "Do not crowd it — respect the clear space",
        )
    )
    book.add(
        "Logo System",
        "Logo Rules",
        _chapter("Logo", "Never do this") + f'<div class="donts">{donts}</div>',
    )
    book.add(
        "Logo System",
        "Badges & Favicon",
        _chapter("Logo", "Compact brand assets",
                 "The mark alone, centered, at small sizes — favicon, avatar, seal.")
        + '<div class="lgrow">'
        f'<div class="badge" style="background:{p.ink};color:{p.page}">{mark}</div>'
        f'<div class="badge ring" style="background:{p.page};color:{p.ink}">{mark}</div>'
        f'<div class="badge" style="background:{p.accent};color:{p.page}">{mark}</div>'
        "</div>"
        '<div class="lgl3"><span>Favicon / app icon</span><span>Social avatar</span>'
        "<span>Packaging seal</span></div>",
    )

    # ── color & type ─────────────────────────────────────────────────────
    book.add("Color & Type", "divider", _divider_body(mark, "Color & Type",
             "warm foundations, a confident accent, two scripts"), "dark divider")
    book.add(
        "Color & Type",
        "Brand Color Palette",
        _chapter("Color", "The identity colors",
                 "Derived from the seeds and contrast-checked. "
                 "This is the whole palette — nothing else ships.")
        + '<div class="palcards">'
        + _palette_card("Primary", "Paper", p.page, p.ink, outline=True)
        + _palette_card("Secondary", "Ink", p.ink, p.page)
        + _palette_card("Accent", "Accent", p.accent, p.page)
        + _palette_card("Detail", "Brass", p.brass, p.page)
        + "</div>",
    )
    book.add(
        "Color & Type",
        "Color Usage",
        _chapter("Color", "60 / 30 / 10",
                 "Paper dominates, ink carries the words, the accent is spent rarely "
                 "— that restraint is what reads as premium.")
        + '<div class="ratio">'
        f'<div style="flex:6;background:{p.page};color:{p.ink};'
        f'border:1px solid {p.line}"><span>60%</span></div>'
        f'<div style="flex:3;background:{p.ink};color:{p.page}"><span>30%</span></div>'
        f'<div style="flex:1;background:{p.accent};color:{p.page}"><span>10%</span></div>'
        "</div>"
        '<div class="ratiolabels"><div><b>Paper</b><br>backgrounds, negative space</div>'
        "<div><b>Ink</b><br>typography, marks, lines</div>"
        "<div><b>Accent</b><br>actions, emphasis, rare moments</div></div>",
    )
    book.add(
        "Color & Type",
        "Tints & Shades",
        _chapter("Color", "Extended palette",
                 "Use extended tones only when hierarchy or production requires them. "
                 "Recognition stays anchored in the master colors.")
        + _tint_row("Paper", p.page, p.ink)
        + _tint_row("Ink", p.ink, p.page)
        + _tint_row("Accent", p.accent, p.page),
    )
    ethiopic_sample = "ጥበብ፣ ባህል እና ተስፋ — ሰላም።"
    book.add(
        "Color & Type",
        "Typography",
        _chapter("Type", f"The {f.name} pairing",
                 f"Display, body, and label roles on a {f.scale} modular scale. "
                 "Hierarchy comes from difference, never from shouting.")
        + f'<p class="spec-d" style="font-family:{f.display}">'
        "Aa — The quick brown fox jumps the lazy dog</p>"
        + f'<p class="spec-b" style="font-family:{f.body}">'
        "Body text carries the argument. It stays readable at length "
        "and holds its line height without tricks.</p>"
        + f'<p class="spec-l" style="font-family:{f.label}">'
        "LABELS · CAPTIONS · RUNNING HEADS</p>"
        + f'<div class="amh"><p class="sublabel">Amharic typography</p>'
        f'<p class="spec-e">{ethiopic_sample}</p>'
        '<p class="note">Ethiopic sets in the Ge&rsquo;ez-capable stack — one family, '
        "used consistently. Both scripts are first-class.</p></div>",
    )
    commandments_do = "".join(
        f"<li>{_esc(d)}</li>"
        for d in (
            "Generous spacing, short paragraphs",
            "Display face for headlines only — concise and meaningful",
            "Body face for information and length",
            "Uppercase tracking for small labels",
        )
    )
    commandments_dont = "".join(
        f"<li>{_esc(d)}</li>"
        for d in (
            "No third typeface in a layout",
            "No long paragraphs in the display face",
            "No distorted, outlined, or shadowed type",
            "No cramped tracking or line spacing",
        )
    )
    book.add(
        "Color & Type",
        "Type Commandments",
        _chapter("Type", "Type commandments")
        + f'<div class="cols"><div><h3>Do</h3><ul>{commandments_do}</ul></div>'
        f'<div><h3>Don&rsquo;t</h3><ul class="never">{commandments_dont}</ul></div></div>',
    )

    # ── visual identity ──────────────────────────────────────────────────
    book.add("Visual Identity", "divider", _divider_body(mark, "Visual Identity",
             "pattern, imagery and the system applied"), "dark divider")
    fam = family_for(company)
    book.add(
        "Visual Identity",
        "Pattern System",
        _chapter("Pattern", f"The {everyday} border pattern",
                 f"A generative geometric band — the '{fam}' family, seeded by the "
                 "company's own name, drawn in the brand's colors. A cultural "
                 "signature that never competes with the logo.")
        + f'<div class="bandshow" style="background-image:url({band_ink})"></div>'
        + '<div class="patuse">'
        f'<div class="patcell" style="border:1px solid {p.line}">'
        f'<div class="bandmini" style="background-image:url({band_ink})"></div>'
        "<p><b>Border</b> — lower edge of pages, packaging, and banners.</p></div>"
        f'<div class="patcell" style="background:{p.ink}">'
        f'<div class="bandmini" style="background-image:url('
        + pattern_data_uri(p.page, seed=company, width=PAGE_W, height=64, opacity=0.2)
        + ')"></div>'
        f'<p style="color:{p.page}"><b>Tonal texture</b> — 10–25% opacity '
        "on large fields.</p></div>"
        f'<div class="patcell" style="border:1px solid {p.line}">'
        f'<div class="bandmini zoom" style="background-image:url({band_ink})"></div>'
        "<p><b>Cropped detail</b> — enlarged for social and interiors.</p></div>"
        "</div>",
    )
    if ident.imagery_essence or ident.imagery_rules:
        rules = "".join(f"<li>{_esc(r)}</li>" for r in ident.imagery_rules)
        book.add(
            "Visual Identity",
            "Imagery",
            _chapter("Imagery", "Visual essence",
                     "The brief every photographer and art director works from.")
            + f'<p class="serif-big">{_esc(ident.imagery_essence)}</p>'
            + (f'<ul class="imgrules">{rules}</ul>' if rules else ""),
        )

    # ── applications ─────────────────────────────────────────────────────
    letterhead = (
        f'<div class="app letterhead" style="background:{p.page};color:{p.ink}">'
        f'<div class="lh-top">{mark}<span style="color:{p.muted}">{_esc(everyday)}</span></div>'
        f'<div class="lh-rule" style="background:{p.accent}"></div>'
        f'<div class="lh-line" style="background:{p.line}"></div>'
        f'<div class="lh-line" style="background:{p.line};width:82%"></div>'
        f'<div class="lh-line" style="background:{p.line};width:64%"></div>'
        f'<div class="lh-band" style="background-image:url('
        + pattern_data_uri(p.brass, seed=company, width=600, height=64)
        + ')"></div></div>'
    )
    card = (
        f'<div class="app card" style="background:{p.ink};color:{p.page}">'
        f'{mark}<p class="cd-name">{_esc(everyday)}</p>'
        f'<p class="cd-sub" style="color:{p.brass}">{_esc(tagline)}</p></div>'
    )
    emailsig = (
        f'<div class="app esig" style="background:{p.page};color:{p.ink};'
        f'border-left:3px solid {p.accent}">'
        f'<p class="es-n">Amara Bekele</p>'
        f'<p class="es-r" style="color:{p.muted}">Founder · {_esc(everyday)}</p>'
        f'<p class="es-c" style="color:{p.accent}">hello@example.com</p></div>'
    )
    book.add(
        "Visual Identity",
        "Brand Applications",
        _chapter("Applications", "The system, applied",
                 "These are not pictures — they are the live templates "
                 "every future document renders on.")
        + f'<div class="apps">{letterhead}{card}{emailsig}</div>'
        + '<div class="applabels"><span>Letterhead</span>'
        "<span>Business card</span><span>Email signature</span></div>",
    )

    # ── close ────────────────────────────────────────────────────────────
    book.add(
        "",
        "Consistency",
        f'<div class="cover close">{mark}'
        f'<p class="kick">{_esc(company)} Brand Guidelines</p>'
        "<h1>Consistency makes<br>the brand memorable.</h1>"
        f'<p class="cfoot">&copy; {YEAR} {_esc(everyday)}. Generated and enforced '
        "by the same engine — the book documents the system; the system obeys the book."
        "</p>"
        f'<div class="coverband" style="background-image:url({band})"></div></div>',
        "dark",
    )

    # ── table of contents (built now that chapters are known) ────────────
    toc_sections: dict[str, list[tuple[int, str]]] = {}
    for index, (section, title, _) in enumerate(book.pages):
        if not section or title == "divider":
            continue
        # +2: cover is 001 and the TOC itself will sit at 002.
        toc_sections.setdefault(section, []).append((index + 2, title))
    toc_cols = "".join(
        f'<div class="toccol"><p class="tocsec">{_esc(section)}</p>'
        + "".join(
            f'<p class="tocrow"><span class="tocnum">{num:03d}</span> {_esc(title)}</p>'
            for num, title in entries
        )
        + "</div>"
        for section, entries in toc_sections.items()
    )
    toc_page = (
        '<section class="pg"><div class="chap"><p class="kick">Table of contents</p>'
        "<h2>What&rsquo;s inside</h2></div>"
        f'<div class="toc">{toc_cols}</div></section>'
    )
    pages_html = [page for _, _, page in book.pages]
    pages_html.insert(1, toc_page)

    css = _book_css(theme)
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{_esc(company)} — Brand Guidelines</title>"
        f"<style>{css}</style></head><body>"
        + "".join(pages_html)
        + "</body></html>"
    )


def _divider_body(mark: str, title: str, sub: str) -> str:
    return (
        f'<div class="divwrap">{mark}<h2 class="divtitle">{_esc(title)}</h2>'
        f'<p class="divsub">{_esc(sub)}</p></div>'
    )


def _palette_card(role: str, name: str, color: str, ink: str, outline: bool = False) -> str:
    border = "border:1px solid rgba(0,0,0,.12);" if outline else ""
    return (
        f'<div class="palcard" style="background:{color};color:{ink};{border}">'
        f'<p class="palrole">{_esc(role)}</p>'
        f'<p class="palname">{_esc(name)}</p>'
        f'<p class="palvals">HEX {color.upper()}<br>RGB {_rgb(color)}<br>'
        f"CMYK {_cmyk(color)}</p></div>"
    )


def _tint_row(label: str, base: str, ink: str) -> str:
    shades = [darken(base, 0.25), base, lighten(base, 0.25)]
    cells = "".join(
        f'<div class="tint" style="background:{c};border:1px solid rgba(0,0,0,.08)">'
        f'<span style="color:{ink}">{c.upper()}</span></div>'
        for c in shades
    )
    return (
        f'<div class="tintrow"><p class="tintlabel">{_esc(label)}</p>'
        f'<div class="tints">{cells}</div></div>'
    )


def _book_css(theme: Theme) -> str:
    p = theme.light
    f = theme.fonts
    return f"""
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{background:#26282b}}
.pg{{width:{PAGE_W}px;height:{PAGE_H}px;margin:0 auto;background:{p.page};color:{p.ink};
  font-family:{f.body};position:relative;overflow:hidden;page-break-after:always;
  padding:64px 72px 56px}}
.pg.dark{{background:{p.ink};color:{p.page}}}
.pg::after{{content:"";position:absolute;left:72px;right:72px;bottom:34px;height:1px;
  background:currentColor;opacity:.18}}
.pg.divider::after{{display:none}}
.kick{{font-family:{f.label};font-size:12px;letter-spacing:.14em;text-transform:uppercase;
  color:{p.accent};font-weight:600}}
.pg.dark .kick{{color:{p.brass}}}
.chap h2{{font-family:{f.display};font-size:42px;font-weight:600;
  letter-spacing:-.01em;margin-top:10px;line-height:1.08}}
.lead{{max-width:52ch;margin-top:14px;font-size:16px;line-height:1.65;opacity:.75}}
.sublabel{{font-family:{f.label};font-size:11px;letter-spacing:.13em;text-transform:uppercase;
  font-weight:700;opacity:.6;margin-top:26px}}
.sublabel.inv{{opacity:.8}}
.cols{{display:grid;grid-template-columns:1fr 1fr;gap:52px;margin-top:36px}}
.cols.mini{{gap:28px;margin-top:28px}}
.cols h3{{font-family:{f.label};font-size:12px;letter-spacing:.12em;
  text-transform:uppercase;opacity:.6;margin-bottom:14px}}
.cols ul{{list-style:none;display:grid;gap:9px;font-size:14.5px;line-height:1.55}}
.cols li{{padding-left:16px;position:relative}}
.cols li::before{{content:"";position:absolute;left:0;top:.6em;width:6px;height:6px;
  background:{p.accent};transform:rotate(45deg)}}
.pg.dark .cols li::before{{background:{p.brass}}}
ul.never li::before{{background:#c0392b!important;transform:none;border-radius:50%}}
.big{{font-family:{f.display};font-size:34px;font-weight:600;color:{p.accent}}}
.note{{margin-top:16px;font-size:12.5px;opacity:.55;max-width:46ch;line-height:1.6}}
/* cover + dividers */
.cover{{height:100%;display:flex;flex-direction:column;justify-content:center}}
.cover h1{{font-family:{f.display};font-size:60px;font-weight:600;
  letter-spacing:-.015em;line-height:1.06;margin-top:26px}}
.csub{{margin-top:16px;font-size:18px;opacity:.7}}
.cfoot{{position:absolute;bottom:64px;left:72px;font-size:12px;opacity:.55;max-width:60ch}}
.coverband{{position:absolute;left:0;right:0;bottom:0;height:40px;background-repeat:repeat-x;
  opacity:.5}}
.mark{{height:52px;width:auto;max-width:220px;object-fit:contain;align-self:flex-start}}
.markdot{{width:26px;height:26px;background:{p.accent};transform:rotate(45deg);
  display:inline-block}}
.pg.dark .markdot{{background:{p.brass}}}
.divwrap{{height:100%;display:flex;flex-direction:column;align-items:center;
  justify-content:center;text-align:center}}
.divwrap .mark{{align-self:center}}
.divtitle{{font-family:{f.display};font-size:52px;font-weight:600;margin-top:28px}}
.divsub{{font-family:{f.label};font-size:12px;letter-spacing:.22em;text-transform:uppercase;
  margin-top:14px;opacity:.65}}
/* toc */
.toc{{display:grid;grid-template-columns:repeat(3,1fr);gap:44px 56px;margin-top:44px}}
.tocsec{{font-family:{f.label};font-size:12px;letter-spacing:.12em;text-transform:uppercase;
  font-weight:700;color:{p.accent};border-bottom:1px solid {p.line};padding-bottom:8px}}
.tocrow{{margin-top:12px;font-size:14px}}
.tocnum{{font-family:{f.label};font-size:11px;opacity:.5;margin-right:6px}}
/* who we are */
.chips{{display:flex;flex-wrap:wrap;gap:10px;margin-top:14px;max-width:360px}}
.chip{{border:1px solid {p.line};padding:9px 18px;font-size:13px;border-radius:6px}}
.chip.solid{{background:{p.ink};color:{p.page};border-color:{p.ink}}}
.archpanel{{background:{p.ink};color:{p.page};padding:40px 36px;display:flex;
  flex-direction:column;align-items:center;text-align:center;gap:12px}}
.archpanel .mark{{align-self:center;height:44px}}
.archname{{font-family:{f.display};font-size:30px;font-weight:600}}
.archrole{{font-family:{f.label};font-size:10px;letter-spacing:.18em;text-transform:uppercase;
  opacity:.6}}
.archline{{font-size:14.5px;line-height:1.6;opacity:.85;max-width:34ch}}
.archrow{{display:flex;gap:44px;margin-top:10px}}
.arch .num{{font-family:{f.display};font-size:40px;font-weight:300;color:{p.brass};
  line-height:1}}
.arch .an{{margin-top:4px;font-size:13px;color:{p.brass};opacity:.9}}
.editorial{{margin-top:56px}}
.serif-big{{font-family:{f.display};font-size:27px;line-height:1.45;margin-top:14px;
  max-width:44ch}}
.leftline{{border-left:1px solid {p.line};padding-left:52px}}
.missionline{{max-width:56ch}}
.valhead{{margin-top:40px}}
.vals{{display:grid;grid-template-columns:1fr 1fr;gap:22px 56px;margin-top:16px}}
.valname{{font-family:{f.label};font-size:12px;letter-spacing:.1em;text-transform:uppercase;
  font-weight:700}}
.valline{{font-size:13.5px;line-height:1.55;opacity:.7;margin-top:3px}}
.essence{{font-family:{f.display};font-size:40px;line-height:1.2;margin-top:18px;
  max-width:18ch}}
.desclabel{{margin-top:48px}}
.desc{{font-size:16px;margin-top:8px;opacity:.85}}
/* voice */
.voicecols{{grid-template-columns:1.25fr 1fr}}
.tone{{display:grid;grid-template-columns:120px 1fr;gap:16px;padding:12px 0;
  border-bottom:1px solid {p.line}}}
.tonename{{font-family:{f.label};font-size:12px;letter-spacing:.1em;text-transform:uppercase;
  font-weight:700;color:{p.accent}}}
.tonerule{{font-size:14px;line-height:1.55;opacity:.8}}
.saypanel{{background:{p.accent};color:{p.page};padding:36px 32px;align-self:start}}
.sayline{{font-family:{f.display};font-size:24px;line-height:1.4;margin-top:12px}}
.avoidhead{{margin-top:34px}}
.avoidline{{font-size:13.5px;line-height:1.6;margin-top:10px;opacity:.9}}
/* logo pages */
.lgrow{{display:grid;grid-template-columns:repeat(3,1fr);gap:22px;margin-top:44px}}
.lg{{aspect-ratio:1.35;display:flex;align-items:center;justify-content:center;
  position:relative;border:1px solid rgba(0,0,0,.08)}}
.lg .mark,.badge .mark{{align-self:center;height:56px}}
.lg .markdot,.badge .markdot{{width:30px;height:30px;background:currentColor}}
.lgl{{position:absolute;bottom:10px;left:0;right:0;text-align:center;
  font-family:{f.label};font-size:10px;letter-spacing:.14em;text-transform:uppercase;
  opacity:.6}}
.lgl3{{display:grid;grid-template-columns:repeat(3,1fr);gap:22px;margin-top:10px;
  text-align:center;font-family:{f.label};font-size:10px;letter-spacing:.12em;
  text-transform:uppercase;opacity:.55}}
.badge{{aspect-ratio:1;border-radius:50%;display:flex;align-items:center;
  justify-content:center;width:72%;margin:0 auto}}
.badge.ring{{border:1px solid {p.line}}}
.logostage{{display:flex;flex-direction:column;align-items:flex-start;gap:8px}}
.clearbox{{padding:64px;border:1px dashed {p.muted};display:inline-flex}}
.sizes{{border-collapse:collapse;font-size:13.5px;margin-top:6px}}
.sizes td{{border-bottom:1px solid {p.line};padding:10px 26px 10px 0}}
.donts{{display:grid;grid-template-columns:repeat(3,1fr);gap:18px;margin-top:44px}}
.dont{{border:1px solid {p.line};padding:20px;font-size:13.5px;line-height:1.5}}
.dont .x{{color:#c0392b;font-size:18px;font-weight:700;display:block;margin-bottom:8px}}
/* color pages */
.palcards{{display:grid;grid-template-columns:repeat(4,1fr);gap:18px;margin-top:40px}}
.palcard{{height:300px;padding:20px;display:flex;flex-direction:column}}
.palrole{{font-family:{f.label};font-size:10px;letter-spacing:.16em;text-transform:uppercase;
  font-weight:700;opacity:.7}}
.palname{{font-family:{f.display};font-size:26px;font-weight:600;margin-top:auto}}
.palvals{{font-size:11.5px;line-height:1.7;opacity:.85;margin-top:8px}}
.ratio{{display:flex;height:120px;margin-top:44px}}
.ratio div{{display:flex;align-items:center;justify-content:center;font-weight:700;
  font-size:18px}}
.ratiolabels{{display:grid;grid-template-columns:6fr 3fr 1.4fr;gap:12px;margin-top:12px;
  font-size:12px;line-height:1.5;opacity:.7}}
.tintrow{{display:grid;grid-template-columns:110px 1fr;gap:24px;align-items:center;
  margin-top:26px}}
.tintlabel{{font-family:{f.label};font-size:11px;letter-spacing:.12em;
  text-transform:uppercase;font-weight:700;opacity:.6}}
.tints{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}}
.tint{{height:78px;position:relative}}
.tint span{{position:absolute;left:10px;bottom:8px;font-size:10.5px;opacity:.85}}
/* typography */
.spec-d{{font-size:42px;font-weight:600;margin-top:40px;letter-spacing:-.01em}}
.spec-b{{font-size:16.5px;line-height:1.7;max-width:62ch;margin-top:16px;opacity:.8}}
.spec-l{{font-family:{f.label};font-size:12px;letter-spacing:.16em;margin-top:16px;
  opacity:.6}}
.amh{{border-top:1px solid {p.line};margin-top:30px;padding-top:6px}}
.spec-e{{font-size:28px;margin-top:14px;
  font-family:"Noto Sans Ethiopic","Abyssinica SIL",Ebrima,Nyala,sans-serif}}
/* pattern & imagery */
.bandshow{{height:64px;margin-top:44px;background-repeat:repeat-x}}
.patuse{{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;margin-top:28px}}
.patcell{{padding:16px}}
.patcell p{{font-size:12px;line-height:1.5;margin-top:12px;opacity:.75}}
.bandmini{{height:48px;background-repeat:repeat-x;background-size:auto 48px}}
.bandmini.zoom{{background-size:auto 96px;height:72px}}
.imgrules{{list-style:none;display:grid;gap:11px;margin-top:30px;max-width:64ch;
  font-size:14.5px;line-height:1.6}}
.imgrules li{{padding-left:16px;position:relative}}
.imgrules li::before{{content:"";position:absolute;left:0;top:.62em;width:6px;height:6px;
  background:{p.accent};transform:rotate(45deg)}}
/* applications */
.apps{{display:grid;grid-template-columns:1.2fr 1fr 1fr;gap:22px;margin-top:40px;
  align-items:start}}
.app{{border:1px solid rgba(0,0,0,.12);box-shadow:0 18px 44px rgba(0,0,0,.12)}}
.letterhead{{aspect-ratio:210/260;padding:22px;position:relative;overflow:hidden}}
.lh-top{{display:flex;justify-content:space-between;align-items:center;font-size:10px}}
.lh-top .mark{{height:22px}}
.lh-top .markdot{{width:12px;height:12px}}
.lh-rule{{height:2px;width:44px;margin:14px 0 18px}}
.lh-line{{height:6px;border-radius:99px;margin-top:9px;width:94%}}
.lh-band{{position:absolute;left:0;right:0;bottom:0;height:26px;background-repeat:repeat-x;
  background-size:auto 26px;opacity:.8}}
.card{{aspect-ratio:1.75;padding:18px;display:flex;flex-direction:column;
  justify-content:flex-end;gap:2px}}
.card .mark{{height:18px;align-self:flex-start;margin-bottom:auto}}
.card .markdot{{width:11px;height:11px;align-self:flex-start;margin-bottom:auto}}
.cd-name{{font-family:{f.display};font-size:16px;font-weight:600}}
.cd-sub{{font-size:9px}}
.esig{{padding:16px 18px;font-size:11px;line-height:1.5}}
.es-n{{font-weight:700;font-size:13px}}
.applabels{{display:grid;grid-template-columns:1.2fr 1fr 1fr;gap:22px;margin-top:10px;
  font-family:{f.label};font-size:10px;letter-spacing:.12em;text-transform:uppercase;
  opacity:.55}}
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
