"""The design graph — blocks, IR, and the designer. See docs/design-graph.md."""

from content_engine.design.blocks import BLOCKS, validate_block
from content_engine.design.designer import auto_plan, design_deck_plan
from content_engine.design.ir import (
    DESIGN_FILENAME,
    SURFACES,
    DesignPage,
    DesignPlan,
    design_path,
    load_design,
    save_design,
    validate_plan,
)

__all__ = [
    "BLOCKS",
    "DESIGN_FILENAME",
    "DesignPage",
    "DesignPlan",
    "SURFACES",
    "auto_plan",
    "design_deck_plan",
    "design_path",
    "load_design",
    "save_design",
    "validate_block",
    "validate_plan",
]
