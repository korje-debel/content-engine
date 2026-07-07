"""Projector cleans model output — no doubled headings, no code fences."""

from __future__ import annotations

from content_engine.modules.projector import Projector
from content_engine.recipes import SectionSpec

SPEC = SectionSpec("market", "Market", ["market.size"], "Describe the market.")


class _Echo:
    """An LLM stand-in that returns whatever text it was constructed with."""

    def __init__(self, text: str):
        self.text = text

    def complete(self, system: str, user: str) -> str:
        return self.text


def draft(text: str) -> str:
    return Projector(_Echo(text)).draft(SPEC, {"market.size": "$780M"}, recipe_title="Memo")


def test_leading_heading_is_stripped():
    body = draft("## Market\n\nThe market is large.")
    assert not body.startswith("#")
    assert body == "The market is large."


def test_body_without_heading_is_untouched():
    assert draft("The market is large.") == "The market is large."


def test_code_fences_are_stripped():
    assert draft("```markdown\nThe market is large.\n```") == "The market is large."


def test_internal_subheadings_are_preserved():
    # Only a *leading* heading is removed; structure inside the body stays.
    body = draft("The market is large.\n\n### Segments\n\nA, B, C.")
    assert "### Segments" in body
