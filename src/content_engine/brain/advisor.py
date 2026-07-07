"""The advisor — what a company at a given stage should know, and what's missing.

The roadmap maps each stage to the fact keys expected by then. Stages are
cumulative: ``pre_seed`` expects everything ``idea`` expects, plus more. This is
a sensible built-in default; a workspace can override it via engine.yaml later,
and module manifests will contribute their own required keys as generators land.
"""

from __future__ import annotations

from dataclasses import dataclass

# Cumulative is built in _expected_for(); each entry lists only what the stage adds.
_STAGE_ADDS: dict[str, list[str]] = {
    "idea": [
        "company.name",
        "company.tagline",
        "problem.headline",
        "solution.description",
        "market.target_customer",
    ],
    "pre_seed": [
        "company.stage",
        "team.founders",
        "traction.summary",
        "market.size",
        "fundraising.ask",
    ],
    "seed": [
        "business_model.pricing",
        "market.competition",
        "traction.metrics",
    ],
    "series_a": [
        "finance.revenue",
        "team.size",
    ],
}

_STAGE_ORDER = ["idea", "pre_seed", "seed", "series_a"]


@dataclass
class StageReport:
    stage: str
    expected: list[str]
    present: list[str]
    missing: list[str]

    @property
    def completeness(self) -> float:
        if not self.expected:
            return 1.0
        return len(self.present) / len(self.expected)


def known_stages() -> list[str]:
    return list(_STAGE_ORDER)


def expected_for(stage: str) -> list[str]:
    """All fact keys expected by *stage* (cumulative through prior stages)."""

    if stage not in _STAGE_ADDS:
        raise KeyError(f"Unknown stage '{stage}'. Known stages: {', '.join(_STAGE_ORDER)}.")
    keys: list[str] = []
    for s in _STAGE_ORDER:
        keys.extend(_STAGE_ADDS[s])
        if s == stage:
            break
    return keys


def stage_report(present_keys: set[str], stage: str) -> StageReport:
    expected = expected_for(stage)
    present = [k for k in expected if k in present_keys]
    missing = [k for k in expected if k not in present_keys]
    return StageReport(stage=stage, expected=expected, present=present, missing=missing)
