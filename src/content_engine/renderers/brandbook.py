"""The brand book — one master document, customized per company.

The book is the experience: a master page map (Digaf/ArtEthio class)
exists in full from day one. Pages whose chapters hold content render
for real; the rest render as designed GHOST pages that state their
purpose — the unfinished document is the completeness meter. The studio
canvas shows the wall of pages; the PDF download contains only the
filled pages; touchpoints (stationery, social kit, banners, decks)
derive from the same system the book documents.

Deterministic by design: the LLM writes the identity upstream — this
module only draws what the system already holds.
"""

from __future__ import annotations

import html as html_mod
from collections.abc import Callable
from dataclasses import dataclass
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


@dataclass
class _Ctx:
    company: str
    tagline: str
    ident: BrandIdentity
    theme: Theme
    mark: str
    has_logo: bool
    band: str
    band_ink: str
    everyday: str

    @property
    def p(self):  # noqa: ANN201 — palette shorthand
        return self.theme.light

    @property
    def f(self):  # noqa: ANN201 — fonts shorthand
        return self.theme.fonts


def _make_ctx(
    company: str,
    tagline: str,
    identity: BrandIdentity | None,
    theme: Theme,
    logo: str,
) -> _Ctx:
    ident = identity or BrandIdentity()
    has_logo = logo.startswith("data:image/")
    mark = (
        f'<img class="mark" src="{html_mod.escape(logo, quote=True)}" alt="">'
        if has_logo
        else '<span class="markdot"></span>'
    )
    return _Ctx(
        company=company,
        tagline=ident.tagline or tagline,
        ident=ident,
        theme=theme,
        mark=mark,
        has_logo=has_logo,
        band=pattern_data_uri(theme.light.brass, seed=company, width=PAGE_W, height=64),
        band_ink=pattern_data_uri(theme.light.ink, seed=company, width=PAGE_W, height=64),
        everyday=ident.everyday_name or company,
    )


def _chapter(kicker: str, title: str, lead: str = "") -> str:
    lead_html = f'<p class="lead">{_esc(lead)}</p>' if lead else ""
    return (
        f'<div class="chap"><p class="kick">{_esc(kicker)}</p>'
        f"<h2>{_esc(title)}</h2>{lead_html}</div>"
    )


# ── page bodies ─────────────────────────────────────────────────────────


def _pg_cover(c: _Ctx) -> str:
    sub = f'<p class="csub">{_esc(c.tagline)}</p>' if c.tagline else ""
    return (
        f'<div class="cover">{c.mark}'
        f"<h1>{_esc(c.company)}<br>Brand Guidelines</h1>{sub}"
        f'<p class="cfoot">{_esc(c.company)} · Brand Guidelines · {YEAR}</p>'
        f'<div class="coverband" style="background-image:url({c.band})"></div></div>'
    )


def _pg_about(c: _Ctx) -> str:
    i = c.ident
    chips = "".join(
        f'<span class="chip {"solid" if n % 2 == 0 else ""}">{_esc(t)}</span>'
        for n, t in enumerate(i.personality)
    )
    mix = "".join(
        f'<div class="arch"><p class="num">{int(v)}%</p><p class="an">{_esc(k.title())}</p></div>'
        for k, v in i.archetypes.items()
    )
    panel = (
        '<div class="archpanel">'
        f'<h3 class="archname">{_esc(i.archetype_name or "—")}</h3>'
        f"{c.mark}"
        f'<p class="archrole">Primary archetype</p>'
        f'<p class="archline">{_esc(i.archetype_meaning)}</p>'
        + (f'<div class="archrow">{mix}</div>' if mix else "")
        + "</div>"
    )
    lead = (
        f'<p class="lead">{_esc(i.descriptor or c.tagline)}</p>'
        if (i.descriptor or c.tagline)
        else ""
    )
    chips_html = (
        f'<p class="sublabel">Our personality</p><div class="chips">{chips}</div>' if chips else ""
    )
    return (
        _chapter("Who we are", f"About {c.everyday}")
        + f'<div class="cols"><div>{lead}{chips_html}</div>{panel}</div>'
    )


def _pg_vision(c: _Ctx) -> str:
    i = c.ident
    return (
        '<div class="cols editorial">'
        f'<div><p class="sublabel">Our vision</p>'
        f'<p class="serif-big">{_esc(i.vision)}</p></div>'
        f'<div class="leftline"><p class="sublabel">Our purpose</p>'
        f'<p class="serif-big">{_esc(i.purpose)}</p></div></div>'
    )


def _pg_mission(c: _Ctx) -> str:
    i = c.ident
    values = "".join(
        f'<div class="val"><p class="valname">{_esc(v.name)}</p>'
        f'<p class="valline">{_esc(v.line)}</p></div>'
        for v in i.values
    )
    values_html = (
        f'<p class="sublabel valhead">Our values</p><div class="vals">{values}</div>'
        if values
        else ""
    )
    return (
        '<p class="sublabel">Our mission</p>'
        f'<p class="serif-big missionline">{_esc(i.mission)}</p>' + values_html
    )


def _pg_essence(c: _Ctx) -> str:
    i = c.ident
    desc = (
        f'<p class="sublabel desclabel">Brand descriptor</p>'
        f'<p class="desc">{_esc(i.descriptor)}</p>'
        if i.descriptor
        else ""
    )
    note = f'<p class="note">{_esc(i.tagline_note)}</p>' if i.tagline_note else ""
    return (
        '<div class="cols">'
        f'<div><p class="kick">Brand essence</p>'
        f'<p class="essence">{_esc(i.essence)}</p>{desc}</div>'
        f'<div><p class="kick">Recommended tagline</p>'
        f'<p class="essence">{_esc(c.tagline)}</p>{note}</div></div>'
    )


def _pg_tenet(c: _Ctx, index: int) -> str:
    tenet = c.ident.tenets[index]
    verbal = "".join(f"<li>{_esc(t)}</li>" for t in tenet.verbal_tips)
    visual = "".join(f"<li>{_esc(t)}</li>" for t in tenet.visual_tips)
    return (
        f'<div class="chap"><p class="kick">Personality</p>'
        f"<h2>:{_esc(tenet.name)}</h2>"
        f'<p class="lead">{_esc(tenet.line)}</p></div>'
        f'<div class="cols"><div><h3>Verbal</h3><ul>{verbal}</ul></div>'
        f"<div><h3>Visual</h3><ul>{visual}</ul></div></div>"
    )


def _pg_voice(c: _Ctx) -> str:
    i = c.ident
    tones = "".join(
        f'<div class="tone"><p class="tonename">{_esc(t.name)}</p>'
        f'<p class="tonerule">{_esc(t.rule)}</p></div>'
        for t in i.voice_tones
    )
    do_html = "".join(f"<li>{_esc(v)}</li>" for v in i.voice_do)
    dont_html = "".join(f"<li>{_esc(v)}</li>" for v in i.voice_dont)
    dodont = (
        f'<div class="cols mini"><div><h3>Do</h3><ul>{do_html}</ul></div>'
        f'<div><h3>Don&rsquo;t</h3><ul class="never">{dont_html}</ul></div></div>'
        if (do_html or dont_html)
        else ""
    )
    say = (
        f'<div class="saypanel"><p class="sublabel inv">Say</p>'
        f'<p class="sayline">&ldquo;{_esc(i.say_example)}&rdquo;</p>'
        f'<p class="sublabel inv avoidhead">Avoid</p>'
        f'<p class="avoidline">{_esc(i.avoid_note)}</p></div>'
        if (i.say_example or i.avoid_note)
        else ""
    )
    return (
        _chapter("Our voice", f"How {c.everyday} sounds")
        + f'<div class="cols voicecols"><div class="tones">{tones}{dodont}</div>{say}</div>'
    )


def _pg_name(c: _Ctx) -> str:
    nevers = "".join(f"<li>{_esc(n)}</li>" for n in c.ident.never_names)
    return (
        _chapter("Company name", "How the name is written")
        + f'<div class="cols"><div><h3>Everyday name</h3>'
        f'<p class="big">{_esc(c.everyday)}</p>'
        f'<p class="note">Marketing, signatures, social, signage — everywhere.</p></div>'
        f"<div><h3>Never</h3>"
        f'<ul class="never">{nevers or "<li>No variants recorded.</li>"}</ul>'
        f'<p class="note">&copy; {YEAR} {_esc(c.everyday)}. All rights reserved.</p>'
        "</div></div>"
    )


def _pg_logo_backgrounds(c: _Ctx) -> str:
    p = c.p
    grounds = (
        f'<div class="lg" style="background:{p.page};color:{p.ink}">{c.mark}'
        f'<p class="lgl">On paper</p></div>'
        f'<div class="lg" style="background:{p.ink};color:{p.page}">{c.mark}'
        f'<p class="lgl">Reverse</p></div>'
        f'<div class="lg" style="background:{p.accent};color:{p.page}">{c.mark}'
        f'<p class="lgl">On accent</p></div>'
    )
    return (
        _chapter(
            "Logo",
            "Approved backgrounds",
            "The mark lives on the brand's own grounds — never on noise.",
        )
        + f'<div class="lgrow">{grounds}</div>'
        + '<p class="note">On photography: place the mark in a quiet area, '
        "or on a subtle solid panel when the background is busy.</p>"
    )


def _pg_logo_clearspace(c: _Ctx) -> str:
    return (
        _chapter(
            "Logo",
            "Clear space and minimum size",
            "Clear space equal to the height of the mark on every side. Nothing enters that space.",
        )
        + f'<div class="cols"><div class="logostage">'
        f'<div class="clearbox">{c.mark}</div></div>'
        '<div><h3>Minimum sizes</h3><table class="sizes">'
        "<tr><td>Mark</td><td>print 8 mm</td><td>digital 24 px</td></tr>"
        "<tr><td>With wordmark</td><td>print 30 mm</td><td>digital 120 px</td></tr>"
        "</table>"
        '<p class="note">Never recolor, skew, outline, or rebuild the mark.</p></div></div>'
    )


def _pg_logo_rules(c: _Ctx) -> str:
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
    return _chapter("Logo", "Never do this") + f'<div class="donts">{donts}</div>'


def _pg_logo_badges(c: _Ctx) -> str:
    p = c.p
    return (
        _chapter(
            "Logo",
            "Compact brand assets",
            "The mark alone, centered, at small sizes — favicon, avatar, seal.",
        )
        + '<div class="lgrow">'
        f'<div class="badge" style="background:{p.ink};color:{p.page}">{c.mark}</div>'
        f'<div class="badge ring" style="background:{p.page};color:{p.ink}">{c.mark}</div>'
        f'<div class="badge" style="background:{p.accent};color:{p.page}">{c.mark}</div>'
        "</div>"
        '<div class="lgl3"><span>Favicon / app icon</span><span>Social avatar</span>'
        "<span>Packaging seal</span></div>"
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


def _pg_palette(c: _Ctx) -> str:
    p = c.p
    return (
        _chapter(
            "Color",
            "The identity colors",
            "Derived from the seeds and contrast-checked. "
            "This is the whole palette — nothing else ships.",
        )
        + '<div class="palcards">'
        + _palette_card("Primary", "Paper", p.page, p.ink, outline=True)
        + _palette_card("Secondary", "Ink", p.ink, p.page)
        + _palette_card("Accent", "Accent", p.accent, p.page)
        + _palette_card("Detail", "Brass", p.brass, p.page)
        + "</div>"
    )


def _pg_color_usage(c: _Ctx) -> str:
    p = c.p
    return (
        _chapter(
            "Color",
            "60 / 30 / 10",
            "Paper dominates, ink carries the words, the accent is spent rarely "
            "— that restraint is what reads as premium.",
        )
        + '<div class="ratio">'
        f'<div style="flex:6;background:{p.page};color:{p.ink};'
        f'border:1px solid {p.line}"><span>60%</span></div>'
        f'<div style="flex:3;background:{p.ink};color:{p.page}"><span>30%</span></div>'
        f'<div style="flex:1;background:{p.accent};color:{p.page}"><span>10%</span></div>'
        "</div>"
        '<div class="ratiolabels"><div><b>Paper</b><br>backgrounds, negative space</div>'
        "<div><b>Ink</b><br>typography, marks, lines</div>"
        "<div><b>Accent</b><br>actions, emphasis, rare moments</div></div>"
    )


def _tint_row(label: str, base: str, ink: str) -> str:
    shades = [darken(base, 0.25), base, lighten(base, 0.25)]
    cells = "".join(
        f'<div class="tint" style="background:{s};border:1px solid rgba(0,0,0,.08)">'
        f'<span style="color:{ink}">{s.upper()}</span></div>'
        for s in shades
    )
    return (
        f'<div class="tintrow"><p class="tintlabel">{_esc(label)}</p>'
        f'<div class="tints">{cells}</div></div>'
    )


def _pg_tints(c: _Ctx) -> str:
    p = c.p
    return (
        _chapter(
            "Color",
            "Extended palette",
            "Use extended tones only when hierarchy or production requires them. "
            "Recognition stays anchored in the master colors.",
        )
        + _tint_row("Paper", p.page, p.ink)
        + _tint_row("Ink", p.ink, p.page)
        + _tint_row("Accent", p.accent, p.page)
    )


def _pg_typography(c: _Ctx) -> str:
    f = c.f
    sample = "ጥበብ፣ ባህል እና ተስፋ — ሰላም።"
    return (
        _chapter(
            "Type",
            f"The {f.name} pairing",
            f"Display, body, and label roles on a {f.scale} modular scale. "
            "Hierarchy comes from difference, never from shouting.",
        )
        + f'<p class="spec-d" style="font-family:{f.display}">'
        "Aa — The quick brown fox jumps the lazy dog</p>"
        + f'<p class="spec-b" style="font-family:{f.body}">'
        "Body text carries the argument. It stays readable at length "
        "and holds its line height without tricks.</p>"
        + f'<p class="spec-l" style="font-family:{f.label}">'
        "LABELS · CAPTIONS · RUNNING HEADS</p>"
        + f'<div class="amh"><p class="sublabel">Amharic typography</p>'
        f'<p class="spec-e">{sample}</p>'
        '<p class="note">Ethiopic sets in the Ge&rsquo;ez-capable stack — one family, '
        "used consistently. Both scripts are first-class.</p></div>"
    )


def _pg_commandments(c: _Ctx) -> str:
    do = "".join(
        f"<li>{_esc(d)}</li>"
        for d in (
            "Generous spacing, short paragraphs",
            "Display face for headlines only — concise and meaningful",
            "Body face for information and length",
            "Uppercase tracking for small labels",
        )
    )
    dont = "".join(
        f"<li>{_esc(d)}</li>"
        for d in (
            "No third typeface in a layout",
            "No long paragraphs in the display face",
            "No distorted, outlined, or shadowed type",
            "No cramped tracking or line spacing",
        )
    )
    return (
        _chapter("Type", "Type commandments")
        + f'<div class="cols"><div><h3>Do</h3><ul>{do}</ul></div>'
        f'<div><h3>Don&rsquo;t</h3><ul class="never">{dont}</ul></div></div>'
    )


def _pg_pattern(c: _Ctx) -> str:
    p = c.p
    fam = family_for(c.company)
    tonal = pattern_data_uri(p.page, seed=c.company, width=PAGE_W, height=64, opacity=0.2)
    return (
        _chapter(
            "Pattern",
            f"The {c.everyday} border pattern",
            f"A generative geometric band — the '{fam}' family, seeded by the "
            "company's own name, drawn in the brand's colors. A cultural "
            "signature that never competes with the logo.",
        )
        + f'<div class="bandshow" style="background-image:url({c.band_ink})"></div>'
        + '<div class="patuse">'
        f'<div class="patcell" style="border:1px solid {p.line}">'
        f'<div class="bandmini" style="background-image:url({c.band_ink})"></div>'
        "<p><b>Border</b> — lower edge of pages, packaging, and banners.</p></div>"
        f'<div class="patcell" style="background:{p.ink}">'
        f'<div class="bandmini" style="background-image:url({tonal})"></div>'
        f'<p style="color:{p.page}"><b>Tonal texture</b> — 10–25% opacity '
        "on large fields.</p></div>"
        f'<div class="patcell" style="border:1px solid {p.line}">'
        f'<div class="bandmini zoom" style="background-image:url({c.band_ink})"></div>'
        "<p><b>Cropped detail</b> — enlarged for social and interiors.</p></div>"
        "</div>"
    )


def _pg_imagery(c: _Ctx) -> str:
    i = c.ident
    rules = "".join(f"<li>{_esc(r)}</li>" for r in i.imagery_rules)
    return (
        _chapter(
            "Imagery", "Visual essence", "The brief every photographer and art director works from."
        )
        + f'<p class="serif-big">{_esc(i.imagery_essence)}</p>'
        + (f'<ul class="imgrules">{rules}</ul>' if rules else "")
    )


def _pg_stationery(c: _Ctx) -> str:
    p = c.p
    lh_band = pattern_data_uri(p.brass, seed=c.company, width=600, height=64)
    letterhead = (
        f'<div class="app letterhead" style="background:{p.page};color:{p.ink}">'
        f'<div class="lh-top">{c.mark}'
        f'<span style="color:{p.muted}">{_esc(c.everyday)}</span></div>'
        f'<div class="lh-rule" style="background:{p.accent}"></div>'
        f'<div class="lh-line" style="background:{p.line}"></div>'
        f'<div class="lh-line" style="background:{p.line};width:82%"></div>'
        f'<div class="lh-line" style="background:{p.line};width:64%"></div>'
        f'<div class="lh-band" style="background-image:url({lh_band})"></div></div>'
    )
    card = (
        f'<div class="app card" style="background:{p.ink};color:{p.page}">'
        f'{c.mark}<p class="cd-name">{_esc(c.everyday)}</p>'
        f'<p class="cd-sub" style="color:{p.brass}">{_esc(c.tagline)}</p></div>'
    )
    esig = (
        f'<div class="app esig" style="background:{p.page};color:{p.ink};'
        f'border-left:3px solid {p.accent}">'
        f'<p class="es-n">Amara Bekele</p>'
        f'<p class="es-r" style="color:{p.muted}">Founder · {_esc(c.everyday)}</p>'
        f'<p class="es-c" style="color:{p.accent}">hello@example.com</p></div>'
    )
    return (
        _chapter(
            "Touchpoints",
            "Stationery",
            "These are not pictures — they are the live templates "
            "every future document renders on.",
        )
        + f'<div class="apps">{letterhead}{card}{esig}</div>'
        + '<div class="applabels"><span>Letterhead</span>'
        "<span>Business card</span><span>Email signature</span></div>"
    )


def _pg_social(c: _Ctx) -> str:
    p = c.p
    post_band = pattern_data_uri(p.brass, seed=c.company, width=400, height=48)
    avatar = f'<div class="soc avatar" style="background:{p.ink};color:{p.page}">{c.mark}</div>'
    cover = (
        f'<div class="soc cover" style="background:{p.page};color:{p.ink};'
        f'border:1px solid {p.line}">'
        f'<div class="soc-cov-in">{c.mark}'
        f'<p class="soc-name">{_esc(c.everyday)}</p>'
        f'<p class="soc-tag" style="color:{p.muted}">{_esc(c.tagline)}</p></div>'
        f'<div class="soc-band" style="background-image:url({post_band})"></div></div>'
    )
    post = (
        f'<div class="soc post" style="background:{p.accent};color:{p.page}">'
        f'<p class="soc-post-q">&ldquo;{_esc(c.ident.say_example or c.tagline)}&rdquo;</p>'
        f'<div class="soc-post-foot">{c.mark}<span>{_esc(c.everyday)}</span></div></div>'
    )
    return (
        _chapter(
            "Touchpoints",
            "Social kit",
            "Avatar, cover, and post frame — recognizably yours in any feed.",
        )
        + f'<div class="socrow">{avatar}{cover}{post}</div>'
        + '<div class="applabels3"><span>Avatar</span><span>Cover</span>'
        "<span>Post frame</span></div>"
    )


def _pg_banner(c: _Ctx) -> str:
    p = c.p
    band = pattern_data_uri(p.brass, seed=c.company, width=400, height=48)
    rollup = (
        f'<div class="bp rollup" style="background:{p.ink};color:{p.page}">'
        f'{c.mark}<p class="bp-head">{_esc(c.ident.essence or c.tagline)}</p>'
        f'<p class="bp-sub" style="color:{p.brass}">{_esc(c.everyday)}</p>'
        f'<div class="bp-band" style="background-image:url({band})"></div></div>'
    )
    poster = (
        f'<div class="bp poster" style="background:{p.page};color:{p.ink};'
        f'border:1px solid {p.line}">'
        f'<p class="bp-head" style="color:{p.ink}">{_esc(c.tagline)}</p>'
        f'<div class="bp-rule" style="background:{p.accent}"></div>'
        f'<p class="bp-sub" style="color:{p.muted}">{_esc(c.everyday)} · {YEAR}</p>'
        f"{c.mark}"
        f'<div class="bp-band" style="background-image:url({band})"></div></div>'
    )
    return (
        _chapter(
            "Touchpoints",
            "Banner & poster",
            "The loud surfaces, kept quiet: one headline, the mark, the band.",
        )
        + f'<div class="bprow">{rollup}{poster}</div>'
        + '<div class="applabels3 two"><span>Roll-up banner</span><span>A3 poster</span>'
        "</div>"
    )


def _pg_presentation(c: _Ctx) -> str:
    p = c.p
    band = pattern_data_uri(p.brass, seed=c.company, width=500, height=40)
    slide = (
        f'<div class="slide" style="background:{p.ink};color:{p.page}">'
        f'<div class="slide-top">{c.mark}</div>'
        f'<p class="slide-title">{_esc(c.tagline or c.everyday)}</p>'
        f'<p class="slide-sub" style="color:{p.brass}">{_esc(c.everyday)} · {YEAR}</p>'
        f'<div class="slide-band" style="background-image:url({band})"></div></div>'
    )
    return (
        _chapter(
            "Touchpoints",
            "Presentation",
            "The title slide every deck opens with — the system, on stage.",
        )
        + f'<div class="sliderow">{slide}</div>'
    )


def _pg_close(c: _Ctx) -> str:
    return (
        f'<div class="cover close">{c.mark}'
        f'<p class="kick">{_esc(c.company)} Brand Guidelines</p>'
        "<h1>Consistency makes<br>the brand memorable.</h1>"
        f'<p class="cfoot">&copy; {YEAR} {_esc(c.everyday)}. Generated and enforced '
        "by the same engine — the book documents the system; the system obeys the book."
        "</p>"
        f'<div class="coverband" style="background-image:url({c.band})"></div></div>'
    )


# ── the master page map ─────────────────────────────────────────────────


@dataclass(frozen=True)
class PageSpec:
    id: str
    chapter: str
    title: str
    has: Callable[[_Ctx], bool]
    body: Callable[[_Ctx], str]
    cls: str = ""
    ghost: str = ""  # what fills this page, shown on the placeholder
    future: bool = False  # nothing can fill it yet


def _always(_: _Ctx) -> bool:
    return True


def _never(_: _Ctx) -> bool:
    return False


MASTER_MAP: list[PageSpec] = [
    PageSpec("cover", "Foundations", "Cover", _always, _pg_cover, "dark"),
    PageSpec(
        "about",
        "Who We Are",
        "Personality & Archetype",
        lambda c: bool(c.ident.personality or c.ident.archetype_name or c.ident.archetypes),
        _pg_about,
        ghost="Your personality traits and named archetype — who the brand is.",
    ),
    PageSpec(
        "vision-purpose",
        "Who We Are",
        "Vision & Purpose",
        lambda c: bool(c.ident.vision or c.ident.purpose),
        _pg_vision,
        ghost="Where the company is going, and why it exists.",
    ),
    PageSpec(
        "mission-values",
        "Who We Are",
        "Mission & Values",
        lambda c: bool(c.ident.mission or c.ident.values),
        _pg_mission,
        ghost="What you deliver, and the named values you hold.",
    ),
    PageSpec(
        "essence",
        "Who We Are",
        "Brand Essence",
        lambda c: bool(c.ident.essence or c.tagline),
        _pg_essence,
        "dark",
        ghost="The essence phrase and your recommended tagline.",
    ),
    PageSpec(
        "tenets",
        "Who We Are",
        "Tenets",
        lambda c: bool(c.ident.tenets),
        lambda c: "",  # expanded dynamically into one page per tenet
        "dark",
        ghost="3–5 personality tenets, each with verbal and visual tips.",
    ),
    PageSpec(
        "voice",
        "Our Voice",
        "Brand Tone",
        lambda c: bool(
            c.ident.voice_tones or c.ident.say_example or c.ident.voice_do or c.ident.voice_dont
        ),
        _pg_voice,
        ghost="Named tones with rules, one exemplary line, and the avoid note.",
    ),
    PageSpec(
        "name-rules",
        "Our Voice",
        "Company Name",
        lambda c: bool(c.ident.everyday_name or c.ident.never_names),
        _pg_name,
        ghost="The everyday name and the never-list.",
    ),
    PageSpec(
        "logo-backgrounds",
        "Logo System",
        "Approved Backgrounds",
        lambda c: c.has_logo,
        _pg_logo_backgrounds,
        ghost="Upload your mark — it renders on the brand's approved grounds.",
    ),
    PageSpec(
        "logo-clearspace",
        "Logo System",
        "Clear Space & Size",
        lambda c: c.has_logo,
        _pg_logo_clearspace,
        ghost="Clear space and minimum sizes, measured from your real mark.",
    ),
    PageSpec("logo-rules", "Logo System", "Logo Rules", _always, _pg_logo_rules),
    PageSpec(
        "logo-badges",
        "Logo System",
        "Badges & Favicon",
        lambda c: c.has_logo,
        _pg_logo_badges,
        ghost="Favicon, avatar, and seal — the mark at its smallest.",
    ),
    PageSpec("palette", "Color & Type", "Brand Color Palette", _always, _pg_palette),
    PageSpec("color-usage", "Color & Type", "Color Usage", _always, _pg_color_usage),
    PageSpec("tints", "Color & Type", "Tints & Shades", _always, _pg_tints),
    PageSpec("typography", "Color & Type", "Typography", _always, _pg_typography),
    PageSpec("type-commandments", "Color & Type", "Type Commandments", _always, _pg_commandments),
    PageSpec("pattern", "Visual Identity", "Pattern System", _always, _pg_pattern),
    PageSpec(
        "imagery",
        "Visual Identity",
        "Imagery",
        lambda c: bool(c.ident.imagery_essence or c.ident.imagery_rules),
        _pg_imagery,
        ghost="Your visual essence and the rules any photographer can follow.",
    ),
    PageSpec(
        "photography",
        "Visual Identity",
        "Photography Boards",
        _never,
        lambda c: "",
        ghost="Art-direction boards from your own campaigns.",
        future=True,
    ),
    PageSpec("stationery", "Touchpoints", "Stationery", _always, _pg_stationery),
    PageSpec("social-kit", "Touchpoints", "Social Kit", _always, _pg_social),
    PageSpec("banner-poster", "Touchpoints", "Banner & Poster", _always, _pg_banner),
    PageSpec("presentation", "Touchpoints", "Presentation", _always, _pg_presentation),
    PageSpec(
        "signage",
        "Touchpoints",
        "Signage & Environments",
        _never,
        lambda c: "",
        ghost="Storefront, wayfinding, and environment graphics.",
        future=True,
    ),
    PageSpec("close", "Foundations", "Consistency", _always, _pg_close, "dark"),
]

_SPEC_BY_ID = {spec.id: spec for spec in MASTER_MAP}

#: Chapters that get a dark divider page in the PDF, in book order.
_DIVIDERS = ["Our Voice", "Logo System", "Color & Type", "Visual Identity", "Touchpoints"]
_DIVIDER_SUBS = {
    "Our Voice": "how the brand sounds, everywhere it speaks",
    "Logo System": "the mark, protected and consistent",
    "Color & Type": "warm foundations, a confident accent, two scripts",
    "Visual Identity": "pattern, imagery and the system applied",
    "Touchpoints": "the system, out in the world",
}


def book_manifest(
    company: str,
    tagline: str,
    identity: BrandIdentity | None,
    theme: Theme,
    logo: str = "",
) -> list[dict]:
    """The master map with per-page status — the wall the canvas renders."""

    ctx = _make_ctx(company, tagline, identity, theme, logo)
    out: list[dict] = []
    for spec in MASTER_MAP:
        if spec.id == "tenets" and spec.has(ctx):
            for i, tenet in enumerate(ctx.ident.tenets):
                out.append(
                    {
                        "id": f"tenet-{i}",
                        "chapter": spec.chapter,
                        "title": f"Tenet: {tenet.name}",
                        "filled": True,
                        "future": False,
                    }
                )
            continue
        out.append(
            {
                "id": spec.id,
                "chapter": spec.chapter,
                "title": spec.title,
                "filled": spec.has(ctx),
                "future": spec.future,
            }
        )
    return out


def render_book_page(
    company: str,
    tagline: str,
    identity: BrandIdentity | None,
    theme: Theme,
    logo: str = "",
    page_id: str = "cover",
) -> str:
    """One page as a standalone HTML document — real if filled, ghost if not."""

    ctx = _make_ctx(company, tagline, identity, theme, logo)

    if page_id.startswith("tenet-"):
        index = int(page_id.split("-", 1)[1])
        if index < len(ctx.ident.tenets):
            body = _pg_tenet(ctx, index)
            return _standalone(ctx, f'<section class="pg dark">{body}</section>')
        page_id = "tenets"

    spec = _SPEC_BY_ID.get(page_id)
    if spec is None:
        raise RenderError(f"No page {page_id!r} in the master map.")
    if spec.has(ctx) and spec.id != "tenets":
        body = spec.body(ctx)
        return _standalone(ctx, f'<section class="pg {spec.cls}">{body}</section>')

    hint = (
        "Coming to the studio soon."
        if spec.future
        else "Ask the Design Director — this page fills as you talk."
    )
    ghost = (
        f'<section class="pg ghostpg"><div class="ghostframe">'
        f'<p class="kick">{_esc(spec.chapter)}</p>'
        f'<h2 class="ghosttitle">{_esc(spec.title)}</h2>'
        f'<p class="ghosthint">{_esc(spec.ghost)}</p>'
        f'<p class="ghostcta">{_esc(hint)}</p></div></section>'
    )
    return _standalone(ctx, ghost)


def _standalone(ctx: _Ctx, page: str) -> str:
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<style>{_book_css(ctx.theme)}</style></head><body>{page}</body></html>"
    )


def build_brand_book_html(
    company: str,
    tagline: str,
    identity: BrandIdentity | None,
    theme: Theme,
    logo: str = "",
) -> str:
    """The full book — FILLED pages only, with TOC and chapter dividers."""

    ctx = _make_ctx(company, tagline, identity, theme, logo)

    pages: list[tuple[str, str, str]] = []  # (chapter, title, html)
    for spec in MASTER_MAP:
        if not spec.has(ctx):
            continue
        if spec.id == "tenets":
            for i, tenet in enumerate(ctx.ident.tenets):
                body = _pg_tenet(ctx, i)
                pages.append(
                    (
                        spec.chapter,
                        f"Tenet: {tenet.name}",
                        f'<section class="pg dark">{body}</section>',
                    )
                )
            continue
        pages.append(
            (
                spec.chapter,
                spec.title,
                f'<section class="pg {spec.cls}">{spec.body(ctx)}</section>',
            )
        )

    # Insert dark dividers before each represented chapter.
    chapters_present = {chapter for chapter, _, _ in pages}
    final: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    for chapter, title, page in pages:
        if chapter in _DIVIDERS and chapter in chapters_present and chapter not in seen:
            seen.add(chapter)
            divider = (
                f'<section class="pg dark divider"><div class="divwrap">{ctx.mark}'
                f'<h2 class="divtitle">{_esc(chapter)}</h2>'
                f'<p class="divsub">{_esc(_DIVIDER_SUBS[chapter])}</p></div></section>'
            )
            final.append((chapter, "divider", divider))
        final.append((chapter, title, page))

    # Table of contents from the real page list.
    toc_sections: dict[str, list[tuple[int, str]]] = {}
    for index, (chapter, title, _) in enumerate(final):
        if title == "divider" or chapter == "Foundations":
            continue
        toc_sections.setdefault(chapter, []).append((index + 2, title))
    toc_cols = "".join(
        f'<div class="toccol"><p class="tocsec">{_esc(chapter)}</p>'
        + "".join(
            f'<p class="tocrow"><span class="tocnum">{num:03d}</span> {_esc(title)}</p>'
            for num, title in entries
        )
        + "</div>"
        for chapter, entries in toc_sections.items()
    )
    toc_page = (
        '<section class="pg"><div class="chap"><p class="kick">Table of contents</p>'
        "<h2>What&rsquo;s inside</h2></div>"
        f'<div class="toc">{toc_cols}</div></section>'
    )
    pages_html = [page for _, _, page in final]
    pages_html.insert(1, toc_page)

    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{_esc(company)} — Brand Guidelines</title>"
        f"<style>{_book_css(theme)}</style></head><body>" + "".join(pages_html) + "</body></html>"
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
.pg.divider::after,.pg.ghostpg::after{{display:none}}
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
/* ghost pages — the placeholders that guide the build */
.pg.ghostpg{{background:{p.page}}}
.ghostframe{{height:100%;border:2px dashed {p.muted};display:flex;flex-direction:column;
  align-items:center;justify-content:center;text-align:center;gap:10px;opacity:.75}}
.ghosttitle{{font-family:{f.display};font-size:40px;font-weight:600;opacity:.45}}
.ghosthint{{font-size:15px;max-width:44ch;line-height:1.6;opacity:.75}}
.ghostcta{{font-family:{f.label};font-size:11px;letter-spacing:.14em;
  text-transform:uppercase;color:{p.accent};margin-top:8px}}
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
.archpanel .markdot{{background:{p.brass}}}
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
/* touchpoints */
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
.applabels3{{display:grid;grid-template-columns:repeat(3,1fr);gap:22px;margin-top:10px;
  font-family:{f.label};font-size:10px;letter-spacing:.12em;text-transform:uppercase;
  opacity:.55;text-align:center}}
.applabels3.two{{grid-template-columns:repeat(2,1fr)}}
.socrow{{display:grid;grid-template-columns:.8fr 1.6fr 1fr;gap:22px;margin-top:40px;
  align-items:center}}
.soc{{border:1px solid rgba(0,0,0,.12);box-shadow:0 18px 44px rgba(0,0,0,.12)}}
.soc.avatar{{aspect-ratio:1;border-radius:50%;display:flex;align-items:center;
  justify-content:center;width:78%;margin:0 auto}}
.soc.avatar .mark{{height:44px;align-self:center}}
.soc.avatar .markdot{{width:26px;height:26px}}
.soc.cover{{aspect-ratio:3;position:relative;overflow:hidden}}
.soc-cov-in{{padding:20px;display:flex;flex-direction:column;gap:2px}}
.soc-cov-in .mark{{height:22px}}
.soc-name{{font-family:{f.display};font-size:17px;font-weight:600;margin-top:6px}}
.soc-tag{{font-size:10px}}
.soc-band{{position:absolute;left:0;right:0;bottom:0;height:14px;background-repeat:repeat-x;
  background-size:auto 14px}}
.soc.post{{aspect-ratio:1;padding:18px;display:flex;flex-direction:column;
  justify-content:space-between}}
.soc-post-q{{font-family:{f.display};font-size:16px;line-height:1.4}}
.soc-post-foot{{display:flex;align-items:center;gap:8px;font-size:9px}}
.soc-post-foot .mark{{height:14px}}
.soc-post-foot .markdot{{width:9px;height:9px}}
/* banner & poster */
.bprow{{display:grid;grid-template-columns:.55fr 1fr;gap:34px;margin-top:36px;
  align-items:start;justify-items:center}}
.bp{{border:1px solid rgba(0,0,0,.12);box-shadow:0 18px 44px rgba(0,0,0,.12);
  position:relative;overflow:hidden}}
.bp.rollup{{aspect-ratio:1/2.2;width:82%;padding:20px;display:flex;
  flex-direction:column}}
.bp.rollup .mark{{height:22px}}
.bp.poster{{aspect-ratio:297/420;width:64%;padding:22px;display:flex;
  flex-direction:column}}
.bp.poster .mark{{height:20px;margin-top:auto}}
.bp.poster .markdot{{width:12px;height:12px;margin-top:auto}}
.bp-head{{font-family:{f.display};font-size:19px;font-weight:600;line-height:1.25;
  margin-top:26px}}
.bp-rule{{height:3px;width:38px;margin-top:12px}}
.bp-sub{{font-size:10px;margin-top:10px}}
.bp-band{{position:absolute;left:0;right:0;bottom:0;height:18px;background-repeat:repeat-x;
  background-size:auto 18px;opacity:.85}}
/* presentation */
.sliderow{{margin-top:40px;display:flex;justify-content:center}}
.slide{{aspect-ratio:16/9;width:76%;padding:34px;position:relative;overflow:hidden;
  border:1px solid rgba(0,0,0,.12);box-shadow:0 18px 44px rgba(0,0,0,.12);
  display:flex;flex-direction:column}}
.slide-top .mark{{height:24px}}
.slide-top .markdot{{width:14px;height:14px}}
.slide-title{{font-family:{f.display};font-size:30px;font-weight:600;line-height:1.15;
  margin-top:auto;max-width:22ch}}
.slide-sub{{font-size:11px;margin-top:10px;margin-bottom:14px}}
.slide-band{{position:absolute;left:0;right:0;bottom:0;height:16px;
  background-repeat:repeat-x;background-size:auto 16px;opacity:.85}}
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
