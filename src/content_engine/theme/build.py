"""Build a full Theme from a few seed colours.

The caller (a human editing theme.yaml, or the LLM theme generator) supplies just
paper, ink, and accent. Everything else — secondary text, hairlines, tints, and
the entire dark palette — is derived here, then contrast-checked and nudged so
the result is always legible. This is what lets the visual layer be *data* the
LLM can safely produce.
"""

from __future__ import annotations

from content_engine.theme.color import (
    contrast_ratio,
    darken,
    ensure_contrast,
    lighten,
    mix,
    rgba,
)
from content_engine.theme.fonts import DEFAULT_PAIRING, get_pairing
from content_engine.theme.model import Layout, Palette, Theme

BODY_TARGET = 7.0  # WCAG AAA for body text
ACCENT_TARGET = 3.5  # accent used on paper for marks/headings


def build_theme(
    *,
    paper: str,
    ink: str,
    accent: str,
    brass: str | None = None,
    pairing: str = DEFAULT_PAIRING,
    density: str = "comfortable",
    radius: int = 2,
    mood: str = "",
) -> Theme:
    light = _light_palette(paper, ink, accent, brass)
    dark = _dark_palette(paper, ink, accent, brass)
    return Theme(
        light=light,
        dark=dark,
        fonts=get_pairing(pairing),
        layout=Layout(density=density, radius=radius),
        mood=mood,
    )


def _light_palette(paper: str, ink: str, accent: str, brass: str | None) -> Palette:
    ink = ensure_contrast(ink, paper, BODY_TARGET, toward_dark=True)
    accent_ink = ensure_contrast(accent, paper, ACCENT_TARGET, toward_dark=True)
    return Palette(
        ground=darken(paper, 0.07),
        page=paper,
        ink=ink,
        ink2=mix(ink, paper, 0.26),
        muted=mix(ink, paper, 0.5),
        line=mix(paper, ink, 0.13),
        line_soft=mix(paper, ink, 0.055),
        accent=accent,
        accent_ink=accent_ink,
        accent_soft=rgba(accent, 0.075),
        brass=brass or mix(ink, paper, 0.42),
    )


def _dark_palette(paper: str, ink: str, accent: str, brass: str | None) -> Palette:
    ground = mix(ink, "#000000", 0.55)
    page = mix(ink, "#000000", 0.32)
    text = mix(paper, "#FFFFFF", 0.15)
    text = ensure_contrast(text, page, BODY_TARGET, toward_dark=False)
    accent_d = ensure_contrast(lighten(accent, 0.32), page, ACCENT_TARGET, toward_dark=False)
    return Palette(
        ground=ground,
        page=page,
        ink=text,
        ink2=mix(text, page, 0.28),
        muted=mix(text, page, 0.52),
        line=mix(page, text, 0.16),
        line_soft=mix(page, text, 0.07),
        accent=accent_d,
        accent_ink=lighten(accent_d, 0.12),
        accent_soft=rgba(accent_d, 0.13),
        brass=brass and lighten(brass, 0.25) or mix(text, page, 0.45),
    )


def validate_theme(theme: Theme) -> list[str]:
    """Return human-readable warnings for any low-contrast token pairs."""

    warnings: list[str] = []
    for name, p in (("light", theme.light), ("dark", theme.dark)):
        body = contrast_ratio(p.ink, p.page)
        if body < 4.5:
            warnings.append(f"{name}: body text contrast is low ({body:.1f}:1)")
        acc = contrast_ratio(p.accent_ink, p.page)
        if acc < 3.0:
            warnings.append(f"{name}: accent-on-paper contrast is low ({acc:.1f}:1)")
    return warnings
