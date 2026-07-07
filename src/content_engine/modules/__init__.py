"""Modules — the swappable 'generate' step, one per machine type."""

from content_engine.modules.base import Module, SectionDraft
from content_engine.modules.projector import Projector

# Which module implements each recipe type. Grows as machine types land.
MODULES_BY_TYPE = {"projector": Projector}

__all__ = ["MODULES_BY_TYPE", "Module", "Projector", "SectionDraft"]
