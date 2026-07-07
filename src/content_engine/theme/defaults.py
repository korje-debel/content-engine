"""The built-in default theme — cool alabaster paper, deep pine accent, editorial serif."""

from __future__ import annotations

from content_engine.theme.build import build_theme
from content_engine.theme.model import Theme


def default_theme() -> Theme:
    return build_theme(
        paper="#F4F5F2",
        ink="#171A18",
        accent="#0E5A46",
        brass="#97803F",
        pairing="editorial-serif",
        density="comfortable",
        radius=2,
        mood="editorial, premium, understated",
    )
