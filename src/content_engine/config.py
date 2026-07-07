"""engine.yaml — the per-workspace config that replaces all hard-coded company data.

Phase 1 reads only what the brain needs: the company name, its current stage, and
an optional intake question list for ``ce brain ask``. Recipes, renderers, and
brand are declared here too and consumed by later phases; unknown keys are kept
verbatim on ``EngineConfig.raw`` so nothing is lost across versions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from content_engine.brain.model import Visibility
from content_engine.errors import ConfigError

CONFIG_FILENAME = "engine.yaml"
SUPPORTED_SCHEMA_VERSIONS = {1}


@dataclass
class IntakeQuestion:
    id: str
    question: str
    key: str  # dotted fact key this answer writes to
    visibility: Visibility = Visibility.EXTERNAL_SAFE
    required: bool = True


@dataclass
class EngineConfig:
    name: str
    stage: str
    intake: list[IntakeQuestion] = field(default_factory=list)
    raw: dict = field(default_factory=dict)


def load_config(path: Path) -> EngineConfig:
    """Load and lightly validate an engine.yaml file."""

    if not path.exists():
        raise ConfigError(f"No {CONFIG_FILENAME} at {path}.")
    with path.open(encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    if not isinstance(raw, dict):
        raise ConfigError(f"{path} must be a YAML mapping.")

    version = raw.get("schema_version", 1)
    if version not in SUPPORTED_SCHEMA_VERSIONS:
        raise ConfigError(
            f"Unsupported schema_version {version} in {path}. "
            f"Supported: {sorted(SUPPORTED_SCHEMA_VERSIONS)}."
        )

    name = raw.get("name")
    if not name or not isinstance(name, str):
        raise ConfigError(f"{path} is missing a top-level 'name'.")

    stage = str(raw.get("stage", "idea"))

    intake = [_parse_question(q, path) for q in _as_list(raw.get("intake", {}).get("base", []))]

    return EngineConfig(name=name, stage=stage, intake=intake, raw=raw)


def _as_list(value: object) -> list:
    return value if isinstance(value, list) else []


def _parse_question(raw: object, path: Path) -> IntakeQuestion:
    if not isinstance(raw, dict):
        raise ConfigError(f"Each intake question in {path} must be a mapping, got {raw!r}.")
    try:
        return IntakeQuestion(
            id=str(raw["id"]),
            question=str(raw["question"]),
            key=str(raw["key"]),
            visibility=Visibility(raw.get("visibility", "external_safe")),
            required=bool(raw.get("required", True)),
        )
    except KeyError as exc:
        raise ConfigError(f"Intake question in {path} missing field {exc}.") from exc
