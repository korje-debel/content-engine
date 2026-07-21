# The Design Graph

The design layer's architecture from D2 onward: a controlled, CSS-first
document engine where an LLM "designer" composes professional layouts from a
baked vocabulary — and never writes CSS.

## The one rule

**The LLM never writes CSS or raw HTML.** It writes a validated design plan
(the IR). The engine owns every block template, every stylesheet, every pixel.
That is what keeps output on-brand, safe, and restylable: the plan references
tokens and blocks; the engine renders them.

## Three layers

### 1. Tokens (shipped in D1)

`Theme` — palette (paper/ink/accent/brass + derived), type pairing, density,
radius, mood. Everything downstream references tokens. A restyle is one theme
swap on any surface.

### 2. Blocks — the baked design vocabulary

Each block = strict schema (props/slots) + HTML template + CSS recipe written
only in tokens. Blocks declare which surfaces they support and their
**capacity** (a stat row holds 3–4 stats; slide bullets cap at ~5 × 8 words).
"Minimum text, generous whitespace" is validation, not vibes — an overstuffed
slide is rejected like a bad theme name.

Starter set (D2):

- **Text**: kicker, heading, hero-text, prose, bullets, quote
- **Data**: stat (hero number), stat-row, table, timeline, chart
- **Media**: image (brand bucket), logo-mark, divider
- **Composite**: columns (2/3-up), card, callout, team-grid, pricing-table

### 3. Surfaces — the page geometries

- `document` — A4 flow (exists; the current renderer becomes this surface)
- `deck` — 16:9 paged; section ≈ 1–2 slides; sparse-text density rules
- `poster` / `flyer` / `banner` — fixed dimensions (D3)

A surface = geometry + pagination rules + density defaults. Same blocks,
different stage.

## The IR — what the designer writes

`design.yaml` beside `document.yaml` in the instance:

```yaml
surface: deck
theme: boardroom            # optional; falls back to manifest/company default
pages:
  - layout: split           # stack | columns | split | grid
    blocks:
      - { type: hero-text, from: "section:the_problem", extract: headline }
      - type: stat-row
        stats: [{ value: "40%", label: "ops time lost weekly" }]
  - layout: stack
    blocks:
      - { type: heading, text: "Our team" }
      - { type: team-grid, from: "section:our_team" }
```

- `from: "section:<id>"` keeps the section library the single source of truth
  — provenance flows through; content edits reach the deck.
- `extract` lets the designer pull a headline / stat / quote from a section
  without forking its body.
- Schema-validated with retry; a malformed plan never reaches the renderer.

## The designer (LLM step, engine-side)

`design_deck(workspace, recipe, instance)` — same pattern as
`generate_theme_spec`: LLM in, validated structure out, MockClient for tests.
It reads the composed sections and **maps** them into blocks per surface,
kind-aware: team → grid, pricing → table, traction → stats, problem →
hero + stat-row. It chooses composition; the engine draws.

## Render pipeline

```
IR + resolved sections + theme
  → self-contained HTML (engine templates + theme CSS variables)
  → real web page  (canvas preview iframe — WYSIWYG, no approximation)
  → Playwright → PDF (A4 / 16:9) or PNG (banner, poster)
```

One renderer, every output. The D1 fixed-path `/preview` route serves the
same HTML to the product canvas — what you see is what renders.

## Charts (locked: real chart library)

- A vendored JS chart library (SVG renderer, animations off) inlined into the
  rendered page — self-contained, no CDN, deterministic capture (render-done
  flag before Playwright snapshots).
- **Chart colors are computed from the theme, never picked**: categorical
  order derived from accent/brass ramps, sequential = accent hue light→dark,
  diverging = two poles + neutral midpoint — validated at theme build
  (lightness band, chroma floor, CVD adjacent-pair separation, contrast),
  extending the existing contrast machinery.
- Form follows the data's job: magnitude → bar, change-over-time → line,
  headline → stat tile (not a chart), share → donut (≤ 5 slices). One axis,
  never dual. Fixed hue order, never cycled. Thin marks, recessive grid,
  text in ink tokens (never series color). Legend for ≥ 2 series.

## Element library (D3)

Named IR fragments, mirroring the section library: the section library holds
your **words**; the element library holds your **arrangements** (a saved cover
layout, your pricing-table setup, a deck template as a page sequence). Same
offer-to-keep mechanics.

## Locked decisions (2026-07-21)

1. **Deck is a surface of a document**, not a separate document type. One
   composition, two faces; "make this a deck" transforms the current
   document; deck templates pre-pick the surface.
2. **Editing is agent-driven + per-slide controls** in D2 (chat edits like
   "make slide 3 two columns", plus per-slide redraft/relayout buttons). No
   drag-and-drop editor yet.
3. **Images: brand bucket, upload only.** Users upload images to their brand
   kit; the designer places them. No stock, no generation, no web fetching.
4. **Charts: real chart library** (vendored, SVG, theme-derived validated
   palettes) — not CSS-only infographics.

## D2 build order

Engine: `design/` package (IR + block registry + surfaces + validation) →
deck renderer (HTML/CSS 16:9 + charts + PDF) → `design_deck` designer →
HTTP (`GET/POST /design`, render/preview with `surface`) → tests.

HQ: `make_deck` copilot tool + SSE slide streaming → deck canvas (real
iframe preview, slide-by-slide reveal with design narration) → per-slide
controls → Style bar works on decks (restyle re-streams slides).

Out of scope for D2: poster/flyer/banner surfaces, element library UI,
manual block editor, image research/generation.
