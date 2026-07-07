"""Projector — drafts a document section from brain facts (deck, memo, one-pager…).

Reads facts, never writes them. Builds a tight prompt (facts as a parseable
``FACTS:`` block so the offline mock stays legible) and returns clean markdown.
"""

from __future__ import annotations

from content_engine.llm.base import LLMClient
from content_engine.recipes import SectionSpec

_SYSTEM = (
    "You draft one section of a {recipe_title} for a company. "
    "Write clean, professional Markdown. Do NOT include a heading — start with the "
    "content; the heading is added separately. Use ONLY the facts provided. Never "
    "invent numbers or claims; write [TBD] for anything unknown. No preamble."
)


class Projector:
    type = "projector"

    def __init__(self, llm: LLMClient):
        self.llm = llm

    def draft(
        self,
        spec: SectionSpec,
        facts: dict[str, str],
        *,
        recipe_title: str,
        notes: str | None = None,
    ) -> str:
        system = _SYSTEM.format(recipe_title=recipe_title)
        user = _build_prompt(spec, facts, notes)
        return _clean(self.llm.complete(system, user))


def _build_prompt(spec: SectionSpec, facts: dict[str, str], notes: str | None) -> str:
    lines = [f"SECTION: {spec.title}", f"INSTRUCTION: {spec.instruction}"]
    if notes:
        lines.append(f"REVISION NOTES: {notes}")
    lines.append("")
    lines.append("FACTS:")
    if facts:
        lines.extend(f"{key}: {value}" for key, value in facts.items())
    else:
        lines.append("(none provided)")
    return "\n".join(lines)


def _clean(text: str) -> str:
    """Normalise a drafted body: drop code fences and a leading (echoed) heading.

    Models sometimes ignore the 'no heading' instruction and repeat the section
    title, which would double up against the heading the renderer adds. Strip a
    single leading markdown heading defensively.
    """

    text = _strip_fences(text)
    lines = text.splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    if lines and lines[0].lstrip().startswith("#"):
        lines.pop(0)
        while lines and not lines[0].strip():
            lines.pop(0)
    return "\n".join(lines).strip()


def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    return text.strip()
