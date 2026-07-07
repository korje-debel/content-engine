"""The module boundary — the swappable 'generate' step.

Every machine type (projector, collector, broadcaster, filler) implements this
one method. The shared pipeline (gap intake → draft → review → assemble) wraps
it; only ``draft`` differs. Phase 2 ships the Projector.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from content_engine.recipes import SectionSpec


@dataclass
class SectionDraft:
    section_id: str
    title: str
    body: str  # markdown, no heading (the renderer adds headings)
    status: str = "drafted"  # drafted | approved | skipped
    facts_used: list[str] = field(default_factory=list)


class Module(Protocol):
    type: str

    def draft(
        self,
        spec: SectionSpec,
        facts: dict[str, str],
        *,
        recipe_title: str,
        notes: str | None = None,
    ) -> str:
        """Return the markdown body for one section (no heading)."""
        ...
