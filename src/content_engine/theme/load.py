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


NAMED_THEME_RE = r"^[a-z0-9][a-z0-9_-]{0,40}$"


def resolve_theme(brand_dir: Path, name: str | None = None) -> Theme:
    """Resolve a theme by name: the workspace's own named theme
    (brand/themes/<name>.yaml) wins, then a built-in preset, then the
    company default (brand/theme.yaml), then the engine default."""

    from content_engine.theme.presets import get_preset

    brand = Path(brand_dir)
    if name:
        custom = brand / "themes" / f"{name}.yaml"
        if custom.exists():
            raw = yaml.safe_load(custom.read_text(encoding="utf-8")) or {}
            return theme_from_mapping(raw)
        preset = get_preset(name)
        if preset:
            return theme_from_mapping(preset)
    return load_theme(brand)


def save_named_theme(brand_dir: Path, name: str, spec: dict) -> Path:
    import re

    if not re.match(NAMED_THEME_RE, name):
        raise ConfigError(f"Invalid theme name {name!r}.")
    themes = Path(brand_dir) / "themes"
    themes.mkdir(parents=True, exist_ok=True)
    path = themes / f"{name}.yaml"
    path.write_text(yaml.safe_dump(spec, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return path


def list_workspace_themes(brand_dir: Path) -> list[dict]:
    themes = Path(brand_dir) / "themes"
    out: list[dict] = []
    if themes.exists():
        for path in sorted(themes.glob("*.yaml")):
            raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            out.append({"id": path.stem, "name": raw.get("name", path.stem.title()), **raw})
    return out


#: Logo lives beside the theme; first match wins.
LOGO_NAMES = ("logo.svg", "logo.png", "logo.jpg", "logo.jpeg", "logo.webp")

LOGO_MEDIA = {
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def find_logo(brand_dir: Path) -> Path | None:
    brand = Path(brand_dir)
    for candidate in LOGO_NAMES:
        path = brand / candidate
        if path.exists():
            return path
    return None


def logo_data_uri(brand_dir: Path) -> str:
    """The company logo as a data URI for self-contained rendering, or ""."""

    import base64

    path = find_logo(brand_dir)
    if not path:
        return ""
    media = LOGO_MEDIA.get(path.suffix.lower(), "application/octet-stream")
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{media};base64,{encoded}"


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
