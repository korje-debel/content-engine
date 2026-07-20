"""Recipes — the document catalog, loaded from YAML data (not code).

A recipe declares a document: its category (for filing), the sections it has,
which brain facts feed each section, and how to draft them. Built-in recipes ship
as YAML under ``builtin_recipes/``; a workspace can add its own under
``<workspace>/recipes/``. Because they're data, a new linear document type is a
YAML file — no code change — and the definitions are language-neutral.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from content_engine.errors import RecipeError

_BUILTIN_DIR = Path(__file__).parent / "builtin_recipes"


@dataclass(frozen=True)
class SectionSpec:
    id: str
    title: str
    fact_keys: list[str]
    instruction: str
    #: Optional hint naming the library section kind/id this slot prefers —
    #: composition uses it to match a company's canonical sections.
    library: str = ""


@dataclass(frozen=True)
class Recipe:
    id: str
    type: str  # projector | collector | broadcaster | filler
    title: str
    category: str = "general"
    sections: list[SectionSpec] = field(default_factory=list)
    renderer: str = "markdown"

    def required_keys(self) -> list[str]:
        keys: list[str] = []
        for s in self.sections:
            for k in s.fact_keys:
                if k not in keys:
                    keys.append(k)
        return keys


def parse_recipe(raw: dict) -> Recipe:
    sections = [
        SectionSpec(
            id=str(s["id"]),
            title=str(s.get("title", s["id"].replace("_", " ").title())),
            fact_keys=list(s.get("facts", [])),
            instruction=str(s.get("instruction", "")),
            library=str(s.get("library", "")),
        )
        for s in raw.get("sections", [])
    ]
    return Recipe(
        id=str(raw["id"]),
        type=str(raw.get("type", "projector")),
        title=str(raw.get("title", raw["id"].replace("_", " ").title())),
        category=str(raw.get("category", "general")),
        sections=sections,
        renderer=str(raw.get("renderer", "markdown")),
    )


def load_recipe_dir(path: Path) -> dict[str, Recipe]:
    path = Path(path)
    recipes: dict[str, Recipe] = {}
    if not path.exists():
        return recipes
    for file in sorted(path.glob("*.yaml")):
        with file.open(encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
        if not raw.get("id"):
            raise RecipeError(f"Recipe file {file} is missing an 'id'.")
        recipes[str(raw["id"])] = parse_recipe(raw)
    return recipes


# Built-in catalog, loaded once at import.
RECIPES: dict[str, Recipe] = load_recipe_dir(_BUILTIN_DIR)


def get_recipe(recipe_id: str, catalog: dict[str, Recipe] | None = None) -> Recipe:
    catalog = catalog if catalog is not None else RECIPES
    try:
        return catalog[recipe_id]
    except KeyError as exc:
        available = ", ".join(sorted(catalog))
        raise RecipeError(f"Unknown recipe '{recipe_id}'. Available: {available}.") from exc


def list_recipes(catalog: dict[str, Recipe] | None = None) -> list[Recipe]:
    return list((catalog if catalog is not None else RECIPES).values())
