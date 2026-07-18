"""The section library — canonical, company-owned content blocks.

A section is the reusable unit between facts (atoms) and documents
(compositions): a *kind*, a canonical *core* body, and a bounded change
history. Documents compose sections by reference and may override locally;
the core only changes through a deliberate save or promote.

See docs/section-library.md for the full design.
"""

from content_engine.library.model import HistoryEntry, SectionRecord
from content_engine.library.store import LibraryStore

__all__ = ["HistoryEntry", "SectionRecord", "LibraryStore"]
