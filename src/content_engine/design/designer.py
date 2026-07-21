"""The designer — maps composed content onto the design graph.

Two paths, same output:

- ``auto_plan``: deterministic, no LLM. Title slide, one slide per section
  (heading + bullets or prose), a closing slide. Always valid; the mock path
  and the fallback when the LLM misbehaves.
- ``design_deck_plan``: the professional. An LLM reads the sections and maps
  them into the block vocabulary — stats pulled out, quotes lifted, kinds
  matched to layouts. Output is parsed, validated, retried once with the
  validator's errors, and falls back to ``auto_plan`` if it still can't
  behave. The LLM chooses composition; it never draws.
"""

from __future__ import annotations

import json
import re

from content_engine.design.blocks import BLOCKS, CHART_KINDS, VALID_EXTRACTS
from content_engine.design.ir import DesignPage, DesignPlan, validate_plan
from content_engine.llm.base import LLMClient

#: (id, title, body) triples — whatever surface the content came from.
SectionContent = tuple[str, str, str]

_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


def _sentences(text: str) -> list[str]:
    flat = " ".join(line.strip() for line in text.splitlines() if line.strip())
    return [s.strip() for s in _SENTENCE_RE.split(flat) if s.strip()]


def auto_plan(company: str, doc_title: str, sections: list[SectionContent]) -> DesignPlan:
    """A clean, deterministic deck: honest typography, no tricks."""

    pages = [
        DesignPage(
            layout="stack",
            note="The cover — your name carries it.",
            blocks=[
                {"type": "logo-mark"},
                {"type": "kicker", "text": doc_title},
                {"type": "hero-text", "text": company},
            ],
        )
    ]
    for section_id, title, body in sections:
        sentences = _sentences(body)
        if len(sentences) >= 3:
            blocks: list[dict] = [
                {"type": "heading", "text": title},
                {"type": "bullets", "items": sentences[:5]},
            ]
        else:
            blocks = [
                {"type": "heading", "text": title},
                {"type": "prose", "from": f"section:{section_id}", "extract": "body"},
            ]
        pages.append(DesignPage(layout="stack", blocks=blocks, note=f"{title}, kept sparse."))
    pages.append(
        DesignPage(
            layout="stack",
            note="A quiet close.",
            blocks=[
                {"type": "hero-text", "text": "Thank you"},
                {"type": "kicker", "text": company},
            ],
        )
    )
    return DesignPlan(surface="deck", pages=pages)


def _catalog() -> str:
    lines = []
    for kind, spec in BLOCKS.items():
        props = list(spec["required"]) + [f"{p}?" for p in spec["optional"]]
        lines.append(f"- {kind}: {{{', '.join(props)}}}")
    return "\n".join(lines)


_SYSTEM = """You are a professional presentation designer. You compose slides
from a fixed vocabulary of blocks — you NEVER write HTML or CSS, and you never
invent block types or props.

Return ONLY a JSON object:
{"pages": [{"layout": "stack|split|columns|grid",
            "note": "one short line narrating the design choice",
            "blocks": [ ...block objects... ]}]}

Block catalog (type: props; ? = optional):
%CATALOG%

Text blocks (hero-text, heading, prose, bullets, quote) may source a section
instead of inline text: {"type": "prose", "from": "section:<id>",
"extract": "%EXTRACTS%"}.

Design rules — these are enforced by a validator, violations are rejected:
- At most 4 blocks per slide. Whitespace is the design; less is more.
- Bullets: at most 5 items, each under ~10 words. Never paste paragraphs.
- Numbers beat prose: pull concrete figures into stat / stat-row blocks.
- A real quote in the content deserves a quote block with attribution.
- chart kinds: %CHARTS%. Magnitude comparisons → bar; change over time →
  line/area; share of a whole → donut (max 5 slices). At most 4 series.
  Only chart real numbers found in the content — never invent data.
- Open with a cover (logo-mark + kicker + hero-text), close with a quiet
  thank-you slide.
- One idea per slide; split a dense section into two slides rather than
  crowd one."""


def design_deck_plan(
    llm: LLMClient,
    company: str,
    doc_title: str,
    audience: str,
    sections: list[SectionContent],
    guidance: str = "",
) -> DesignPlan:
    system = (
        _SYSTEM.replace("%CATALOG%", _catalog())
        .replace("%EXTRACTS%", "|".join(VALID_EXTRACTS))
        .replace("%CHARTS%", ", ".join(CHART_KINDS))
    )
    content = "\n\n".join(f"## section:{sid} — {title}\n{body}" for sid, title, body in sections)
    user = (
        f"Company: {company}\nDocument: {doc_title}\n"
        + (f"Audience: {audience}\n" if audience else "")
        + f"\nSections:\n\n{content}\n\nDesign the deck."
    )

    attempt = llm.complete(system, user)
    plan = _parse(attempt)
    if plan is not None:
        errors = validate_plan(plan)
        if not errors:
            return plan
        retry = llm.complete(
            system,
            user
            + "\n\nYour previous plan was rejected:\n"
            + "\n".join(errors)
            + "\nReturn corrected JSON only.",
        )
        plan = _parse(retry)
        if plan is not None and not validate_plan(plan):
            return plan
    return auto_plan(company, doc_title, sections)


def _parse(raw: str) -> DesignPlan | None:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-z]*\n?|\n?```$", "", text).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        body = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(body, dict) or not isinstance(body.get("pages"), list):
        return None
    return DesignPlan(surface="deck", pages=[DesignPage.from_dict(p) for p in body["pages"]])
