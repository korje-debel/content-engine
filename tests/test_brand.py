"""The brand studio — identity store, completeness meter, and the book."""

from __future__ import annotations

from pathlib import Path

from content_engine import service
from content_engine.brand import BrandIdentity, Tenet, load_identity, save_identity
from content_engine.workspace import scaffold

IDENTITY = {
    "archetypes": {"caregiver": 70, "hero": 30},
    "archetype_name": "The Caregiver-Hero",
    "archetype_meaning": "Protects the founder's story, then fights for it.",
    "personality": ["Warm", "Grounded", "Craft-first", "Confident"],
    "vision": "Every founder ships with an office behind them.",
    "purpose": "Make company-building a craft anyone can practice.",
    "mission": "Deliver departments, not documents.",
    "values": [
        {"name": "Craft", "line": "Detail, quality, thoughtful execution."},
        {"name": "Warm hospitality", "line": "Every interaction feels human."},
    ],
    "essence": "Hope, put to work.",
    "descriptor": "Digital departments for founders.",
    "tagline": "Companies are made of departments.",
    "tagline_note": "Campaigns and covers only — never beside the logo.",
    "tenets": [
        {
            "name": "Trustworthy",
            "line": "We keep the promise before we make the next one.",
            "verbal_tips": ["Plain sentences", "No hype words"],
            "visual_tips": ["Generous whitespace", "One accent, used rarely"],
        },
        {"name": "Hopeful", "line": "Tesfa means hope."},
        {"name": "Grounded", "line": "Evidence before adjectives."},
    ],
    "everyday_name": "Nimbus",
    "never_names": ["Nimbus AI Technologies PLC", "NIMBUS"],
    "voice_tones": [
        {"name": "Warm", "rule": "Genuine welcome, not scripted friendliness."},
        {"name": "Concise", "rule": "Every line earns its place."},
    ],
    "say_example": "Welcome to an office that remembers you.",
    "avoid_note": "Generic hype, forced luxury language, buzzwords.",
    "voice_do": ["Speak founder-to-founder"],
    "voice_dont": ["Corporate throat-clearing"],
    "imagery_essence": "Warm, human, crafted — real founders at work.",
    "imagery_rules": ["Warm directional light", "Show details of craft"],
}


def workspace(tmp_path) -> str:
    scaffold(tmp_path / "co", "Nimbus AI")
    return str(tmp_path / "co")


def test_identity_round_trip(tmp_path):
    brand = tmp_path / "brand"
    saved = save_identity(
        brand,
        BrandIdentity(
            archetypes={"sage": 100},
            tenets=[Tenet(name="Calm", line="Never shouts.")],
            everyday_name="Nimbus",
        ),
    )
    assert saved.updated  # stamped on save
    loaded = load_identity(brand)
    assert loaded is not None
    assert loaded.archetypes == {"sage": 100}
    assert loaded.tenets[0].name == "Calm"


def test_put_identity_merges_partial_updates(tmp_path):
    ws = workspace(tmp_path)
    service.put_brand_identity(ws, {"tenets": IDENTITY["tenets"]})
    out = service.put_brand_identity(ws, {"voice_do": ["Be direct"], "voice_dont": ["Buzzwords"]})
    # The earlier chapter survives the later partial save.
    assert len(out["identity"]["tenets"]) == 3
    assert out["identity"]["voice_do"] == ["Be direct"]


def test_completeness_meter_rises(tmp_path):
    ws = workspace(tmp_path)
    empty = service.get_brand_identity(ws)
    assert empty["identity"] is None
    assert empty["parts"]["tenets"] is False

    out = service.put_brand_identity(ws, IDENTITY)
    assert out["parts"]["tenets"] is True
    assert out["parts"]["archetypes"] is True
    assert out["parts"]["voice"] is True
    assert out["parts"]["name_rules"] is True
    assert out["parts"]["book"] is False  # not rendered yet
    assert out["completeness"] > empty["completeness"]


def test_brand_book_preview_renders_the_system(tmp_path):
    ws = workspace(tmp_path)
    service.put_brand_identity(ws, IDENTITY)
    out = service.render_brand_book(ws, preview=True)
    html = Path(out["output_path"]).read_text(encoding="utf-8")
    assert "Brand Guidelines" in html
    assert "What&rsquo;s inside" in html  # table of contents
    assert "The Caregiver-Hero" in html  # the NAMED archetype
    assert "Every founder ships" in html  # vision spread
    assert "Hope, put to work." in html  # essence page
    assert ":Trustworthy" in html  # tenet page, Digaf-style colon
    assert "Genuine welcome" in html  # voice tones
    assert "Nimbus AI Technologies PLC" in html  # the never-list
    assert "CMYK" in html  # print values on the palette cards
    assert "60 / 30 / 10" in html  # usage ratio
    assert "Extended palette" in html  # tints & shades
    assert "ሰላም" in html  # Ethiopic specimen is first-class
    assert "Type commandments" in html
    assert "data:image/svg+xml" in html  # the generative pattern band
    assert "Warm directional light" in html  # imagery brief
    assert "Letterhead" in html  # applications page
    assert "Consistency makes" in html  # close page
    # Book status endpoint sees the preview HTML but no PDF yet.
    book = service.get_brand_book(ws)
    assert book["html"] and book["pdf"] is None


def test_brand_book_survives_empty_identity(tmp_path):
    ws = workspace(tmp_path)
    out = service.render_brand_book(ws, preview=True)
    html = Path(out["output_path"]).read_text(encoding="utf-8")
    assert "Brand Guidelines" in html


def test_book_manifest_maps_filled_and_ghost_pages(tmp_path):
    ws = workspace(tmp_path)
    empty = {p["id"]: p for p in service.get_brand_book_manifest(ws)["pages"]}
    assert empty["palette"]["filled"] is True  # the theme always exists
    assert empty["about"]["filled"] is False  # identity not written yet
    assert empty["photography"]["future"] is True
    assert empty["stationery"]["filled"] is True  # touchpoints render in any theme

    service.put_brand_identity(ws, IDENTITY)
    full = {p["id"]: p for p in service.get_brand_book_manifest(ws)["pages"]}
    assert full["about"]["filled"] is True
    assert full["tenet-0"]["title"] == "Tenet: Trustworthy"
    assert "tenet-2" in full


def test_book_page_renders_real_and_ghost(tmp_path):
    ws = workspace(tmp_path)
    ghost = service.get_brand_book_page(ws, "about")["html"]
    assert "Ask the Design Director" in ghost  # a designed placeholder
    assert "Personality &amp; Archetype" in ghost

    service.put_brand_identity(ws, IDENTITY)
    real = service.get_brand_book_page(ws, "about")["html"]
    assert "The Caregiver-Hero" in real
    tenet = service.get_brand_book_page(ws, "tenet-0")["html"]
    assert ":Trustworthy" in tenet

    social = service.get_brand_book_page(ws, "social-kit")["html"]
    assert "Post frame" in social


def test_book_page_unknown_id_errors(tmp_path):
    from content_engine.errors import RenderError

    ws = workspace(tmp_path)
    try:
        service.get_brand_book_page(ws, "not-a-page")
        raise AssertionError("expected RenderError")
    except RenderError:
        pass


def test_touchpoint_builders_carry_the_system(tmp_path):
    from content_engine.brand import BrandIdentity
    from content_engine.renderers import touchpoints as tp
    from content_engine.theme.defaults import default_theme

    ctx = tp._make_ctx(
        "Nimbus AI",
        "AI for logistics",
        BrandIdentity.from_dict(IDENTITY),
        default_theme(),
        "",
    )
    letterhead = tp.letterhead_html(ctx)
    assert "Nimbus" in letterhead and "data:image/svg+xml" in letterhead
    card = tp.business_card_html(ctx)
    assert "Companies are made of departments." in card
    post = tp.social_post_html(ctx)
    assert "Welcome to an office that remembers you." in post
    sig = tp.email_signature_html(ctx)
    assert "<table" in sig  # email clients accept nothing better
    assert len(tp.TOUCHPOINTS) == 9


def test_pattern_is_deterministic():
    from content_engine.brand import border_band_svg

    one = border_band_svg("#4E3824", seed="Nimbus AI")
    two = border_band_svg("#4E3824", seed="Nimbus AI")
    other = border_band_svg("#4E3824", seed="Sheba Logistics")
    assert one == two  # same brand, same band, forever
    assert one != other  # a different brand wears a different band
    assert "<svg" in one and "pattern" in one


def test_brand_book_escapes_markup(tmp_path):
    ws = workspace(tmp_path)
    service.put_brand_identity(ws, {"everyday_name": "<script>alert(1)</script>"})
    out = service.render_brand_book(ws, preview=True)
    html = Path(out["output_path"]).read_text(encoding="utf-8")
    assert "<script>alert(1)</script>" not in html


def test_ethiopic_pairing_exists():
    from content_engine.theme.fonts import get_pairing

    pairing = get_pairing("ethiopic")
    assert pairing.name == "ethiopic"
    assert "Noto Sans Ethiopic" in pairing.display
