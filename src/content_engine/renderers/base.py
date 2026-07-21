"""The renderer boundary — turn assembled sections into output bytes.

The renderer owns all format knowledge; the engine owns none. It receives the
document (company, title, subtitle, sections, and cover metadata) and the theme
(design tokens). Markdown ignores the theme; HTML consumes it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from content_engine.theme import Theme


@dataclass
class RenderSection:
    title: str
    body: str  # markdown


@dataclass
class AssembledDoc:
    company: str
    doc_title: str  # e.g. "Investor Memo"
    subtitle: str = ""
    sections: list[RenderSection] = field(default_factory=list)
    meta: dict[str, str] = field(default_factory=dict)  # prepared_for, date, contact, ...
    #: Company logo as a data URI ("" = none) — covers/headers embed it.
    logo: str = ""

    @property
    def title(self) -> str:
        return f"{self.company} — {self.doc_title}"


class Renderer(Protocol):
    name: str
    extension: str

    def render(self, doc: AssembledDoc, theme: Theme, out_dir: Path, basename: str) -> Path:
        """Write the document and return the path."""
        ...
