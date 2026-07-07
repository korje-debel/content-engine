"""Theme derivation, contrast safety, CSS emission, and workspace loading."""

from __future__ import annotations

from content_engine.theme import (
    build_theme,
    default_theme,
    load_theme,
    theme_to_css,
    validate_theme,
)
from content_engine.theme.color import contrast_ratio


def test_default_theme_is_legible():
    t = default_theme()
    assert contrast_ratio(t.light.ink, t.light.page) >= 7
    assert contrast_ratio(t.dark.ink, t.dark.page) >= 7
    assert validate_theme(t) == []


def test_derivation_produces_full_palette_from_seeds():
    t = build_theme(paper="#FFFFFF", ink="#101010", accent="#2222CC")
    for field in ("ground", "page", "ink", "ink2", "muted", "line", "accent", "accent_soft"):
        assert getattr(t.light, field)
        assert getattr(t.dark, field)


def test_low_contrast_accent_is_nudged():
    # A pale accent on white would be illegible; the builder must darken it.
    t = build_theme(paper="#FFFFFF", ink="#111111", accent="#BFE9DA")
    assert contrast_ratio(t.light.accent_ink, t.light.page) >= 3.0


def test_css_defines_both_themes():
    css = theme_to_css(default_theme())
    assert "--accent:" in css
    assert "prefers-color-scheme:dark" in css
    assert "[data-theme='dark']" in css and "[data-theme='light']" in css
    assert "--font-display:" in css


def test_workspace_loads_theme_from_yaml(tmp_path):
    brand = tmp_path / "brand"
    brand.mkdir()
    (brand / "theme.yaml").write_text(
        "palette: { paper: '#FFFFFF', ink: '#111111', accent: '#8A1538' }\n"
        "type: { pairing: consultancy }\n"
        "layout: { density: airy, radius: 6 }\n",
        encoding="utf-8",
    )
    theme = load_theme(brand)
    assert theme.fonts.name == "consultancy"
    assert theme.layout.density == "airy" and theme.layout.radius == 6


def test_missing_theme_falls_back_to_default(tmp_path):
    assert load_theme(tmp_path / "brand").mood == default_theme().mood
