# Contributing to content-engine

Thanks for your interest — contributions are welcome, from typo fixes to whole
new document types. This guide gets you set up and explains where things live.

## Development setup

Requires Python 3.11+.

```bash
git clone https://github.com/korje-debel/content-engine
cd content-engine
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -e ".[dev,llm,api,mcp]"
pre-commit install                                    # optional but recommended
```

Run the full quality gate before opening a PR:

```bash
make check          # ruff (lint + format) + pyright + pytest
# or individually:
make lint           # ruff check + ruff format --check
make test           # pytest
make typecheck      # pyright
```

All PRs must pass CI: **ruff clean, types clean, tests green** on Python 3.11–3.13.

## Project layout

```
src/content_engine/
  brain/            the company brain — facts with provenance, conflicts, advisor
  llm/              LLMClient protocol + Anthropic / OpenRouter / mock adapters
  research/         web-research backends (Anthropic web-search, mock)
  modules/          the generate step (Projector today)
  renderers/        markdown · HTML · PDF, plus the theme-driven components
  theme/            design tokens: color math, pairings, derivation, generation
  builtin_recipes/  the document catalog — YAML data
  engine.py         orchestration (draft → save → render)
  service.py        plain functions shared by the MCP server and HTTP API
  cli.py            the `ce` command
  mcp_server.py     the `ce-mcp` MCP server
  http_api.py       the `ce-serve` HTTP API
```

Design principles (see [ARCHITECTURE.md](ARCHITECTURE.md)): **data-driven over
code-driven**, **library-first** (front ends are thin shells), **pure functions
at the core**, **small dependency surface**, **fail loud**.

## Common contributions

### Add a document type

For a linear (prose) document, no code is needed — add a YAML recipe under
`src/content_engine/builtin_recipes/` (or a workspace's `recipes/`):

```yaml
id: my_document
category: business          # files output under artifacts/<category>/...
type: projector
title: My Document
sections:
  - id: intro
    title: Introduction
    facts: [company.name, company.tagline]   # brain keys that feed this section
    instruction: "What the drafter should produce for this section."
```

Add a test in `tests/` that generates it with the `MockClient` and asserts the
output. That's it.

### Add an LLM provider or renderer

Implement the small protocol (`LLMClient`, `WebResearcher`, or `Renderer`) and
register it. Keep new runtime dependencies behind an optional extra in
`pyproject.toml` and import them lazily.

## Testing

Tests use the deterministic `MockClient` / `MockResearcher` — no network, no API
keys. Network- or browser-dependent tests (Anthropic, Playwright) are guarded and
skip cleanly when unavailable.

```bash
pytest -q
pytest tests/test_brain.py -q            # a single file
```

## Commit & PR conventions

- Keep PRs focused; describe the change and why.
- Match the surrounding code style; `ruff format` handles formatting.
- Update `CHANGELOG.md` under **Unreleased** for user-facing changes.
- Public API changes (anything exported from `content_engine/__init__.py`)
  follow semantic versioning — flag them.

## Code of conduct

This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md). By
participating, you agree to uphold it.
