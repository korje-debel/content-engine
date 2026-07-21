"""The design IR — the plan the designer writes and the renderer executes.

``design.yaml`` lives beside ``document.yaml`` in a document instance. It
records which surface the document wears (deck first; poster/flyer later),
an optional theme override, and the page/block tree. The LLM emits this —
validated, never trusted — and the engine renders it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from content_engine.design.blocks import validate_block
from content_engine.errors import ConfigError
from content_engine.fsutil import atomic_write
from content_engine.library.model import utc_now_iso

DESIGN_FILENAME = "design.yaml"

VALID_LAYOUTS = ("stack", "split", "columns", "grid")

SURFACES: dict[str, dict] = {
    "deck": {
        "width": 1280,
        "height": 720,
        "max_blocks_per_page": 4,
        "pdf_width": "13.333in",
        "pdf_height": "7.5in",
    },
}


@dataclass(frozen=True)
class DesignPage:
    layout: str = "stack"
    blocks: list[dict] = field(default_factory=list)
    #: Optional note shown in narration ("Putting your traction in a stat row").
    note: str = ""

    def to_dict(self) -> dict:
        body: dict = {"layout": self.layout, "blocks": self.blocks}
        if self.note:
            body["note"] = self.note
        return body

    @classmethod
    def from_dict(cls, body: dict) -> DesignPage:
        return cls(
            layout=str(body.get("layout", "stack")),
            blocks=list(body.get("blocks", [])),
            note=str(body.get("note", "")),
        )


@dataclass(frozen=True)
class DesignPlan:
    surface: str = "deck"
    theme: str = ""
    pages: list[DesignPage] = field(default_factory=list)
    updated: str = ""

    def to_dict(self) -> dict:
        return {
            "surface": self.surface,
            "theme": self.theme,
            "updated": self.updated,
            "pages": [p.to_dict() for p in self.pages],
        }

    @classmethod
    def from_dict(cls, body: dict) -> DesignPlan:
        return cls(
            surface=str(body.get("surface", "deck")),
            theme=str(body.get("theme", "")),
            updated=str(body.get("updated", "")),
            pages=[DesignPage.from_dict(p) for p in body.get("pages", [])],
        )


def validate_plan(plan: DesignPlan) -> list[str]:
    """Every reason this plan can't render, or [] when it can."""

    errors: list[str] = []
    surface = SURFACES.get(plan.surface)
    if surface is None:
        return [f"Unknown surface {plan.surface!r}. Available: {', '.join(sorted(SURFACES))}."]
    if not plan.pages:
        errors.append("A plan needs at least one page.")
    for i, page in enumerate(plan.pages, start=1):
        if page.layout not in VALID_LAYOUTS:
            errors.append(f"Page {i}: unknown layout {page.layout!r}.")
        if not page.blocks:
            errors.append(f"Page {i}: has no blocks.")
        if len(page.blocks) > surface["max_blocks_per_page"]:
            errors.append(
                f"Page {i}: {len(page.blocks)} blocks — a {plan.surface} page holds "
                f"at most {surface['max_blocks_per_page']}. Whitespace is the design."
            )
        for block in page.blocks:
            if not isinstance(block, dict):
                errors.append(f"Page {i}: blocks must be mappings.")
                continue
            errors.extend(f"Page {i}: {e}" for e in validate_block(block, plan.surface))
    return errors


def design_path(instance_dir: Path) -> Path:
    return instance_dir / DESIGN_FILENAME


def load_design(instance_dir: Path) -> DesignPlan | None:
    path = design_path(instance_dir)
    if not path.exists():
        return None
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return DesignPlan.from_dict(raw)


def save_design(instance_dir: Path, plan: DesignPlan) -> DesignPlan:
    errors = validate_plan(plan)
    if errors:
        raise ConfigError("Invalid design plan: " + " ".join(errors))
    instance_dir.mkdir(parents=True, exist_ok=True)
    stamped = DesignPlan(
        surface=plan.surface, theme=plan.theme, pages=plan.pages, updated=utc_now_iso()
    )
    atomic_write(
        design_path(instance_dir),
        yaml.safe_dump(stamped.to_dict(), sort_keys=False, allow_unicode=True),
    )
    return stamped
