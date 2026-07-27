"""The brand pattern — a generative geometric border band.

Inspired by Ethiopian textile borders (telet bands): a repeating tile of
diamonds, crosses and zigzag rules. Deterministic — the motif family and
its details derive from a stable hash of the company name, the color from
the theme — so every brand gets a signature texture that never changes
between renders. Pure SVG; no drawing library, no randomness.

Used by the brand book (pattern chapter, application mockups) and later
by any surface that wants an edge detail.
"""

from __future__ import annotations

import base64
import zlib

TILE_W = 48
TILE_H = 64

FAMILIES = ("diamond", "cross", "weave")


def _seed_bits(seed: str) -> int:
    return zlib.crc32(seed.encode("utf-8"))


def family_for(seed: str) -> str:
    """Which motif family this brand wears — stable per name."""

    return FAMILIES[_seed_bits(seed) % len(FAMILIES)]


def _zigzag(y_base: float, amplitude: float, up_first: bool) -> str:
    points = []
    step = 6
    for i in range(0, TILE_W + 1, step):
        high = (i // step) % 2 == (0 if up_first else 1)
        points.append(f"{i},{y_base - amplitude if high else y_base}")
    return f'<polyline points="{" ".join(points)}" fill="none"/>'


def _diamond(cx: float, cy: float, r: float, filled: bool = False) -> str:
    d = f"M{cx},{cy - r} L{cx + r},{cy} L{cx},{cy + r} L{cx - r},{cy} Z"
    cls = ' class="f"' if filled else ""
    return f'<path d="{d}"{cls}/>'


def _tile_motifs(family: str, variant: int) -> str:
    cx, cy = TILE_W / 2, TILE_H / 2
    parts: list[str] = [
        # top and bottom rules + zigzags — the band's frame
        f'<line x1="0" y1="2.5" x2="{TILE_W}" y2="2.5"/>',
        f'<line x1="0" y1="{TILE_H - 2.5}" x2="{TILE_W}" y2="{TILE_H - 2.5}"/>',
        _zigzag(9, 3, variant % 2 == 0),
        _zigzag(TILE_H - 6, 3, variant % 2 == 1),
    ]

    if family == "diamond":
        parts += [
            _diamond(cx, cy, 15),
            _diamond(cx, cy, 9),
            _diamond(cx, cy, 3, filled=True),
            # seam motifs — halves on both edges complete across tiles
            _diamond(0, cy, 3, filled=True),
            _diamond(TILE_W, cy, 3, filled=True),
        ]
    elif family == "cross":
        parts += [
            _diamond(cx, cy, 15),
            f'<line x1="{cx - 8}" y1="{cy - 8}" x2="{cx + 8}" y2="{cy + 8}"/>',
            f'<line x1="{cx + 8}" y1="{cy - 8}" x2="{cx - 8}" y2="{cy + 8}"/>',
            f'<rect x="{cx - 2.5}" y="{cy - 2.5}" width="5" height="5" class="f"/>',
            _diamond(0, cy, 4),
            _diamond(TILE_W, cy, 4),
        ]
    else:  # weave
        parts += [
            _diamond(cx, cy, 14),
            _diamond(cx, cy, 14 - 4.5),
            f'<line x1="0" y1="{cy}" x2="{cx - 16}" y2="{cy}"/>',
            f'<line x1="{cx + 16}" y1="{cy}" x2="{TILE_W}" y2="{cy}"/>',
            f'<rect x="{cx - 2}" y="{cy - 2}" width="4" height="4" class="f"/>',
        ]
    return "".join(parts)


def border_band_svg(
    fg: str,
    *,
    seed: str,
    width: int = 960,
    height: int = TILE_H,
    opacity: float = 1.0,
) -> str:
    """A repeating border band, `width`×`height`, drawn in `fg`."""

    bits = _seed_bits(seed)
    family = family_for(seed)
    tile = _tile_motifs(family, bits >> 3)
    pid = f"band-{bits & 0xFFFF:x}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="brand pattern">'
        f"<style>#{pid} line,#{pid} polyline,#{pid} path,#{pid} rect"
        f"{{stroke:{fg};stroke-width:2;fill:none}}"
        f"#{pid} .f{{fill:{fg};stroke:none}}</style>"
        f'<defs><pattern id="{pid}" width="{TILE_W}" height="{TILE_H}" '
        f'patternUnits="userSpaceOnUse"><g id="{pid}">{tile}</g></pattern></defs>'
        f'<rect width="{width}" height="{height}" fill="url(#{pid})" opacity="{opacity}"/>'
        "</svg>"
    )


def pattern_data_uri(
    fg: str, *, seed: str, width: int = 960, height: int = TILE_H, opacity: float = 1.0
) -> str:
    """The band as a data URI for self-contained HTML rendering."""

    svg = border_band_svg(fg, seed=seed, width=width, height=height, opacity=opacity)
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"
