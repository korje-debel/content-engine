"""Section records and their Markdown front-matter representation.

A canonical section is one Markdown file::

    ---
    id: company_profile
    kind: profile
    title: Company Profile
    facts: [company.mission, company.vision]
    status: approved
    updated: "2026-07-18T10:12:00Z"
    ---
    <canonical body — no heading; renderers add headings>

``kind`` deliberately lives in front-matter, never in the path: file
locations must not be coupled to metadata (editing a recipe's ``category``
already orphans saved artifacts — the library must not repeat that).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime

import yaml

from content_engine.errors import LibraryError

SECTION_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")

#: Suggested kinds; free-form values are allowed so companies can grow their
#: own vocabulary, but these are what templates reference.
KNOWN_KINDS = (
    "profile",
    "problem",
    "solution",
    "market",
    "team",
    "traction",
    "pricing",
    "case_study",
    "custom",
)

VALID_STATUSES = ("draft", "approved")

VALID_ACTIONS = ("created", "updated", "promoted", "restored", "regenerated")


def validate_section_id(section_id: str) -> str:
    if not SECTION_ID_RE.match(section_id):
        raise LibraryError(
            f"Invalid section id {section_id!r}: use lowercase letters, digits, "
            "hyphens or underscores (max 64 chars)."
        )
    return section_id


def utc_now_iso() -> str:
    return datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class SectionRecord:
    id: str
    kind: str
    title: str
    body: str
    facts: list[str] = field(default_factory=list)
    status: str = "approved"
    updated: str = ""

    def to_markdown(self) -> str:
        meta = {
            "id": self.id,
            "kind": self.kind,
            "title": self.title,
            "facts": list(self.facts),
            "status": self.status,
            "updated": self.updated,
        }
        front = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True).strip()
        return f"---\n{front}\n---\n{self.body.strip()}\n"

    @classmethod
    def from_markdown(cls, section_id: str, text: str) -> SectionRecord:
        meta: dict = {}
        body = text
        if text.startswith("---\n"):
            end = text.find("\n---\n", 4)
            if end != -1:
                raw = text[4:end]
                body = text[end + 5 :]
                try:
                    meta = yaml.safe_load(raw) or {}
                except yaml.YAMLError as exc:
                    raise LibraryError(
                        f"Section {section_id!r} has unreadable front-matter: {exc}"
                    ) from exc
        return cls(
            id=str(meta.get("id", section_id)),
            kind=str(meta.get("kind", "custom")),
            title=str(meta.get("title", section_id.replace("_", " ").title())),
            body=body.strip(),
            facts=[str(k) for k in meta.get("facts", []) or []],
            status=str(meta.get("status", "approved")),
            updated=str(meta.get("updated", "")),
        )


@dataclass(frozen=True)
class HistoryEntry:
    at: str
    action: str
    summary: str
    actor: str
    snapshot: str | None = None

    def to_dict(self) -> dict:
        body: dict = {
            "at": self.at,
            "action": self.action,
            "summary": self.summary,
            "actor": self.actor,
        }
        if self.snapshot:
            body["snapshot"] = self.snapshot
        return body

    @classmethod
    def from_dict(cls, body: dict) -> HistoryEntry:
        return cls(
            at=str(body.get("at", "")),
            action=str(body.get("action", "updated")),
            summary=str(body.get("summary", "")),
            actor=str(body.get("actor", "unknown")),
            snapshot=body.get("snapshot"),
        )
