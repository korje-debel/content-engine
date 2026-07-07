"""Render a representative branded document for a theme — the live preview surface.

Used by `ce theme new/preview` so a generated or edited theme can be seen before
it's saved. It composes the same components a real document uses, with sample
content, so what you preview is what you get.
"""

from __future__ import annotations

from content_engine.renderers.base import AssembledDoc, RenderSection
from content_engine.renderers.html import build_html
from content_engine.theme import Theme

_SAMPLE = AssembledDoc(
    company="Acme Ventures",
    doc_title="Investor Memo",
    subtitle="A one-line description of what the company does and for whom.",
    sections=[
        RenderSection(
            "Executive Summary",
            "Acme builds the thing that solves the problem, for the people who feel it "
            "most. As the market shifts, that need is becoming urgent rather than "
            "optional.",
        ),
        RenderSection(
            "Problem",
            "Today the work is done with **fragmented tools** and manual effort, which "
            "creates cost, error, and delay.\n\n> A verbatim quote from a buyer that "
            "makes the pain concrete.",
        ),
        RenderSection(
            "Solution",
            "The product automates the hardest part, so teams move faster:\n\n"
            "- Removes the manual step\n- Flags issues early\n- Scales without new headcount",
        ),
    ],
    meta={"stage": "Pre-Seed", "date": "2026", "confidentiality": "Confidential"},
)


def showcase_html(theme: Theme, company: str | None = None) -> str:
    doc = _SAMPLE if company is None else _rebrand(company)
    return build_html(doc, theme)


def _rebrand(company: str) -> AssembledDoc:
    return AssembledDoc(
        company=company,
        doc_title=_SAMPLE.doc_title,
        subtitle=_SAMPLE.subtitle,
        sections=_SAMPLE.sections,
        meta=_SAMPLE.meta,
    )
