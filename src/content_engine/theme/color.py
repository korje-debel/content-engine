"""Small colour toolkit — enough to derive a palette and check WCAG contrast.

No dependency; documents are worth a hundred lines of colour math to keep the
theme layer self-contained and the output always legible.
"""

from __future__ import annotations

RGB = tuple[int, int, int]


def parse_hex(value: str) -> RGB:
    s = value.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6:
        raise ValueError(f"Invalid hex colour: {value!r}")
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def to_hex(rgb: RGB) -> str:
    return "#" + "".join(f"{max(0, min(255, round(c))):02X}" for c in rgb)


def mix(a: str, b: str, t: float) -> str:
    """Blend *a* toward *b* by fraction *t* (0 → a, 1 → b), in sRGB."""

    ra, ga, ba = parse_hex(a)
    rb, gb, bb = parse_hex(b)
    return to_hex((ra + (rb - ra) * t, ga + (gb - ga) * t, ba + (bb - ba) * t))


def lighten(color: str, amount: float) -> str:
    return mix(color, "#FFFFFF", amount)


def darken(color: str, amount: float) -> str:
    return mix(color, "#000000", amount)


def rgba(color: str, alpha: float) -> str:
    r, g, b = parse_hex(color)
    return f"rgba({r}, {g}, {b}, {round(alpha, 3)})"


def _linear(channel: int) -> float:
    c = channel / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminance(color: str) -> float:
    r, g, b = parse_hex(color)
    return 0.2126 * _linear(r) + 0.7152 * _linear(g) + 0.0722 * _linear(b)


def contrast_ratio(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def ensure_contrast(fg: str, bg: str, target: float, *, toward_dark: bool) -> str:
    """Nudge *fg* darker or lighter until it meets *target* contrast on *bg*."""

    color = fg
    for _ in range(20):
        if contrast_ratio(color, bg) >= target:
            return color
        color = darken(color, 0.06) if toward_dark else lighten(color, 0.06)
    return color
