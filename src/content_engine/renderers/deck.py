"""The deck renderer — the design graph drawn as 16:9 slides.

Executes a validated ``DesignPlan`` against resolved section content and a
theme: self-contained HTML (one fixed 1280×720 page per slide), then PDF via
headless Chromium. Charts render through a vendored ECharts (SVG mode,
animations off) inlined only when a chart block is present; a
``window.__charts_done`` flag gates the PDF capture so no slide is snapped
mid-draw.

The renderer owns every template and every pixel — the plan only ever
references blocks and tokens.
"""

from __future__ import annotations

import html as html_mod
import json
import re
from pathlib import Path

from content_engine.design.ir import DesignPlan
from content_engine.errors import RenderError
from content_engine.renderers.markdown_to_html import markdown_to_html
from content_engine.theme import Theme
from content_engine.theme.color import contrast_ratio, darken, lighten, mix

ASSETS = Path(__file__).parent / "assets"

#: id → (title, body) — the resolved content the plan may reference.
SectionMap = dict[str, tuple[str, str]]


def _esc(text: object) -> str:
    return html_mod.escape(str(text or ""), quote=True)


# ── chart palette: computed from the theme, never picked ────────────────────


def chart_palette(theme: Theme) -> list[str]:
    """Categorical series colors derived from the theme's own seeds.

    Fixed order (accent leads, brass second), strong lightness separation
    between neighbours — the channel every kind of color vision keeps —
    and a contrast floor against the paper.
    """

    paper = theme.light.page
    seeds = [
        theme.light.accent,
        theme.light.brass,
        darken(theme.light.accent, 0.32),
        lighten(mix(theme.light.accent, theme.light.brass, 0.5), 0.12),
    ]
    palette = []
    for color in seeds:
        fixed = color
        for _ in range(4):
            if contrast_ratio(fixed, paper) >= 2.2:
                break
            fixed = darken(fixed, 0.12)
        palette.append(fixed)
    return palette


# ── content resolution ──────────────────────────────────────────────────────


_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


def _resolve_text(block: dict, sections: SectionMap) -> str:
    source = str(block.get("from", ""))
    if source.startswith("section:"):
        _, body = sections.get(source.removeprefix("section:"), ("", ""))
        extract = str(block.get("extract", "body"))
        flat = " ".join(line.strip() for line in body.splitlines() if line.strip())
        if extract == "headline":
            parts = _SENTENCE_RE.split(flat)
            return parts[0] if parts else flat
        if extract == "first-paragraph":
            for para in body.split("\n\n"):
                if para.strip():
                    return para.strip()
            return body
        return body
    return str(block.get("text", ""))


# ── block templates ─────────────────────────────────────────────────────────


def _render_block(block: dict, sections: SectionMap, logo: str, index: int) -> str:
    kind = block.get("type", "")
    b = f'class="blk b{index} blk-{kind}"'

    if kind == "kicker":
        return f'<p {b}><span class="rule"></span>{_esc(block.get("text"))}</p>'
    if kind == "heading":
        return f"<h2 {b}>{_esc(_resolve_text(block, sections))}</h2>"
    if kind == "hero-text":
        return f"<h1 {b}>{_esc(_resolve_text(block, sections))}</h1>"
    if kind == "prose":
        return f"<div {b}>{markdown_to_html(_resolve_text(block, sections))}</div>"
    if kind == "bullets":
        items = block.get("items")
        if not isinstance(items, list):
            text = _resolve_text(block, sections)
            items = [s for s in _SENTENCE_RE.split(text) if s.strip()][:5]
        lis = "".join(f"<li>{_esc(i)}</li>" for i in items)
        return f"<ul {b}>{lis}</ul>"
    if kind == "quote":
        attribution = block.get("attribution", "")
        cite = f"<cite>{_esc(attribution)}</cite>" if attribution else ""
        return f"<blockquote {b}><p>{_esc(_resolve_text(block, sections))}</p>{cite}</blockquote>"
    if kind == "stat":
        return (
            f'<div {b}><span class="value">{_esc(block.get("value"))}</span>'
            f'<span class="label">{_esc(block.get("label"))}</span></div>'
        )
    if kind == "stat-row":
        cells = "".join(
            f'<div class="cell"><span class="value">{_esc(s.get("value"))}</span>'
            f'<span class="label">{_esc(s.get("label"))}</span></div>'
            for s in block.get("stats", [])
            if isinstance(s, dict)
        )
        return f"<div {b}>{cells}</div>"
    if kind == "table":
        head = "".join(f"<th>{_esc(c)}</th>" for c in block.get("columns", []))
        rows = "".join(
            "<tr>" + "".join(f"<td>{_esc(cell)}</td>" for cell in row) + "</tr>"
            for row in block.get("rows", [])
            if isinstance(row, list)
        )
        return f"<table {b}><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>"
    if kind == "timeline":
        steps = "".join(
            f'<div class="step"><span class="dot"></span><span class="lab">'
            f"{_esc(i.get('label'))}</span>"
            + (f'<span class="det">{_esc(i["detail"])}</span>' if i.get("detail") else "")
            + "</div>"
            for i in block.get("items", [])
            if isinstance(i, dict)
        )
        return f"<div {b}>{steps}</div>"
    if kind == "chart":
        payload = _esc(json.dumps(_chart_spec(block)))
        title = f'<p class="chart-title">{_esc(block["title"])}</p>' if block.get("title") else ""
        return f'<figure {b}>{title}<div class="chart-host" data-chart="{payload}"></div></figure>'
    if kind == "image":
        src = _esc(block.get("_data_uri", ""))
        return f'<figure {b}><img src="{src}" alt="{_esc(block.get("alt"))}"></figure>'
    if kind == "logo-mark":
        if logo.startswith("data:image/"):
            return f'<div {b}><img src="{html_mod.escape(logo, quote=True)}" alt=""></div>'
        return f'<div {b}><span class="dot"></span></div>'
    if kind == "divider":
        return f"<hr {b}>"
    if kind == "callout":
        title = f"<strong>{_esc(block['title'])}</strong>" if block.get("title") else ""
        return f"<aside {b}>{title}<p>{_esc(block.get('text'))}</p></aside>"
    if kind == "team-grid":
        cards = "".join(
            f'<div class="member"><span class="avatar">{_esc((m.get("name") or "?")[:1])}</span>'
            f'<span class="name">{_esc(m.get("name"))}</span>'
            f'<span class="role">{_esc(m.get("role"))}</span></div>'
            for m in block.get("members", [])
            if isinstance(m, dict)
        )
        return f"<div {b}>{cards}</div>"
    if kind == "pricing-table":
        cols = "".join(
            f'<div class="tier"><span class="name">{_esc(t.get("name"))}</span>'
            f'<span class="price">{_esc(t.get("price"))}</span><ul>'
            + "".join(f"<li>{_esc(f)}</li>" for f in t.get("features", []) or [])
            + "</ul></div>"
            for t in block.get("tiers", [])
            if isinstance(t, dict)
        )
        return f"<div {b}>{cols}</div>"
    return ""


def _chart_spec(block: dict) -> dict:
    """The tiny controlled spec the page script expands into an ECharts option."""

    return {
        "kind": block.get("chart", "bar"),
        "labels": [str(x) for x in block.get("labels", [])],
        "series": [
            {"name": str(s.get("name", "")), "values": s.get("values", [])}
            for s in block.get("series", [])
            if isinstance(s, dict)
        ],
    }


# ── page assembly ───────────────────────────────────────────────────────────


def build_deck_html(
    plan: DesignPlan,
    sections: SectionMap,
    company: str,
    doc_title: str,
    theme: Theme,
    logo: str = "",
) -> str:
    slides = []
    has_chart = False
    for n, page in enumerate(plan.pages, start=1):
        blocks_html = []
        for i, block in enumerate(page.blocks):
            if block.get("type") == "chart":
                has_chart = True
            blocks_html.append(_render_block(block, sections, logo, i))
        footer = (
            f'<footer class="foot"><span>{_esc(company)}</span>'
            f"<span>{n:02d} / {len(plan.pages):02d}</span></footer>"
        )
        slides.append(
            f'<section class="slide layout-{_esc(page.layout)}" data-page="{n}">'
            f'<div class="canvas">{"".join(blocks_html)}</div>{footer}</section>'
        )

    palette = chart_palette(theme)
    script = (
        _chart_script(palette, theme) if has_chart else "<script>window.__charts_done=true</script>"
    )
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{_esc(company)} — {_esc(doc_title)}</title>"
        f"<style>{_deck_css(theme)}</style></head>"
        f"<body>{''.join(slides)}{script}</body></html>"
    )


def _chart_script(palette: list[str], theme: Theme) -> str:
    lib = (ASSETS / "echarts.min.js").read_text(encoding="utf-8")
    ink = theme.light.ink2
    line = theme.light.line
    config = json.dumps({"palette": palette, "ink": ink, "line": line})
    runtime = (
        "(function(){var cfg=" + config + ";window.__charts_done=false;"
        "var hosts=document.querySelectorAll('.chart-host');var pending=hosts.length;"
        "if(!pending){window.__charts_done=true;return;}"
        "hosts.forEach(function(el){var spec=JSON.parse(el.getAttribute('data-chart'));"
        "var chart=echarts.init(el,null,{renderer:'svg'});"
        "var axis={axisLine:{lineStyle:{color:cfg.line}},axisLabel:{color:cfg.ink},"
        "splitLine:{lineStyle:{color:cfg.line}}};var opt;"
        "if(spec.kind==='donut'){opt={color:cfg.palette,animation:false,"
        "series:[{type:'pie',radius:['45%','72%'],label:{color:cfg.ink},"
        "data:spec.labels.map(function(l,i){return {name:l,"
        "value:(spec.series[0]&&spec.series[0].values[i])||0};})}]};}"
        "else{var t=spec.kind==='area'?'line':spec.kind;"
        "opt={color:cfg.palette,animation:false,"
        "grid:{left:44,right:16,top:16,bottom:28},"
        "legend:spec.series.length>1?{textStyle:{color:cfg.ink},bottom:0}:undefined,"
        "xAxis:Object.assign({type:'category',data:spec.labels},axis),"
        "yAxis:Object.assign({type:'value'},axis),"
        "series:spec.series.map(function(s){return {name:s.name,type:t,"
        "data:s.values,barMaxWidth:28,symbolSize:8,lineStyle:{width:2},"
        "areaStyle:spec.kind==='area'?{opacity:0.18}:undefined};})};}"
        "chart.setOption(opt);pending-=1;if(!pending){window.__charts_done=true;}});})();"
    )
    return f"<script>{lib}</script><script>{runtime}</script>"


def _deck_css(theme: Theme) -> str:
    p = theme.light  # decks are presented; forced light like the document
    f = theme.fonts
    accent_soft = mix(p.accent, p.page, 0.9)
    return f"""
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{background:#26282b}}
.slide{{width:1280px;height:720px;background:{p.page};color:{p.ink};
  font-family:{f.body};position:relative;overflow:hidden;margin:0 auto;
  page-break-after:always;display:flex;flex-direction:column}}
.canvas{{flex:1;display:flex;flex-direction:column;justify-content:center;
  gap:1.6rem;padding:4.2rem 5rem 3rem}}
.layout-split .canvas{{display:grid;grid-template-columns:1.2fr 1fr;
  align-items:center;column-gap:3.4rem}}
.layout-split .canvas>.b0{{grid-column:1;grid-row:1/9}}
.layout-columns .canvas{{display:grid;grid-auto-flow:column;grid-auto-columns:1fr;
  align-items:start;column-gap:2.6rem}}
.layout-grid .canvas{{display:grid;grid-template-columns:1fr 1fr;gap:2rem;
  align-content:center}}
.foot{{display:flex;justify-content:space-between;padding:0 5rem 1.6rem;
  font-family:{f.label};font-size:.72rem;letter-spacing:.14em;
  text-transform:uppercase;color:{p.muted}}}
.blk-kicker{{font-family:{f.label};font-size:.86rem;letter-spacing:.18em;
  text-transform:uppercase;color:{p.brass};display:inline-flex;
  align-items:center;gap:.9rem}}
.blk-kicker .rule{{width:2.6rem;height:2px;background:{p.brass};display:inline-block}}
.blk-hero-text{{font-family:{f.display};font-weight:600;font-size:4.6rem;
  line-height:1.04;letter-spacing:-.02em;text-wrap:balance;max-width:20ch}}
.blk-heading{{font-family:{f.display};font-weight:600;font-size:2.5rem;
  letter-spacing:-.015em;color:{p.ink};max-width:26ch}}
.blk-prose{{font-size:1.28rem;line-height:1.75;color:{p.ink2};max-width:58ch}}
.blk-prose p+p{{margin-top:.8em}}
.blk-bullets{{list-style:none;font-size:1.34rem;line-height:1.6;max-width:56ch}}
.blk-bullets li{{padding:.55rem 0 .55rem 2rem;position:relative}}
.blk-bullets li::before{{content:"";position:absolute;left:.2rem;top:1.22rem;
  width:.55rem;height:.55rem;background:{p.accent};transform:rotate(45deg)}}
.blk-quote{{font-family:{f.display};font-size:2rem;line-height:1.45;
  font-style:italic;color:{p.ink};max-width:44ch;border-left:3px solid {p.accent};
  padding-left:2rem}}
.blk-quote cite{{display:block;margin-top:1rem;font-style:normal;
  font-family:{f.label};font-size:.9rem;letter-spacing:.1em;
  text-transform:uppercase;color:{p.muted}}}
.blk-stat .value,.blk-stat-row .value{{font-family:{f.display};font-weight:600;
  font-size:4rem;letter-spacing:-.02em;color:{p.accent};display:block;line-height:1}}
.blk-stat .label,.blk-stat-row .label{{font-family:{f.label};font-size:.82rem;
  letter-spacing:.12em;text-transform:uppercase;color:{p.muted};display:block;
  margin-top:.7rem;max-width:22ch}}
.blk-stat-row{{display:flex;gap:3.4rem}}
.blk-stat-row .value{{font-size:3.1rem}}
.blk-table{{border-collapse:collapse;font-size:1.06rem;width:100%}}
.blk-table th{{font-family:{f.label};font-size:.74rem;letter-spacing:.12em;
  text-transform:uppercase;color:{p.muted};text-align:left;
  padding:.6rem .9rem;border-bottom:2px solid {p.ink}}}
.blk-table td{{padding:.7rem .9rem;border-bottom:1px solid {p.line};color:{p.ink2}}}
.blk-timeline{{display:flex;gap:0;width:100%}}
.blk-timeline .step{{flex:1;position:relative;padding:1.4rem 1.2rem 0 0}}
.blk-timeline .step::before{{content:"";position:absolute;top:.28rem;left:.9rem;
  right:0;height:2px;background:{p.line}}}
.blk-timeline .dot{{position:absolute;top:0;left:0;width:.66rem;height:.66rem;
  background:{p.accent};transform:rotate(45deg)}}
.blk-timeline .lab{{display:block;font-family:{f.display};font-weight:600;
  font-size:1.06rem}}
.blk-timeline .det{{display:block;font-size:.92rem;color:{p.muted};margin-top:.3rem}}
.blk-chart{{width:100%}}
.chart-title{{font-family:{f.label};font-size:.78rem;letter-spacing:.12em;
  text-transform:uppercase;color:{p.muted};margin-bottom:.7rem}}
.chart-host{{width:100%;height:360px}}
.layout-split .chart-host,.layout-grid .chart-host,.layout-columns .chart-host{{height:300px}}
.blk-image img{{max-width:100%;max-height:420px;object-fit:contain;
  border-radius:{theme.layout.radius}px}}
.blk-logo-mark img{{height:3rem;width:auto;max-width:16rem;object-fit:contain}}
.blk-logo-mark .dot{{width:1rem;height:1rem;background:{p.accent};
  transform:rotate(45deg);display:inline-block}}
.blk-divider{{border:0;border-top:1px solid {p.line};width:100%}}
.blk-callout{{background:{accent_soft};border-left:3px solid {p.accent};
  padding:1.3rem 1.6rem;border-radius:{theme.layout.radius}px;font-size:1.12rem;
  line-height:1.6;color:{p.ink2};max-width:56ch}}
.blk-callout strong{{display:block;font-family:{f.display};color:{p.ink};
  margin-bottom:.4rem}}
.blk-team-grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:1.8rem}}
.blk-team-grid .member{{text-align:center}}
.blk-team-grid .avatar{{display:inline-flex;width:4.4rem;height:4.4rem;
  border-radius:50%;background:{accent_soft};color:{p.accent};
  font-family:{f.display};font-size:1.7rem;font-weight:600;
  align-items:center;justify-content:center}}
.blk-team-grid .name{{display:block;font-family:{f.display};font-weight:600;
  margin-top:.7rem}}
.blk-team-grid .role{{display:block;font-size:.84rem;color:{p.muted};margin-top:.2rem}}
.blk-pricing-table{{display:flex;gap:2rem;width:100%}}
.blk-pricing-table .tier{{flex:1;border:1px solid {p.line};
  border-radius:{max(theme.layout.radius, 2)}px;padding:1.8rem}}
.blk-pricing-table .name{{font-family:{f.label};font-size:.78rem;
  letter-spacing:.14em;text-transform:uppercase;color:{p.muted};display:block}}
.blk-pricing-table .price{{font-family:{f.display};font-weight:600;
  font-size:2.2rem;color:{p.accent};display:block;margin:.6rem 0 1rem}}
.blk-pricing-table ul{{list-style:none;font-size:.98rem;color:{p.ink2}}}
.blk-pricing-table li{{padding:.34rem 0}}
@media print{{html,body{{background:{p.page}}}.slide{{margin:0}}}}
@page{{size:1280px 720px;margin:0}}
"""


# ── PDF ─────────────────────────────────────────────────────────────────────


def deck_html_to_pdf(page_html: str, path: Path) -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RenderError(
            "PDF output needs Playwright. Install it with "
            "`pip install 'content-engine[pdf]'` then `playwright install chromium`. "
            "Or render the deck to HTML."
        ) from exc

    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.set_content(page_html, wait_until="load")
            page.wait_for_function("window.__charts_done === true", timeout=15_000)
            page.pdf(
                path=str(path),
                width="13.333in",
                height="7.5in",
                print_background=True,
                margin={"top": "0", "bottom": "0", "left": "0", "right": "0"},
            )
        finally:
            browser.close()
