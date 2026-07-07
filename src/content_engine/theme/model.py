"""Theme data model — the resolved tokens the renderer consumes.

A Theme carries a fully-derived light and dark Palette, a font pairing, and a
couple of layout dials. It is produced by ``build_theme`` from a small set of
seed colours, so the LLM and humans only ever pick a few values.
"""

from __future__ import annotations

from dataclasses import dataclass

from content_engine.theme.fonts import FontPairing


@dataclass(frozen=True)
class Palette:
    ground: str  # press-preview background the page floats on
    page: str  # the paper
    ink: str  # primary text
    ink2: str  # secondary text
    muted: str  # labels / tertiary
    line: str  # hairlines
    line_soft: str  # faint borders
    accent: str
    accent_ink: str  # accent for text on paper (darker/brighter)
    accent_soft: str  # accent tint background (rgba)
    brass: str  # rare luxury hairline


@dataclass(frozen=True)
class Layout:
    density: str = "comfortable"  # compact | comfortable | airy
    radius: int = 2  # px


@dataclass(frozen=True)
class Theme:
    light: Palette
    dark: Palette
    fonts: FontPairing
    layout: Layout
    mood: str = ""  # the brief a generated theme came from (kept for re-gen)
