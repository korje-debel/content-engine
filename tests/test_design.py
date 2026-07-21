"""D1 design layer — presets, named themes, per-document theme, logo, preview."""

from __future__ import annotations

import base64

import pytest
import yaml

from content_engine import service
from content_engine.composition import DocumentManifest, load_manifest, save_manifest
from content_engine.engine import Engine
from content_engine.errors import ConfigError
from content_engine.llm import MockClient
from content_engine.modules.base import SectionDraft
from content_engine.theme import (
    find_logo,
    get_preset,
    list_presets,
    logo_data_uri,
    resolve_theme,
    save_named_theme,
    theme_from_mapping,
)
from content_engine.workspace import Workspace, scaffold

# A 1×1 transparent PNG — the smallest real image we can upload.
PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
    "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)


def make_ws(tmp_path) -> Workspace:
    scaffold(tmp_path / "co", "Nimbus AI")
    return Workspace.load(tmp_path / "co")


# ── presets ─────────────────────────────────────────────────────────────────


def test_every_preset_builds_into_a_valid_theme():
    presets = list_presets()
    assert len(presets) >= 6
    for preset in presets:
        theme = theme_from_mapping(preset)
        assert theme.fonts.name  # pairing resolved


def test_get_preset_miss_is_none():
    assert get_preset("editorial") is not None
    assert get_preset("nope") is None


# ── resolve_theme precedence ────────────────────────────────────────────────


def test_resolve_theme_prefers_workspace_over_preset(tmp_path):
    ws = make_ws(tmp_path)
    brand = ws.root / "brand"
    # A workspace theme named like a built-in preset must shadow it.
    save_named_theme(
        brand,
        "editorial",
        {"palette": {"paper": "#FFFFFF", "ink": "#101010", "accent": "#CC2222"}},
    )
    assert (
        resolve_theme(brand, "editorial").light.accent
        != theme_from_mapping(get_preset("editorial")).light.accent
    )


def test_resolve_theme_falls_back_preset_then_default(tmp_path):
    ws = make_ws(tmp_path)
    brand = ws.root / "brand"
    boardroom = resolve_theme(brand, "boardroom")
    assert boardroom.fonts.name == "consultancy"
    # Unknown name → company default (scaffold's brand/theme.yaml or engine default).
    assert resolve_theme(brand, "does-not-exist").fonts.name
    assert resolve_theme(brand, None).fonts.name


def test_save_named_theme_rejects_bad_names(tmp_path):
    ws = make_ws(tmp_path)
    for bad in ("", "UPPER", "has space", "../escape", "a" * 60):
        with pytest.raises(ConfigError):
            save_named_theme(ws.root / "brand", bad, {"palette": {}})


# ── logo ────────────────────────────────────────────────────────────────────


def test_logo_roundtrip_and_replacement(tmp_path):
    ws = make_ws(tmp_path)
    brand = ws.root / "brand"
    assert find_logo(brand) is None
    assert logo_data_uri(brand) == ""

    out = service.put_brand_logo(str(ws.root), "mark.png", base64.b64encode(PNG_1PX).decode())
    assert out["filename"] == "logo.png"
    assert logo_data_uri(brand).startswith("data:image/png;base64,")

    # A new upload with a different extension replaces the old file entirely.
    svg = base64.b64encode(b"<svg xmlns='http://www.w3.org/2000/svg'/>").decode()
    service.put_brand_logo(str(ws.root), "logo.svg", svg)
    assert find_logo(brand).name == "logo.svg"
    assert not (brand / "logo.png").exists()


def test_logo_upload_rejects_bad_input(tmp_path):
    ws = make_ws(tmp_path)
    with pytest.raises(ConfigError):
        service.put_brand_logo(str(ws.root), "logo.gif", base64.b64encode(PNG_1PX).decode())
    with pytest.raises(ConfigError):
        service.put_brand_logo(str(ws.root), "logo.png", "not-base64!!!")
    with pytest.raises(ConfigError):
        service.put_brand_logo(str(ws.root), "logo.png", "")


# ── manifest theme ──────────────────────────────────────────────────────────


def test_manifest_theme_roundtrips(tmp_path):
    manifest = DocumentManifest(title="Memo", theme="boardroom")
    saved = save_manifest(tmp_path, manifest)
    assert saved.theme == "boardroom"
    loaded = load_manifest(tmp_path)
    assert loaded is not None and loaded.theme == "boardroom"
    raw = yaml.safe_load((tmp_path / "document.yaml").read_text())
    assert raw["theme"] == "boardroom"


# ── render + preview ────────────────────────────────────────────────────────


def _rendered_engine(tmp_path) -> Engine:
    ws = make_ws(tmp_path)
    engine = Engine(ws, llm=MockClient())
    engine.save_section(
        "investor_memo",
        "default",
        SectionDraft(section_id="opening", title="Opening", body="Hello world."),
    )
    return engine


def test_render_uses_requested_theme(tmp_path):
    engine = _rendered_engine(tmp_path)
    out = engine.render("investor_memo", "default", "html", theme="boardroom")
    html = out.read_text(encoding="utf-8")
    boardroom = theme_from_mapping(get_preset("boardroom"))
    assert boardroom.light.accent.lower() in html.lower()


def test_render_embeds_logo(tmp_path):
    engine = _rendered_engine(tmp_path)
    service.put_brand_logo(str(engine.ws.root), "logo.png", base64.b64encode(PNG_1PX).decode())
    html = engine.render("investor_memo", "default", "html").read_text(encoding="utf-8")
    assert 'class="logo"' in html and "data:image/png;base64," in html


def test_preview_is_fixed_path_no_version_pollution(tmp_path):
    engine = _rendered_engine(tmp_path)
    ws_path = str(engine.ws.root)
    first = service.preview_document(ws_path, "investor_memo", theme="modern")
    second = service.preview_document(ws_path, "investor_memo", theme="bold")
    assert first["output_path"] == second["output_path"]
    assert first["output_path"].endswith("preview.html")
    # A real render afterwards still starts at v1 — previews left no trace.
    real = engine.render("investor_memo", "default", "html")
    assert real.name == "investor_memo-v1.html"


# ── brand service ───────────────────────────────────────────────────────────


def test_get_brand_and_list_themes_shapes(tmp_path):
    ws = make_ws(tmp_path)
    service.save_workspace_theme(
        str(ws.root),
        "house",
        {"palette": {"paper": "#FFFFFF", "ink": "#101010", "accent": "#CC2222"}},
    )
    brand = service.get_brand(str(ws.root))
    assert brand["logo"] is None
    assert brand["theme"]["palette"]["paper"]
    assert any(t["id"] == "house" for t in brand["themes"])

    themes = service.list_themes(str(ws.root))
    assert any(p["id"] == "boardroom" for p in themes["presets"])
    assert any(t["id"] == "house" for t in themes["workspace"])


def test_put_brand_theme_validates_before_saving(tmp_path):
    ws = make_ws(tmp_path)
    spec = {
        "palette": {"paper": "#FFFFFF", "ink": "#151515", "accent": "#0F766E"},
        "type": {"pairing": "modern-sans"},
    }
    out = service.put_brand_theme(str(ws.root), spec)
    assert out["saved"] is True
    raw = yaml.safe_load((ws.root / "brand" / "theme.yaml").read_text())
    assert raw["type"]["pairing"] == "modern-sans"
