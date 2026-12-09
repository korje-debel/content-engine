# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] — 2026-07-06

Initial release.

### Added

- **Company brain** — facts with provenance (`source`, `confidence`, `asserted`,
  `visibility`), conflict detection, visibility-gated queries, and a stage
  advisor. File-backed with atomic writes.
- **Document generation** — the Projector drafts sections from brain facts;
  built-in recipes for investor memo, one-pager, company profile, business and
  event proposals, cold email, investor FAQ, and product overview.
- **Recipes as data** — document types are YAML; a workspace can add or override
  recipes with no code. Output is filed by category.
- **Web research** — a Collector that searches the web (Anthropic web-search) and
  fills brain gaps, holding conflicts for approval.
- **Theming** — design tokens derived into full light/dark palettes with WCAG
  contrast checks; an LLM theme generator (`ce theme new --describe`) that fills a
  validated token schema; curated font pairings.
- **Renderers** — markdown (default), self-contained branded HTML, and paginated
  PDF via headless Chromium with running headers/footers.
- **Providers** — OpenRouter (any model, zero extra deps), Anthropic, and an
  offline deterministic mock.
- **Three front ends** — the `ce` CLI, an MCP server (`ce-mcp`), and an HTTP API
  (`ce-serve`), all thin shells over one library.

[Unreleased]: https://github.com/korje-debel/content-engine/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/korje-debel/content-engine/releases/tag/v0.1.0
