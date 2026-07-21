"""Composition — a document is a combination of sections.

The manifest (``document.yaml`` inside a document instance) records which
sections a document is made of and where each one's content comes from:

    title: "Proposal — Acme Lodge"
    audience: "Acme Lodge, operations lead"
    context: "Follow-up after the site visit"
    sections:
      - id: profile
        from: "library:company_profile"
        mode: linked            # resolves from the library core at read time
      - id: pricing
        from: local
        mode: local             # authored for this document only
      - id: problem
        from: "library:the_problem"
        mode: overridden        # forked here; core untouched
        forked_from: "2026-07-18T10:12:00Z"

Modes:

- ``linked``      — body resolves from the library core; core edits flow in.
- ``overridden``  — this document forked the core into its own ``sections/``
                    file. ``forked_from`` remembers which core version, so a
                    UI can offer "the core changed since you forked".
- ``local``       — exists only in this document (``sections/`` file).

Documents without a manifest keep the legacy behavior everywhere — old
documents never migrate.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from content_engine.errors import LibraryError
from content_engine.fsutil import atomic_write
from content_engine.library.model import utc_now_iso
from content_engine.library.store import LibraryStore
from content_engine.recipes import Recipe

MANIFEST_FILENAME = "document.yaml"

VALID_MODES = ("linked", "overridden", "local")


@dataclass(frozen=True)
class ManifestSection:
    id: str
    source: str = "local"  # "local" | "library:<section_id>"
    mode: str = "local"
    title: str = ""
    forked_from: str = ""

    @property
    def library_id(self) -> str:
        return self.source.removeprefix("library:") if self.source.startswith("library:") else ""

    def to_dict(self) -> dict:
        body: dict = {"id": self.id, "from": self.source, "mode": self.mode}
        if self.title:
            body["title"] = self.title
        if self.forked_from:
            body["forked_from"] = self.forked_from
        return body

    @classmethod
    def from_dict(cls, body: dict) -> ManifestSection:
        mode = str(body.get("mode", "local"))
        if mode not in VALID_MODES:
            raise LibraryError(f"Invalid manifest section mode {mode!r}.")
        return cls(
            id=str(body["id"]),
            source=str(body.get("from", "local")),
            mode=mode,
            title=str(body.get("title", "")),
            forked_from=str(body.get("forked_from", "")),
        )


@dataclass(frozen=True)
class DocumentManifest:
    title: str = ""
    audience: str = ""
    context: str = ""
    #: Named theme this document wears (preset or workspace theme); "" =
    #: the company default (brand/theme.yaml).
    theme: str = ""
    sections: list[ManifestSection] = field(default_factory=list)
    updated: str = ""

    def section(self, section_id: str) -> ManifestSection | None:
        return next((s for s in self.sections if s.id == section_id), None)

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "audience": self.audience,
            "context": self.context,
            "theme": self.theme,
            "updated": self.updated,
            "sections": [s.to_dict() for s in self.sections],
        }

    @classmethod
    def from_dict(cls, body: dict) -> DocumentManifest:
        return cls(
            title=str(body.get("title", "")),
            audience=str(body.get("audience", "")),
            context=str(body.get("context", "")),
            theme=str(body.get("theme", "")),
            updated=str(body.get("updated", "")),
            sections=[ManifestSection.from_dict(s) for s in body.get("sections", [])],
        )


def manifest_path(instance_dir: Path) -> Path:
    return instance_dir / MANIFEST_FILENAME


def load_manifest(instance_dir: Path) -> DocumentManifest | None:
    """The manifest, or None for a legacy document that never had one."""

    path = manifest_path(instance_dir)
    if not path.exists():
        return None
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return DocumentManifest.from_dict(raw)


def save_manifest(instance_dir: Path, manifest: DocumentManifest) -> DocumentManifest:
    instance_dir.mkdir(parents=True, exist_ok=True)
    stamped = DocumentManifest(
        title=manifest.title,
        audience=manifest.audience,
        context=manifest.context,
        theme=manifest.theme,
        sections=manifest.sections,
        updated=utc_now_iso(),
    )
    atomic_write(
        manifest_path(instance_dir),
        yaml.safe_dump(stamped.to_dict(), sort_keys=False, allow_unicode=True),
    )
    return stamped


def replace_section(manifest: DocumentManifest, updated: ManifestSection) -> DocumentManifest:
    sections = [updated if s.id == updated.id else s for s in manifest.sections]
    if all(s.id != updated.id for s in sections):
        sections = [*sections, updated]
    return DocumentManifest(
        title=manifest.title,
        audience=manifest.audience,
        context=manifest.context,
        theme=manifest.theme,
        sections=sections,
        updated=manifest.updated,
    )


# ── resolution ──────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class ResolvedSection:
    id: str
    title: str
    body: str
    mode: str
    source: str
    forked_from: str = ""
    #: The library core's current ``updated`` stamp (linked/overridden) — a UI
    #: compares it against ``forked_from`` to offer "the core moved on".
    core_updated: str = ""
    missing: bool = False


def resolve_manifest(
    manifest: DocumentManifest,
    library: LibraryStore,
    local_bodies: dict[str, tuple[str, str]],
) -> list[ResolvedSection]:
    """Resolve every manifest section to its content, in manifest order.

    ``local_bodies`` maps section id → (title, body) for the instance's own
    ``sections/`` files (overridden + local content).
    """

    resolved: list[ResolvedSection] = []
    for section in manifest.sections:
        core_updated = ""
        if section.library_id and library.exists(section.library_id):
            core_updated = library.get(section.library_id).updated

        if section.mode == "linked":
            if section.library_id and library.exists(section.library_id):
                record = library.get(section.library_id)
                resolved.append(
                    ResolvedSection(
                        id=section.id,
                        title=section.title or record.title,
                        body=record.body,
                        mode="linked",
                        source=section.source,
                        core_updated=core_updated,
                    )
                )
            else:
                resolved.append(
                    ResolvedSection(
                        id=section.id,
                        title=section.title or section.id.replace("_", " ").title(),
                        body="",
                        mode="linked",
                        source=section.source,
                        missing=True,
                    )
                )
            continue

        title, body = local_bodies.get(
            section.id, (section.title or section.id.replace("_", " ").title(), "")
        )
        resolved.append(
            ResolvedSection(
                id=section.id,
                title=section.title or title,
                body=body,
                mode=section.mode,
                source=section.source,
                forked_from=section.forked_from,
                core_updated=core_updated,
                missing=not body,
            )
        )
    return resolved


# ── the compose plan ────────────────────────────────────────────────────────


@dataclass(frozen=True)
class PlanSlot:
    section_id: str
    title: str
    why: str
    library_match: str = ""
    match_via: str = ""  # "hint" | "id" | "kind"
    facts_present: list[str] = field(default_factory=list)
    facts_missing: list[str] = field(default_factory=list)


def match_library_section(spec_id: str, hint: str, library: LibraryStore) -> tuple[str, str]:
    """Find the library section a template slot should pull from.

    Precedence: the recipe's explicit ``library:`` hint (as id, then as kind) →
    a library section with the same id → one with the slot id as kind.
    Returns ``(section_id, matched_via)`` or ``("", "")``.
    """

    records = library.list()
    by_id = {r.id: r for r in records}

    if hint:
        if hint in by_id:
            return hint, "hint"
        for record in records:
            if record.kind == hint:
                return record.id, "hint"
    if spec_id in by_id:
        return spec_id, "id"
    for record in records:
        if record.kind == spec_id:
            return record.id, "kind"
    return "", ""


def compose_plan(recipe: Recipe, library: LibraryStore, known_fact_keys: set[str]) -> dict:
    """Everything an agent (or a template card) needs to propose a
    composition: per slot, why it exists, whether the library already fills
    it, and which facts are still missing. Plus the library sections the
    template doesn't claim — available to offer as extras."""

    slots: list[PlanSlot] = []
    claimed: set[str] = set()
    for spec in recipe.sections:
        match, via = match_library_section(spec.id, spec.library, library)
        if match:
            claimed.add(match)
        slots.append(
            PlanSlot(
                section_id=spec.id,
                title=spec.title,
                why=spec.instruction,
                library_match=match,
                match_via=via,
                facts_present=[k for k in spec.fact_keys if k in known_fact_keys],
                facts_missing=[k for k in spec.fact_keys if k not in known_fact_keys],
            )
        )

    extras = [
        {"id": r.id, "kind": r.kind, "title": r.title}
        for r in library.list()
        if r.id not in claimed
    ]

    return {
        "recipe": recipe.id,
        "title": recipe.title,
        "slots": [
            {
                "section_id": s.section_id,
                "title": s.title,
                "why": s.why,
                "library_match": s.library_match or None,
                "match_via": s.match_via or None,
                "facts_present": s.facts_present,
                "facts_missing": s.facts_missing,
            }
            for s in slots
        ],
        "extras": extras,
        "covered": sum(1 for s in slots if s.library_match),
        "total": len(slots),
    }
