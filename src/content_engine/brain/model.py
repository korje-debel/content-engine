"""The fact model — the durable object every generator trusts.

A fact is a value plus provenance: where it came from, how confident we are, when
it was asserted, and how sensitive it is. When two sources disagree, the losing
assertion is retained under ``disputed_by`` rather than silently discarded.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from content_engine.errors import BrainError


class Confidence(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Visibility(StrEnum):
    """How sensitive a fact is. Ordered least → most restricted.

    A consumer declares the most-sensitive tier it may emit; it sees every fact
    at or below that tier. So a social post (``EXTERNAL_SAFE``) never sees an
    ``INTERNAL`` fact, but an internal doc sees everything.
    """

    EXTERNAL_SAFE = "external_safe"
    INVESTOR_ONLY = "investor_only"
    INTERNAL = "internal"

    @property
    def rank(self) -> int:
        return _VISIBILITY_RANK[self]


_VISIBILITY_RANK: dict[Visibility, int] = {
    Visibility.EXTERNAL_SAFE: 0,
    Visibility.INVESTOR_ONLY: 1,
    Visibility.INTERNAL: 2,
}


@dataclass(frozen=True)
class Assertion:
    """A value claimed by one source at one time (used for disputes)."""

    value: str
    source: str
    confidence: Confidence
    asserted: str  # ISO date, e.g. "2026-07-03" — always supplied by the caller

    def to_dict(self) -> dict[str, str]:
        return {
            "value": self.value,
            "source": self.source,
            "confidence": self.confidence.value,
            "asserted": self.asserted,
        }

    @staticmethod
    def from_dict(raw: dict) -> Assertion:
        return Assertion(
            value=str(raw["value"]),
            source=str(raw.get("source", "unknown")),
            confidence=Confidence(raw.get("confidence", "low")),
            asserted=str(raw.get("asserted", "")),
        )


@dataclass
class Fact:
    """A single known fact about the company, addressed by a dotted key."""

    key: str
    value: str
    source: str
    confidence: Confidence
    asserted: str
    visibility: Visibility
    disputed_by: list[Assertion] = field(default_factory=list)

    @property
    def is_disputed(self) -> bool:
        return bool(self.disputed_by)

    def to_dict(self) -> dict:
        d: dict = {
            "value": self.value,
            "source": self.source,
            "confidence": self.confidence.value,
            "asserted": self.asserted,
            "visibility": self.visibility.value,
        }
        if self.disputed_by:
            d["disputed_by"] = [a.to_dict() for a in self.disputed_by]
        return d

    @staticmethod
    def from_dict(key: str, raw: dict) -> Fact:
        return Fact(
            key=key,
            value=str(raw["value"]),
            source=str(raw.get("source", "unknown")),
            confidence=Confidence(raw.get("confidence", "low")),
            asserted=str(raw.get("asserted", "")),
            visibility=Visibility(raw.get("visibility", "internal")),
            disputed_by=[Assertion.from_dict(a) for a in raw.get("disputed_by", [])],
        )


def split_key(key: str) -> tuple[str, str]:
    """Split ``"market.size"`` into domain ``"market"`` and entry ``"size"``.

    The domain names the brain file; the entry is the key within it. Keys must
    contain at least one dot so every fact belongs to a domain.
    """

    key = key.strip()
    if "." not in key or key.startswith(".") or key.endswith("."):
        raise BrainError(f"Invalid fact key '{key}'. Keys must be dotted, e.g. 'market.size'.")
    domain, entry = key.split(".", 1)
    return domain, entry
