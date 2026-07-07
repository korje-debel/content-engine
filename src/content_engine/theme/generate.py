"""Conversational theme generation — the LLM fills a token schema, never CSS.

Given a description ("premium fintech", "warm editorial"), the model returns a
small, validated seed mapping (palette + pairing + layout). Everything else is
derived and contrast-checked downstream, so a generated theme is always valid,
consistent, and editable. Invalid or missing fields fall back to safe defaults.
"""

from __future__ import annotations

import json

from content_engine.llm.base import LLMClient
from content_engine.theme.color import parse_hex
from content_engine.theme.fonts import DEFAULT_PAIRING, PAIRINGS

_DENSITIES = {"compact", "comfortable", "airy"}

_SYSTEM = (
    "You are a brand designer producing design tokens for business documents. "
    "Given a description, choose a harmonious, accessible palette and a type "
    "pairing that fit the brief. Return ONLY JSON — no prose, no code fences."
)


def generate_theme_spec(describe: str, llm: LLMClient, *, current: dict | None = None) -> dict:
    """Return a validated theme seed mapping for *describe* (optionally refining *current*)."""

    raw = llm.complete(_SYSTEM, _prompt(describe, current))
    parsed = _parse(raw)
    return _validate(parsed, describe) if parsed else _fallback(describe)


def _prompt(describe: str, current: dict | None) -> str:
    lines = [
        f"Brief: {describe}",
        "",
        "Return JSON exactly of this shape:",
        '{"palette": {"paper": "#hex (near-white)", "ink": "#hex (near-black)",',
        '  "accent": "#hex (the brand colour)", "brass": "#hex (optional fine detail)"},',
        f'  "type": {{"pairing": "one of: {", ".join(PAIRINGS)}"}},',
        '  "layout": {"density": "compact|comfortable|airy", "radius": 0-8}}',
        "",
        "Guidance: paper is a light ground; ink is the text; accent is a confident,",
        "legible brand colour on paper. Serif pairings read editorial/premium; sans",
        "pairings read modern/technical. Do not invent font names — pick a pairing.",
    ]
    if current:
        lines += ["", f"Current tokens (adjust per the brief): {json.dumps(current)}"]
    return "\n".join(lines)


def _parse(text: str) -> dict | None:
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        data = json.loads(text[start : end + 1])
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def _validate(spec: dict, describe: str) -> dict:
    palette = spec.get("palette", {}) or {}
    out_palette: dict[str, str] = {}
    for key, default in (("paper", "#F4F5F2"), ("ink", "#171A18"), ("accent", "#0E5A46")):
        out_palette[key] = _hex_or(palette.get(key), default)
    brass = palette.get("brass")
    if _is_hex(brass):
        out_palette["brass"] = _norm(brass)

    pairing = spec.get("type", {}).get("pairing")
    layout = spec.get("layout", {}) or {}
    density = layout.get("density")
    try:
        radius = int(layout.get("radius", 2))
    except (TypeError, ValueError):
        radius = 2

    return {
        "mood": describe,
        "palette": out_palette,
        "type": {"pairing": pairing if pairing in PAIRINGS else DEFAULT_PAIRING},
        "layout": {
            "density": density if density in _DENSITIES else "comfortable",
            "radius": max(0, min(radius, 8)),
        },
    }


def _fallback(describe: str) -> dict:
    return {
        "mood": describe,
        "palette": {"paper": "#F4F5F2", "ink": "#171A18", "accent": "#0E5A46", "brass": "#97803F"},
        "type": {"pairing": DEFAULT_PAIRING},
        "layout": {"density": "comfortable", "radius": 2},
    }


def _is_hex(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parse_hex(value)
        return True
    except ValueError:
        return False


def _norm(value: str) -> str:
    return "#" + "".join(f"{c:02X}" for c in parse_hex(value))


def _hex_or(value: object, default: str) -> str:
    return _norm(value) if _is_hex(value) else default
