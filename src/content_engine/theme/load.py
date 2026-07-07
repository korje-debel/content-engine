"""Load a theme from a workspace's brand/theme.yaml, falling back to the default.

The file is intentionally tiny — a few seed colours and two dials. Everything
else is derived. This is the same shape the LLM theme generator will emit.

    palette: { paper: "#F4F5F2", ink: "#171A18", accent: "#0E5A46" }
    type:    { pairing: editorial-serif }
    layout:  { density: comfortable, radius: 2 }
"""

from __future__ import annotations

from pathlib import Path

import yaml

from content_engine.errors import ConfigError
from content_engine.theme.build import build_theme
from content_engine.theme.defaults import default_theme
from content_engine.theme.model import Theme

THEME_FILENAME = "theme.yaml"


def theme_from_mapping(raw: dict) -> Theme:
    """Build a Theme from the compact seed mapping (theme.yaml / generator output)."""

    palette = raw.get("palette", {}) or {}
    type_ = raw.get("type", {}) or {}
    layout = raw.get("layout", {}) or {}
    return build_theme(
        paper=palette.get("paper", "#F4F5F2"),
        ink=palette.get("ink", "#171A18"),
        accent=palette.get("accent", "#0E5A46"),
        brass=palette.get("brass"),
        pairing=type_.get("pairing", "editorial-serif"),
        density=layout.get("density", "comfortable"),
        radius=int(layout.get("radius", 2)),
        mood=raw.get("mood", ""),
    )


def load_theme(brand_dir: Path) -> Theme:
    path = Path(brand_dir) / THEME_FILENAME
    if not path.exists():
        return default_theme()
    with path.open(encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    if not isinstance(raw, dict):
        raise ConfigError(f"{path} must be a YAML mapping.")
    try:
        return theme_from_mapping(raw)
    except (ValueError, TypeError) as exc:
        raise ConfigError(f"Invalid theme in {path}: {exc}") from exc


def save_theme_spec(brand_dir: Path, spec: dict) -> Path:
    """Write a theme seed mapping to brand/theme.yaml."""

    brand = Path(brand_dir)
    brand.mkdir(parents=True, exist_ok=True)
    path = brand / THEME_FILENAME
    path.write_text(yaml.safe_dump(spec, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return path


def theme_to_yaml(theme: Theme) -> str:
    """Serialise a theme back to the compact seed form (for `ce theme` later)."""

    data = {
        "mood": theme.mood,
        "palette": {
            "paper": theme.light.page,
            "ink": theme.light.ink,
            "accent": theme.light.accent,
            "brass": theme.light.brass,
        },
        "type": {"pairing": theme.fonts.name},
        "layout": {"density": theme.layout.density, "radius": theme.layout.radius},
    }
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
