"""File-backed section library with bounded history.

Layout::

    library/
      company_profile.md                       # canonical section
      company_profile.history.yaml             # change log, newest first, max 10
      company_profile.versions/<stamp>.md      # prior bodies, pruned with history
      .archived/company_profile.md             # archived (never hard-deleted)

Every write snapshots the prior body first, then replaces the canonical file
atomically — same crash-safety contract as the brain store.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import yaml

from content_engine.errors import LibraryError
from content_engine.library.model import (
    VALID_ACTIONS,
    VALID_STATUSES,
    HistoryEntry,
    SectionRecord,
    utc_now_iso,
    validate_section_id,
)

MAX_HISTORY = 10


class LibraryStore:
    def __init__(self, root: Path):
        self.root = Path(root)

    # ── paths ────────────────────────────────────────────────────────────

    def _section_path(self, section_id: str) -> Path:
        return self.root / f"{section_id}.md"

    def _history_path(self, section_id: str) -> Path:
        return self.root / f"{section_id}.history.yaml"

    def _versions_dir(self, section_id: str) -> Path:
        return self.root / f"{section_id}.versions"

    def _archive_path(self, section_id: str) -> Path:
        return self.root / ".archived" / f"{section_id}.md"

    # ── reads ────────────────────────────────────────────────────────────

    def list(self) -> list[SectionRecord]:
        if not self.root.exists():
            return []
        records = []
        for path in sorted(self.root.glob("*.md")):
            records.append(SectionRecord.from_markdown(path.stem, path.read_text(encoding="utf-8")))
        return records

    def get(self, section_id: str) -> SectionRecord:
        validate_section_id(section_id)
        path = self._section_path(section_id)
        if not path.exists():
            raise LibraryError(f"No section {section_id!r} in the library.")
        return SectionRecord.from_markdown(section_id, path.read_text(encoding="utf-8"))

    def exists(self, section_id: str) -> bool:
        validate_section_id(section_id)
        return self._section_path(section_id).exists()

    def history(self, section_id: str) -> list[HistoryEntry]:
        validate_section_id(section_id)
        path = self._history_path(section_id)
        if not path.exists():
            return []
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return [HistoryEntry.from_dict(e) for e in raw.get("entries", [])]

    def snapshot_body(self, section_id: str, snapshot: str) -> str:
        """Read one prior body by its history ``snapshot`` reference."""

        validate_section_id(section_id)
        path = (self.root / snapshot).resolve()
        versions_dir = self._versions_dir(section_id).resolve()
        if not path.is_relative_to(versions_dir):
            raise LibraryError(f"Snapshot {snapshot!r} does not belong to {section_id!r}.")
        if not path.exists():
            raise LibraryError(f"Snapshot {snapshot!r} no longer exists (history is bounded).")
        return SectionRecord.from_markdown(section_id, path.read_text(encoding="utf-8")).body

    # ── writes ───────────────────────────────────────────────────────────

    def save(
        self,
        record: SectionRecord,
        *,
        summary: str,
        actor: str,
        action: str = "updated",
    ) -> SectionRecord:
        validate_section_id(record.id)
        if record.status not in VALID_STATUSES:
            raise LibraryError(
                f"Invalid status {record.status!r}: expected one of {', '.join(VALID_STATUSES)}."
            )
        if action not in VALID_ACTIONS:
            raise LibraryError(
                f"Invalid action {action!r}: expected one of {', '.join(VALID_ACTIONS)}."
            )
        if not record.body.strip():
            raise LibraryError("A section needs a body.")

        self.root.mkdir(parents=True, exist_ok=True)
        path = self._section_path(record.id)
        is_new = not path.exists()
        stamp = utc_now_iso()

        snapshot_ref: str | None = None
        if not is_new:
            snapshot_ref = self._snapshot(record.id, path)

        stamped = SectionRecord(
            id=record.id,
            kind=record.kind,
            title=record.title,
            body=record.body.strip(),
            facts=list(record.facts),
            status=record.status,
            updated=stamp,
        )
        _atomic_write(path, stamped.to_markdown())

        self._append_history(
            record.id,
            HistoryEntry(
                at=stamp,
                action="created" if is_new else action,
                summary=summary.strip() or ("Created" if is_new else "Updated"),
                actor=actor.strip() or "unknown",
                snapshot=snapshot_ref,
            ),
        )
        return stamped

    def restore(self, section_id: str, snapshot: str, *, actor: str) -> SectionRecord:
        current = self.get(section_id)
        body = self.snapshot_body(section_id, snapshot)
        restored = SectionRecord(
            id=current.id,
            kind=current.kind,
            title=current.title,
            body=body,
            facts=current.facts,
            status=current.status,
        )
        return self.save(
            restored,
            summary=f"Restored the version from {Path(snapshot).stem}",
            actor=actor,
            action="restored",
        )

    def archive(self, section_id: str, *, actor: str) -> None:
        """Move a section out of the active library. Content is kept — a
        document may still reference its snapshots."""

        validate_section_id(section_id)
        path = self._section_path(section_id)
        if not path.exists():
            raise LibraryError(f"No section {section_id!r} in the library.")
        target = self._archive_path(section_id)
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(path, target)
        self._append_history(
            section_id,
            HistoryEntry(
                at=utc_now_iso(),
                action="updated",
                summary="Archived",
                actor=actor.strip() or "unknown",
            ),
        )

    # ── internals ────────────────────────────────────────────────────────

    def _snapshot(self, section_id: str, path: Path) -> str:
        versions = self._versions_dir(section_id)
        versions.mkdir(parents=True, exist_ok=True)
        stamp = utc_now_iso().replace(":", "-")
        target = versions / f"{stamp}.md"
        counter = 1
        while target.exists():
            target = versions / f"{stamp}-{counter}.md"
            counter += 1
        _atomic_write(target, path.read_text(encoding="utf-8"))
        return f"{versions.name}/{target.name}"

    def _append_history(self, section_id: str, entry: HistoryEntry) -> None:
        entries = [entry, *self.history(section_id)]
        kept, dropped = entries[:MAX_HISTORY], entries[MAX_HISTORY:]

        for old in dropped:
            if old.snapshot:
                (self.root / old.snapshot).unlink(missing_ok=True)

        body = {"entries": [e.to_dict() for e in kept]}
        _atomic_write(
            self._history_path(section_id),
            yaml.safe_dump(body, sort_keys=False, allow_unicode=True),
        )


def _atomic_write(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
