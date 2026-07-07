"""Theme generation: parse valid LLM JSON, validate, and fall back safely."""

from __future__ import annotations

from content_engine.theme import theme_from_mapping
from content_engine.theme.generate import generate_theme_spec


class _Reply:
    def __init__(self, text: str):
        self.text = text

    def complete(self, system: str, user: str) -> str:
        return self.text


def test_valid_json_is_parsed_and_built():
    reply = _Reply(
        'Here you go: {"palette": {"paper": "#FFFFFF", "ink": "#0A0A0A", '
        '"accent": "#8A1538"}, "type": {"pairing": "consultancy"}, '
        '"layout": {"density": "airy", "radius": 5}}'
    )
    spec = generate_theme_spec("premium oxblood", reply)
    assert spec["palette"]["accent"] == "#8A1538"
    assert spec["type"]["pairing"] == "consultancy"
    assert spec["layout"]["density"] == "airy"
    # It must build into a real theme.
    theme = theme_from_mapping(spec)
    assert theme.fonts.name == "consultancy"


def test_unknown_pairing_falls_back():
    reply = _Reply('{"type": {"pairing": "comic-sans-deluxe"}, "palette": {}}')
    spec = generate_theme_spec("x", reply)
    assert spec["type"]["pairing"] == "editorial-serif"  # safe default


def test_garbage_output_uses_fallback():
    spec = generate_theme_spec("x", _Reply("no json here at all"))
    assert spec["palette"]["accent"]  # a usable default
    assert theme_from_mapping(spec)


def test_invalid_hex_is_replaced():
    reply = _Reply('{"palette": {"accent": "not-a-color", "paper": "#FFF", "ink": "#000"}}')
    spec = generate_theme_spec("x", reply)
    # The bad accent is swapped for the default; paper/ink normalise.
    assert spec["palette"]["accent"].startswith("#") and len(spec["palette"]["accent"]) == 7
