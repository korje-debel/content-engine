# Architecture

content-engine turns a company's facts into branded documents. This document
explains how the pieces fit and why they're shaped the way they are.

## The shape

```
                    ┌──────────────────────────────┐
   COLLECT ───────► │         COMPANY BRAIN        │ ───────► PROJECT
   web → facts      │  facts + provenance + stage  │   query → documents
   (research)       └──────────────┬───────────────┘
                                   │
             intake → clarify → GENERATE → review → assemble
                                   │
                    theme (tokens) ▼ renderers
                       markdown · HTML · PDF (Chromium)
```

Four layers, each with a narrow contract:

| Layer | Responsibility | Contract |
|---|---|---|
| **Brain** | Store/query facts with provenance; flag conflicts; report stage gaps | `Brain.get/set/query/status/conflicts` |
| **Modules** | The swappable *generate* step, one per machine type | `Module.draft(spec, facts, …) -> markdown` |
| **Renderers** | Turn content + theme into output bytes | `Renderer.render(doc, theme, out_dir, basename) -> Path` |
| **Theme** | Design tokens → CSS variables (fluid vocabulary) | `theme_to_css(theme) -> str` |

## Design principles

1. **Data-driven over code-driven.** Recipes, themes, sections, and workspace
   config are YAML. Adding a document type or re-branding a company is data, not
   code. The engine interprets data; it hard-codes no company.
2. **Library-first.** Everything the CLI does is a typed library call. The MCP
   server (`mcp_server.py`) and HTTP API (`http_api.py`) are thin shells over the
   same `service.py` functions. Front ends never hold logic.
3. **Pure functions at the core.** Generation stages are `state → state`; no
   hidden globals, no prompting inside the logic. Easy to test, easy to reason
   about.
4. **Small dependency surface.** The brain, HTML output, and OpenRouter provider
   need nothing beyond the standard library + typer/rich/pyyaml. Anthropic,
   Playwright, MCP, and FastAPI are optional extras, imported lazily.
5. **Fail loud.** Unknown recipe, missing renderer, bad config — a typed
   exception mapped to a clear message and exit code, never a silent half-result.

## The brain

The single source of truth. Each fact is a value plus provenance (`source`,
`confidence`, `asserted`, `visibility`), stored as one YAML file per domain and
written atomically. Write semantics:

- same value → **confirmed** (corroboration)
- same source, new value → **updated**
- different source, different value → **conflict** (both kept; resolve explicitly)

Visibility (`external_safe < investor_only < internal`) is enforced at query
time, so a consumer only ever sees facts at or below its tier. A stage advisor
diffs known facts against what a company at a given stage should know.

## The pipeline

Framework-free by design. A small explicit driver advances phases and yields at
human-input points (intake questions, section review). Interactive runs drive it
from the CLI; non-interactive runs feed an answers file and auto-approve. Both
share one artifact, so an interactive run produces a replayable file — generation
is reproducible.

The four machine types (Projector, Collector, Broadcaster, Filler) share this
one pipeline; only the *generate* step swaps. The Projector ships today.

## The theme layer

Stable grammar, fluid vocabulary. Components and chrome are code; the *look* is
tokens (data). A theme is derived from a few seed colors — paper, ink, accent —
into a full light **and** dark palette, then contrast-checked and nudged for
legibility. The LLM theme generator fills the same typed token schema (never raw
CSS), so generated themes are always valid, consistent, and editable.

## Renderers

The renderer owns all format knowledge; the engine owns none.

- **markdown** — zero-dependency default.
- **html** — the branded design system as a self-contained document.
- **pdf** — the print variant driven through headless Chromium (Playwright), with
  running headers/footers and page numbers.

Content stays markdown-first: the model writes prose; the renderer wraps it in the
themed components. One HTML artifact doubles as the web page and the PDF source.

## Extending

| Extend | How |
|---|---|
| A document type | A YAML recipe (`builtin_recipes/` or a workspace's `recipes/`) |
| An LLM provider | Implement `LLMClient`; register in `llm/base.py` |
| A web researcher | Implement `WebResearcher`; register in `research/base.py` |
| A renderer | Implement `Renderer`; register in `renderers/__init__.py` |
| A theme | Seed colors + a font pairing in `theme.yaml`, or generate one |

## Versioning

Semantic versioning applies to the public API (the exports of
`content_engine/__init__.py`). Config and data schemas carry their own
`schema_version` so a workspace never silently breaks across upgrades.
