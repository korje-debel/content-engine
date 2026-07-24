"""Curated font pairings — the classiness lever, kept safe.

Each pairing names a display / body / label stack and a type-scale ratio. The
LLM (and humans) choose a pairing by name; they never invent font families —
that avoids silent fallbacks (the Artifact/CSP world blocks font CDNs) and
licensing risk. ``font_faces`` is the extension point: drop in an ``@font-face``
data-URI to embed an open display face for a given pairing. Today the pairings
use high-quality system stacks, which already read well.
"""

from __future__ import annotations

from dataclasses import dataclass

_SANS = '-apple-system, "Segoe UI", system-ui, "Helvetica Neue", Arial, sans-serif'
_SERIF = (
    '"Hoefler Text", "Iowan Old Style", "Palatino Linotype", '
    'Palatino, "Book Antiqua", Georgia, serif'
)
_GROTESQUE = '"Helvetica Neue", "Arial Nova", Arial, system-ui, sans-serif'
_MONO = '"SFMono-Regular", "Cascadia Code", "JetBrains Mono", Consolas, monospace'


@dataclass(frozen=True)
class FontPairing:
    name: str
    display: str
    body: str
    label: str
    scale: float  # modular type-scale ratio
    font_faces: str = ""  # @font-face data-URI CSS, when a face is embedded


#: Ge'ez-capable stack — Ethiopic glyphs render before any Latin fallback.
_ETHIOPIC = (
    '"Noto Sans Ethiopic", "Abyssinica SIL", Ebrima, Nyala, '
    '-apple-system, "Segoe UI", system-ui, Arial, sans-serif'
)

PAIRINGS: dict[str, FontPairing] = {
    "editorial-serif": FontPairing(
        "editorial-serif", display=_SERIF, body=_SERIF, label=_SANS, scale=1.25
    ),
    "consultancy": FontPairing("consultancy", display=_SERIF, body=_SANS, label=_SANS, scale=1.26),
    "modern-sans": FontPairing(
        "modern-sans", display=_GROTESQUE, body=_SANS, label=_SANS, scale=1.22
    ),
    "technical": FontPairing("technical", display=_GROTESQUE, body=_SANS, label=_MONO, scale=1.2),
    "ethiopic": FontPairing("ethiopic", display=_ETHIOPIC, body=_ETHIOPIC, label=_SANS, scale=1.22),
}

DEFAULT_PAIRING = "editorial-serif"


def get_pairing(name: str) -> FontPairing:
    return PAIRINGS.get(name, PAIRINGS[DEFAULT_PAIRING])
