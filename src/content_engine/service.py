"""Service layer — plain functions returning JSON-serialisable results.

This is the shared core the MCP server (and any other front end) wraps. Each
function loads a workspace and calls the library, exactly like the CLI does, but
returns dicts instead of printing. Keeping this separate means the MCP surface is
thin and fully testable without an MCP client.
"""

from __future__ import annotations

from content_engine.brain import Confidence, Visibility
from content_engine.engine import Engine
from content_engine.fact_descriptions import RESEARCHABLE, describe
from content_engine.llm.base import default_client
from content_engine.recipes import list_recipes as _list_recipes
from content_engine.research.base import FactRequest, default_researcher
from content_engine.theme import generate_theme_spec, save_theme_spec, theme_from_mapping
from content_engine.workspace import Workspace, scaffold


def create_workspace(workspace: str, name: str) -> dict:
    """Scaffold a workspace for *name* at path *workspace* (idempotent)."""

    from pathlib import Path

    from content_engine.config import CONFIG_FILENAME

    root = Path(workspace)
    if (root / CONFIG_FILENAME).exists():
        return {"workspace": workspace, "created": False}
    scaffold(root, name)
    return {"workspace": workspace, "created": True}


def list_recipes() -> list[dict]:
    """List the document recipes that can be generated."""

    return [
        {"id": r.id, "title": r.title, "type": r.type, "category": r.category}
        for r in _list_recipes()
    ]


def recipe_detail(workspace: str, recipe: str) -> dict:
    """The section structure of a recipe plus, per section, which facts the
    brain already has and which it still needs — the data a document-canvas
    UI renders section slots and inline questions from."""

    ws = Workspace.load(workspace)
    engine = Engine(ws)
    spec = engine.recipe(recipe)

    sections = []
    for section in spec.sections:
        facts = []
        for key in section.fact_keys:
            fact = ws.brain.get(key)
            facts.append(
                {"key": key, "present": fact is not None, "value": fact.value if fact else None}
            )
        sections.append(
            {
                "id": section.id,
                "title": section.title,
                "instruction": section.instruction,
                "facts": facts,
            }
        )

    return {
        "id": spec.id,
        "title": spec.title,
        "category": spec.category,
        "renderer": spec.renderer,
        "sections": sections,
    }


def save_section(
    workspace: str,
    recipe: str,
    section_id: str,
    title: str,
    body: str,
    instance: str = "default",
    status: str = "approved",
) -> dict:
    """Persist one section body so a later render assembles it. Lets a
    consumer stream/edit sections itself and use the engine purely to typeset."""

    from content_engine.errors import RecipeError
    from content_engine.modules import SectionDraft

    if status not in ("drafted", "approved", "skipped"):
        raise RecipeError(f"Invalid section status {status!r}.")

    ws = Workspace.load(workspace)
    engine = Engine(ws)
    engine.recipe(recipe)  # validates the recipe exists
    draft = SectionDraft(section_id=section_id, title=title, body=body, status=status)
    path = engine.save_section(recipe, instance, draft)
    return {"recipe": recipe, "section": section_id, "saved": True, "path": str(path)}


def list_saved_sections(workspace: str, recipe: str, instance: str = "default") -> list[dict]:
    """Read back the saved sections of one document instance, in recipe order —
    the write path's missing other half."""

    ws = Workspace.load(workspace)
    engine = Engine(ws)
    return [
        {"id": d.section_id, "title": d.title, "status": d.status, "body": d.body}
        for d in engine.saved_sections(recipe, instance)
    ]


def render_document(
    workspace: str,
    recipe: str,
    instance: str = "default",
    format: str | None = None,
) -> dict:
    """Assemble the branded document from previously saved sections."""

    ws = Workspace.load(workspace)
    engine = Engine(ws)
    output = engine.render(recipe, instance, format)
    return {"recipe": recipe, "instance": instance, "output_path": str(output)}


def list_facts(workspace: str, domain: str | None = None) -> list[dict]:
    """List the company's known facts (optionally within one domain)."""

    brain = Workspace.load(workspace).brain
    facts = brain.domain(domain) if domain else brain.all()
    return [
        {
            "key": f.key,
            "value": f.value,
            "source": f.source,
            "confidence": f.confidence.value,
            "visibility": f.visibility.value,
            "disputed": f.is_disputed,
        }
        for f in facts
    ]


def set_fact(
    workspace: str,
    key: str,
    value: str,
    source: str = "founder",
    confidence: str = "high",
    visibility: str = "internal",
) -> dict:
    """Set or update one company fact (records provenance)."""

    import datetime

    ws = Workspace.load(workspace)
    result = ws.brain.set(
        key,
        value,
        source=source,
        confidence=Confidence(confidence),
        asserted=datetime.date.today().isoformat(),
        visibility=Visibility(visibility),
    )
    return {"key": key, "result": result.value}


def brain_status(workspace: str, stage: str | None = None) -> dict:
    """Report brain completeness and gaps for the company's stage."""

    ws = Workspace.load(workspace)
    report = ws.brain.status(stage or ws.stage)
    return {
        "stage": report.stage,
        "completeness": round(report.completeness, 2),
        "present": report.present,
        "missing": report.missing,
    }


def generate_document(
    workspace: str,
    recipe: str,
    format: str = "html",
    instance: str = "default",
    answers: dict[str, str] | None = None,
    mock: bool = False,
) -> dict:
    """Generate a document from the company brain and return the output path."""

    ws = Workspace.load(workspace)
    engine = Engine(ws, llm=default_client(mock=mock))
    result = engine.generate(recipe, instance=instance, answers=answers or {}, renderer=format)
    return {
        "recipe": recipe,
        "output_path": str(result.output_path),
        "sections": [s.section_id for s in result.sections],
        "missing_facts": result.missing_facts,
    }


def research(
    workspace: str, topic: str | None = None, fill: list[str] | None = None, mock: bool = False
) -> dict:
    """Web-research facts and auto-fill gaps (conflicts are returned, not written)."""

    ws = Workspace.load(workspace)
    engine = Engine(ws)
    keys = fill or [k for k in ws.brain.status(ws.stage).missing if k in RESEARCHABLE]
    if not keys:
        return {"filled": [], "conflicts": []}
    requests = [FactRequest(k, describe(k)) for k in keys]
    subject = topic or ws.name
    outcome = engine.research(subject, requests, researcher=default_researcher(mock=mock))
    return {
        "filled": [{"key": f.key, "value": f.value, "source": f.source} for f in outcome.applied],
        "conflicts": [
            {"key": c.key, "known": c.existing_value, "researched": c.researched.value}
            for c in outcome.conflicts
        ],
    }


def generate_theme(workspace: str, describe: str, save: bool = False, mock: bool = False) -> dict:
    """Generate a design theme from a description; optionally save it to the workspace."""

    ws = Workspace.load(workspace)
    spec = generate_theme_spec(describe, default_client(mock=mock))
    theme_from_mapping(spec)  # validates it builds
    if save:
        save_theme_spec(ws.root / "brand", spec)
    return {"spec": spec, "saved": save}


# ── section library ─────────────────────────────────────────────────────────


def _section_dict(record, excerpt_only: bool = False) -> dict:
    body = {
        "id": record.id,
        "kind": record.kind,
        "title": record.title,
        "facts": list(record.facts),
        "status": record.status,
        "updated": record.updated,
    }
    if excerpt_only:
        text = record.body.strip().replace("\n", " ")
        body["excerpt"] = text[:160] + ("…" if len(text) > 160 else "")
    else:
        body["body"] = record.body
    return body


def library_list(workspace: str) -> list[dict]:
    """Every canonical section: id, kind, title, status, updated, excerpt."""

    ws = Workspace.load(workspace)
    return [_section_dict(r, excerpt_only=True) for r in ws.library.list()]


def library_get(workspace: str, section_id: str) -> dict:
    """One section in full, with its bounded change history."""

    ws = Workspace.load(workspace)
    record = ws.library.get(section_id)
    history = [e.to_dict() for e in ws.library.history(section_id)]
    return {**_section_dict(record), "history": history}


def library_save(
    workspace: str,
    section_id: str,
    body: str,
    *,
    kind: str = "custom",
    title: str | None = None,
    facts: list[str] | None = None,
    status: str = "approved",
    summary: str = "",
    actor: str = "founder",
    action: str = "updated",
) -> dict:
    """Create or update a canonical section (snapshots the prior body)."""

    from content_engine.library.model import SectionRecord

    ws = Workspace.load(workspace)
    record = SectionRecord(
        id=section_id,
        kind=kind,
        title=title or section_id.replace("_", " ").title(),
        body=body,
        facts=facts or [],
        status=status,
    )
    saved = ws.library.save(record, summary=summary, actor=actor, action=action)
    return _section_dict(saved)


def library_history(workspace: str, section_id: str) -> list[dict]:
    """The bounded change log (newest first, max 10)."""

    ws = Workspace.load(workspace)
    return [e.to_dict() for e in ws.library.history(section_id)]


def library_restore(workspace: str, section_id: str, snapshot: str, actor: str = "founder") -> dict:
    """Roll a section back to a prior snapshot (itself a history entry)."""

    ws = Workspace.load(workspace)
    return _section_dict(ws.library.restore(section_id, snapshot, actor=actor))


def library_archive(workspace: str, section_id: str, actor: str = "founder") -> dict:
    """Archive a section out of the active library (content is kept)."""

    ws = Workspace.load(workspace)
    ws.library.archive(section_id, actor=actor)
    return {"id": section_id, "archived": True}
