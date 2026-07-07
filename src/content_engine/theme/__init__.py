"""Theme — the fluid vocabulary. Tokens as data, rendered to CSS variables."""

from content_engine.theme.build import build_theme, validate_theme
from content_engine.theme.css import theme_to_css
from content_engine.theme.defaults import default_theme
from content_engine.theme.fonts import PAIRINGS, FontPairing
from content_engine.theme.generate import generate_theme_spec
from content_engine.theme.load import (
    load_theme,
    save_theme_spec,
    theme_from_mapping,
    theme_to_yaml,
)
from content_engine.theme.model import Layout, Palette, Theme

__all__ = [
    "PAIRINGS",
    "FontPairing",
    "Layout",
    "Palette",
    "Theme",
    "build_theme",
    "default_theme",
    "generate_theme_spec",
    "load_theme",
    "save_theme_spec",
    "theme_from_mapping",
    "theme_to_css",
    "theme_to_yaml",
    "validate_theme",
]
