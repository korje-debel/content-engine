"""Web research — search the web and propose facts for the brain."""

from content_engine.research.base import (
    FactRequest,
    ResearchedFact,
    WebResearcher,
    default_researcher,
)
from content_engine.research.mock import MockResearcher

__all__ = [
    "FactRequest",
    "MockResearcher",
    "ResearchedFact",
    "WebResearcher",
    "default_researcher",
]
