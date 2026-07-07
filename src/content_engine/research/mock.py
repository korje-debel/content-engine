"""Offline researcher — deterministic, for tests and no-network demos.

With a preset dict it returns exactly those values (tests use this to drive the
gap / corroborate / conflict paths). With no preset it fabricates clearly
labelled placeholders so the flow is visible offline without pretending to be
real research.
"""

from __future__ import annotations

from content_engine.brain import Confidence
from content_engine.research.base import FactRequest, ResearchedFact

MOCK_SOURCE = "https://example.com/mock-research"


class MockResearcher:
    def __init__(self, preset: dict[str, str] | None = None):
        self.preset = preset

    def research(self, topic: str, wanted: list[FactRequest]) -> list[ResearchedFact]:  # noqa: ARG002
        facts: list[ResearchedFact] = []
        for req in wanted:
            if self.preset is not None:
                if req.key in self.preset:
                    facts.append(
                        ResearchedFact(
                            req.key, self.preset[req.key], MOCK_SOURCE, Confidence.MEDIUM
                        )
                    )
            else:
                facts.append(
                    ResearchedFact(
                        req.key,
                        f"[MOCK RESEARCH] example {req.key}",
                        MOCK_SOURCE,
                        Confidence.LOW,
                        note="offline placeholder — not real data",
                    )
                )
        return facts
