"""The Brain facade — the single object every generator reads from and that
intake and collectors write to.

Write semantics (``set``):

* **same value** (any source) → refresh provenance to the new assertion. This is
  corroboration, not a conflict.
* **same source, new value** → that source changed its mind; overwrite.
* **different source, different value** → a conflict. The existing fact is kept
  as primary and the incoming assertion is retained under ``disputed_by`` so
  nothing is lost. ``force=True`` promotes the incoming value and clears the
  dispute.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from content_engine.brain.advisor import StageReport, stage_report
from content_engine.brain.model import (
    Assertion,
    Confidence,
    Fact,
    Visibility,
    split_key,
)
from content_engine.brain.store import BrainStore


class SetResult(StrEnum):
    CREATED = "created"
    UPDATED = "updated"
    CONFIRMED = "confirmed"
    CONFLICT = "conflict"
    FORCED = "forced"


class Brain:
    def __init__(self, root: Path):
        self.store = BrainStore(Path(root))

    # ---- reads -------------------------------------------------------------

    def get(self, key: str) -> Fact | None:
        domain, entry = split_key(key)
        return self.store.load_domain(domain).get(entry)

    def all(self) -> list[Fact]:
        return sorted(self.store.load_all().values(), key=lambda f: f.key)

    def domain(self, name: str) -> list[Fact]:
        return sorted(self.store.load_domain(name).values(), key=lambda f: f.key)

    def keys(self) -> set[str]:
        return set(self.store.load_all().keys())

    def query(self, *, max_visibility: Visibility) -> list[Fact]:
        """Facts a consumer may emit — those at or below *max_visibility*."""

        limit = max_visibility.rank
        return [f for f in self.all() if f.visibility.rank <= limit]

    def conflicts(self) -> list[Fact]:
        return [f for f in self.all() if f.is_disputed]

    def status(self, stage: str) -> StageReport:
        return stage_report(self.keys(), stage)

    # ---- writes ------------------------------------------------------------

    def set(
        self,
        key: str,
        value: str,
        *,
        source: str,
        confidence: Confidence,
        asserted: str,
        visibility: Visibility,
        force: bool = False,
    ) -> SetResult:
        domain, entry = split_key(key)
        # Accept plain strings as well as enums, for a forgiving library API.
        confidence = Confidence(confidence)
        visibility = Visibility(visibility)

        facts = self.store.load_domain(domain)
        existing = facts.get(entry)

        result: SetResult
        if existing is None or force:
            facts[entry] = Fact(
                key=key,
                value=value,
                source=source,
                confidence=confidence,
                asserted=asserted,
                visibility=visibility,
            )
            result = SetResult.FORCED if existing is not None else SetResult.CREATED
        elif existing.value == value:
            existing.source = source
            existing.confidence = confidence
            existing.asserted = asserted
            existing.visibility = visibility
            result = SetResult.CONFIRMED
        elif existing.source == source:
            existing.value = value
            existing.confidence = confidence
            existing.asserted = asserted
            existing.visibility = visibility
            result = SetResult.UPDATED
        else:
            existing.disputed_by.append(
                Assertion(
                    value=value,
                    source=source,
                    confidence=confidence,
                    asserted=asserted,
                )
            )
            result = SetResult.CONFLICT

        self.store.save_domain(domain, facts)
        return result

    def resolve(self, key: str) -> bool:
        """Clear any dispute on *key*, keeping the current primary value."""

        domain, entry = split_key(key)
        facts = self.store.load_domain(domain)
        fact = facts.get(entry)
        if fact is None or not fact.disputed_by:
            return False
        fact.disputed_by = []
        self.store.save_domain(domain, facts)
        return True
