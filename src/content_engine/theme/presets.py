"""Curated theme presets — the starting wardrobe every company can wear.

Each preset is a seed mapping (the same shape as brand/theme.yaml and the
LLM generator's output). Companies pick one, tweak it, or generate their
own; presets are read-only and always available by name.
"""

from __future__ import annotations

PRESETS: dict[str, dict] = {
    "editorial": {
        "name": "Editorial",
        "mood": "quiet literary confidence — a serif magazine essay",
        "palette": {"paper": "#F7F5F1", "ink": "#1A1A18", "accent": "#0E5A46", "brass": "#97803F"},
        "type": {"pairing": "editorial-serif"},
        "layout": {"density": "comfortable", "radius": 2},
    },
    "boardroom": {
        "name": "Boardroom",
        "mood": "formal consultancy gravitas — navy, restrained, precise",
        "palette": {"paper": "#F6F7F9", "ink": "#10203B", "accent": "#1D3A6B", "brass": "#8C6D2F"},
        "type": {"pairing": "consultancy"},
        "layout": {"density": "compact", "radius": 0},
    },
    "modern": {
        "name": "Modern",
        "mood": "clean product-company minimalism, airy and direct",
        "palette": {"paper": "#FFFFFF", "ink": "#16181D", "accent": "#0F766E", "brass": "#B4B8C0"},
        "type": {"pairing": "modern-sans"},
        "layout": {"density": "airy", "radius": 6},
    },
    "warm": {
        "name": "Warm",
        "mood": "human and hospitable — cream paper, terracotta warmth",
        "palette": {"paper": "#FBF6EF", "ink": "#2B2118", "accent": "#B4552D", "brass": "#C89B5E"},
        "type": {"pairing": "editorial-serif"},
        "layout": {"density": "comfortable", "radius": 4},
    },
    "technical": {
        "name": "Technical",
        "mood": "engineering credibility — grid discipline, mono labels",
        "palette": {"paper": "#FAFBFA", "ink": "#101512", "accent": "#155E4C", "brass": "#5E6A64"},
        "type": {"pairing": "technical"},
        "layout": {"density": "compact", "radius": 2},
    },
    "bold": {
        "name": "Bold",
        "mood": "high-contrast startup energy — big type, one loud accent",
        "palette": {"paper": "#FFFFFF", "ink": "#0D0D0F", "accent": "#D9480F", "brass": "#1F2937"},
        "type": {"pairing": "modern-sans"},
        "layout": {"density": "airy", "radius": 8},
    },
}


def get_preset(name: str) -> dict | None:
    return PRESETS.get(name)


def list_presets() -> list[dict]:
    return [{"id": key, **spec} for key, spec in PRESETS.items()]
