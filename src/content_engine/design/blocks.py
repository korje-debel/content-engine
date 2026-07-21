"""The block registry — the baked design vocabulary.

Each block is a typed unit of layout the designer (LLM or deterministic
mapper) may place on a page. The registry is the contract: what props a block
takes, which surfaces it works on, and its capacity limits. Capacity is
validation, not vibes — "minimum text, generous whitespace" is enforced here,
so an overstuffed slide is rejected like a bad theme name.

The LLM never writes CSS or HTML. It emits block dicts; the deck renderer
owns every template and every pixel.
"""

from __future__ import annotations

ALL_SURFACES = ("deck", "document")

#: Text-ish blocks may pull content from a composed section instead of
#: carrying it inline: ``{"from": "section:<id>", "extract": "headline"}``.
CONTENT_SOURCED = ("hero-text", "heading", "prose", "bullets", "quote")

VALID_EXTRACTS = ("headline", "body", "first-paragraph")

#: Chart forms follow the data's job: magnitude → bar, change-over-time →
#: line/area, share-of-whole → donut (≤ 5 slices). Never dual-axis.
CHART_KINDS = ("bar", "line", "area", "donut")

BLOCKS: dict[str, dict] = {
    "kicker": {"required": {"text": str}, "optional": {}},
    "heading": {"required": {}, "optional": {"text": str}},
    "hero-text": {"required": {}, "optional": {"text": str}},
    "prose": {"required": {}, "optional": {"text": str}},
    "bullets": {"required": {}, "optional": {"items": list}, "max_items": 6},
    "quote": {"required": {}, "optional": {"text": str, "attribution": str}},
    "stat": {"required": {"value": str, "label": str}, "optional": {}},
    "stat-row": {"required": {"stats": list}, "optional": {}, "min_items": 2, "max_items": 4},
    "table": {"required": {"columns": list, "rows": list}, "optional": {}, "max_items": 8},
    "timeline": {"required": {"items": list}, "optional": {}, "min_items": 2, "max_items": 6},
    "chart": {
        "required": {"chart": str, "labels": list, "series": list},
        "optional": {"title": str},
        "max_series": 4,
        "max_labels": 12,
    },
    "image": {"required": {"src": str}, "optional": {"alt": str}},
    "logo-mark": {"required": {}, "optional": {}},
    "divider": {"required": {}, "optional": {}},
    "callout": {"required": {"text": str}, "optional": {"title": str}},
    "team-grid": {"required": {"members": list}, "optional": {}, "min_items": 2, "max_items": 8},
    "pricing-table": {"required": {"tiers": list}, "optional": {}, "min_items": 1, "max_items": 3},
}


def validate_block(block: dict, surface: str = "deck") -> list[str]:  # noqa: ARG001
    """Validate one block dict against the registry. Returns error strings."""

    errors: list[str] = []
    kind = block.get("type", "")
    spec = BLOCKS.get(kind)
    if spec is None:
        return [f"Unknown block type {kind!r}. Available: {', '.join(sorted(BLOCKS))}."]

    sourced = kind in CONTENT_SOURCED and isinstance(block.get("from"), str)
    if sourced:
        source = str(block["from"])
        if not source.startswith("section:") or len(source) <= len("section:"):
            errors.append(f"{kind}: 'from' must look like 'section:<id>', got {source!r}.")
        extract = block.get("extract", "body")
        if extract not in VALID_EXTRACTS:
            errors.append(f"{kind}: extract must be one of {', '.join(VALID_EXTRACTS)}.")

    for prop, checker in spec["required"].items():
        if prop not in block:
            if not sourced:
                errors.append(f"{kind}: missing required prop {prop!r}.")
        elif not isinstance(block[prop], checker):
            errors.append(f"{kind}: prop {prop!r} must be {checker.__name__}.")
    for prop, checker in spec["optional"].items():
        if prop in block and not isinstance(block[prop], checker):
            errors.append(f"{kind}: prop {prop!r} must be {checker.__name__}.")

    # Capacity — whitespace is part of the design.
    items = _countable(block, kind)
    if items is not None:
        low = spec.get("min_items")
        high = spec.get("max_items")
        if low is not None and len(items) < low:
            errors.append(f"{kind}: needs at least {low} items, got {len(items)}.")
        if high is not None and len(items) > high:
            errors.append(f"{kind}: holds at most {high} items, got {len(items)}.")

    if kind == "chart":
        if block.get("chart") not in CHART_KINDS:
            errors.append(f"chart: kind must be one of {', '.join(CHART_KINDS)}.")
        series = block.get("series", [])
        if isinstance(series, list):
            if len(series) > spec["max_series"]:
                errors.append(f"chart: at most {spec['max_series']} series.")
            for entry in series:
                if not isinstance(entry, dict) or "values" not in entry:
                    errors.append("chart: each series is {name, values}.")
                    break
        labels = block.get("labels", [])
        if isinstance(labels, list) and len(labels) > spec["max_labels"]:
            errors.append(f"chart: at most {spec['max_labels']} labels.")
        if block.get("chart") == "donut" and isinstance(labels, list) and len(labels) > 5:
            errors.append("chart: a donut holds at most 5 slices.")

    if kind == "image":
        src = str(block.get("src", ""))
        if src and not src.startswith("brand:"):
            errors.append("image: src must reference the brand bucket ('brand:<filename>').")

    return errors


def _countable(block: dict, kind: str) -> list | None:
    key = {
        "bullets": "items",
        "stat-row": "stats",
        "table": "rows",
        "timeline": "items",
        "team-grid": "members",
        "pricing-table": "tiers",
    }.get(kind)
    if key is None:
        return None
    value = block.get(key)
    return value if isinstance(value, list) else None
