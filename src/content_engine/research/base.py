"""The web-research boundary — one narrow interface, mirroring the LLM layer.

A researcher takes a topic and a list of facts we want, searches the web, and
returns candidate facts *with their source URLs*. The Collector then decides how
they enter the brain. Two backends ship: the Anthropic server-side web-search
tool (default) and an offline mock; a search-API backend (Tavily/Exa) can be
added behind this same Protocol without touching the engine.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from content_engine.brain import Confidence


@dataclass(frozen=True)
class FactRequest:
    """A fact we want researched: the brain key plus what it means."""

    key: str
    description: str


@dataclass(frozen=True)
class ResearchedFact:
    key: str
    value: str
    source: str  # the URL (or citation) the value came from
    confidence: Confidence
    note: str = ""


@runtime_checkable
class WebResearcher(Protocol):
    def research(self, topic: str, wanted: list[FactRequest]) -> list[ResearchedFact]:
        """Search the web and return candidate facts for the requested keys."""
        ...


def default_researcher(model: str | None = None, *, mock: bool = False) -> WebResearcher:
    if mock or os.getenv("CONTENT_ENGINE_MOCK"):
        from content_engine.research.mock import MockResearcher

        return MockResearcher()

    from content_engine.research.anthropic import AnthropicWebResearcher

    return AnthropicWebResearcher(model=model or os.getenv("CONTENT_ENGINE_MODEL"))
