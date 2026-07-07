"""Render a Theme to CSS custom properties, with matched light and dark palettes.

Colour tokens are theme-gated (media query + data-theme override, both directions).
Fonts, type scale, radius, and density are theme-derived but theme-invariant across
light/dark, so they sit once in :root.
"""

from __future__ import annotations

from content_engine.theme.model import Layout, Palette, Theme

_BASE = 1.0625  # rem, body size

_DENSITY = {
    "compact": ("clamp(1.5rem, 3.5vw, 2.4rem)", "1.4rem"),
    "comfortable": ("clamp(2rem, 5vw, 3.6rem)", "1.8rem"),
    "airy": ("clamp(2.6rem, 6vw, 4.6rem)", "2.4rem"),
}


def theme_to_css(theme: Theme) -> str:
    base_tokens = _typography(theme) + _layout(theme.layout)
    light = _palette_vars(theme.light)
    dark = _palette_vars(theme.dark)
    return (
        theme.fonts.font_faces
        + f":root{{{base_tokens}{light}color-scheme:light;}}"
        + f"@media (prefers-color-scheme:dark){{:root{{{dark}color-scheme:dark;}}}}"
        + f":root[data-theme='light']{{{light}color-scheme:light;}}"
        + f":root[data-theme='dark']{{{dark}color-scheme:dark;}}"
    )


def _palette_vars(p: Palette) -> str:
    return (
        f"--ground:{p.ground};--page:{p.page};--ink:{p.ink};--ink-2:{p.ink2};"
        f"--muted:{p.muted};--line:{p.line};--line-soft:{p.line_soft};"
        f"--accent:{p.accent};--accent-ink:{p.accent_ink};"
        f"--accent-soft:{p.accent_soft};--brass:{p.brass};"
    )


def _typography(theme: Theme) -> str:
    f = theme.fonts
    r = f.scale
    steps = {
        "--s--1": _BASE / r,
        "--s-0": _BASE,
        "--s-1": _BASE * r,
        "--s-2": _BASE * r * r,
        "--s-3": _BASE * r**3,
    }
    scale = "".join(f"{k}:{v:.4f}rem;" for k, v in steps.items())
    cover = f"--s-4:clamp(2.9rem, 6vw, {_BASE * r**4:.3f}rem);"
    return (
        f"--font-display:{f.display};--font-body:{f.body};--font-label:{f.label};" + scale + cover
    )


def _layout(layout: Layout) -> str:
    pad, gap = _DENSITY.get(layout.density, _DENSITY["comfortable"])
    return f"--radius:{layout.radius}px;--page-pad:{pad};--gap:{gap};"
