"""Service layer — plain functions returning JSON-serialisable results.

This is the shared core the MCP server (and any other front end) wraps. Each
function loads a workspace and calls the library, exactly like the CLI does, but
returns dicts instead of printing. Keeping this separate means the MCP surface is
thin and fully testable without an MCP client.
"""

from __future__ import annotations

from pathlib import Path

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
    theme: str | None = None,
) -> dict:
    """Assemble the branded document from previously saved sections."""

    ws = Workspace.load(workspace)
    engine = Engine(ws)
    output = engine.render(recipe, instance, format, theme=theme)
    return {"recipe": recipe, "instance": instance, "output_path": str(output)}


def preview_document(
    workspace: str,
    recipe: str,
    instance: str = "default",
    theme: str | None = None,
) -> dict:
    """Render an HTML preview at a fixed path — restyle as many times as you
    like without minting new document versions."""

    ws = Workspace.load(workspace)
    engine = Engine(ws)
    output = engine.render(recipe, instance, "html", theme=theme, basename="preview")
    return {
        "recipe": recipe,
        "instance": instance,
        "theme": theme or "",
        "output_path": str(output),
    }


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


# ── the deck surface ────────────────────────────────────────────────────────


def design_deck(
    workspace: str,
    recipe: str,
    instance: str = "default",
    mock: bool = False,
    guidance: str = "",
) -> dict:
    """Run the designer over the composed document; save + return the plan."""

    ws = Workspace.load(workspace)
    engine = Engine(ws, llm=default_client(mock=mock))
    plan = engine.design_deck(recipe, instance, guidance=guidance)
    return {"recipe": recipe, "instance": instance, "plan": plan.to_dict()}


def get_deck_design(workspace: str, recipe: str, instance: str = "default") -> dict:
    ws = Workspace.load(workspace)
    engine = Engine(ws)
    plan = engine.get_design(recipe, instance)
    return {"recipe": recipe, "instance": instance, "plan": plan.to_dict() if plan else None}


def render_deck(
    workspace: str,
    recipe: str,
    instance: str = "default",
    format: str = "pdf",
    theme: str | None = None,
    preview: bool = False,
) -> dict:
    """Render the designed deck. Preview renders HTML at a fixed path —
    restyle freely without minting versions."""

    ws = Workspace.load(workspace)
    engine = Engine(ws)
    if preview:
        output = engine.render_deck(recipe, instance, "html", theme=theme, basename="deck-preview")
    else:
        output = engine.render_deck(recipe, instance, format, theme=theme)
    return {
        "recipe": recipe,
        "instance": instance,
        "theme": theme or "",
        "output_path": str(output),
    }


# ── brand ───────────────────────────────────────────────────────────────────


def get_brand(workspace: str) -> dict:
    """The company's design system: default theme seed, logo, named themes."""

    from dataclasses import asdict

    import yaml

    from content_engine.theme import find_logo, list_workspace_themes, load_theme, theme_to_yaml
    from content_engine.theme.load import LOGO_MEDIA

    ws = Workspace.load(workspace)
    brand = ws.root / "brand"
    theme = load_theme(brand)
    logo = find_logo(brand)
    return {
        "theme": yaml.safe_load(theme_to_yaml(theme)),
        "mood": theme.mood,
        "logo": (
            {"filename": logo.name, "media": LOGO_MEDIA.get(logo.suffix.lower(), "")}
            if logo
            else None
        ),
        "themes": list_workspace_themes(brand),
        # The full derived system — what the seeds become. A brand kit is a
        # system you can see, not four pickers.
        "derived": {
            "light": asdict(theme.light),
            "dark": asdict(theme.dark),
            "fonts": {
                "name": theme.fonts.name,
                "display": theme.fonts.display,
                "body": theme.fonts.body,
                "label": theme.fonts.label,
                "scale": theme.fonts.scale,
            },
            "layout": {"density": theme.layout.density, "radius": theme.layout.radius},
        },
    }


def put_brand_theme(workspace: str, spec: dict) -> dict:
    """Set the company default theme (brand/theme.yaml) from a seed mapping."""

    ws = Workspace.load(workspace)
    theme_from_mapping(spec)  # validates it builds before we persist
    save_theme_spec(ws.root / "brand", spec)
    return {"saved": True, "spec": spec}


def put_brand_logo(workspace: str, filename: str, content_base64: str) -> dict:
    """Store the company logo (upload only — no research). Replaces any prior
    logo regardless of extension so ``find_logo`` stays unambiguous."""

    import base64
    import binascii
    from pathlib import Path

    from content_engine.errors import ConfigError
    from content_engine.theme.load import LOGO_MEDIA, LOGO_NAMES

    suffix = Path(filename).suffix.lower()
    if suffix not in LOGO_MEDIA:
        raise ConfigError(f"Unsupported logo type {suffix!r}; use one of {sorted(LOGO_MEDIA)}.")
    try:
        blob = base64.b64decode(content_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ConfigError("Logo content must be valid base64.") from exc
    if not blob:
        raise ConfigError("Logo content is empty.")
    if len(blob) > 2 * 1024 * 1024:
        raise ConfigError("Logo too large (2 MB max).")

    ws = Workspace.load(workspace)
    brand = ws.root / "brand"
    brand.mkdir(parents=True, exist_ok=True)
    for name in LOGO_NAMES:
        existing = brand / name
        if existing.exists():
            existing.unlink()
    path = brand / f"logo{suffix}"
    path.write_bytes(blob)
    return {"saved": True, "filename": path.name, "bytes": len(blob)}


def list_themes(workspace: str) -> dict:
    """Everything the style picker shows: built-in presets plus this
    workspace's own named themes. Each entry carries its seed (palette,
    pairing, layout) so the UI can paint swatches without another call."""

    from content_engine.theme import list_presets, list_workspace_themes

    ws = Workspace.load(workspace)
    return {
        "presets": list_presets(),
        "workspace": list_workspace_themes(ws.root / "brand"),
    }


def save_workspace_theme(workspace: str, name: str, spec: dict) -> dict:
    """Save a named theme into the workspace wardrobe (brand/themes/<name>.yaml)."""

    from content_engine.theme import save_named_theme

    ws = Workspace.load(workspace)
    theme_from_mapping(spec)  # validates it builds before we persist
    save_named_theme(ws.root / "brand", name, spec)
    return {"saved": True, "id": name}


# ── brand studio: identity + the guideline book ─────────────────────────────

BOOK_BASENAME = "brand-guideline"


def _book_paths(brand: Path) -> dict[str, Path]:
    book_dir = brand / "book"
    return {
        "dir": book_dir,
        "pdf": book_dir / f"{BOOK_BASENAME}.pdf",
        "html": book_dir / f"{BOOK_BASENAME}.html",
    }


def get_brand_identity(workspace: str) -> dict:
    """The verbal identity plus the studio's completeness meter."""

    from content_engine.brand import brand_completeness, load_identity
    from content_engine.theme import find_logo

    ws = Workspace.load(workspace)
    brand = ws.root / "brand"
    identity = load_identity(brand)
    return {
        "identity": identity.to_dict() if identity else None,
        **brand_completeness(
            brand,
            has_logo=find_logo(brand) is not None,
            has_book=_book_paths(brand)["pdf"].exists(),
        ),
    }


def put_brand_identity(workspace: str, identity: dict) -> dict:
    """Save the verbal identity (archetypes, tenets, name rules, voice).

    Partial updates merge over what is already stored, so the studio chat
    can lock one chapter at a time."""

    from content_engine.brand import BrandIdentity, brand_completeness, load_identity, save_identity
    from content_engine.theme import find_logo

    ws = Workspace.load(workspace)
    brand = ws.root / "brand"
    current = load_identity(brand)
    merged = {**(current.to_dict() if current else {}), **identity}
    saved = save_identity(brand, BrandIdentity.from_dict(merged))
    return {
        "saved": True,
        "identity": saved.to_dict(),
        **brand_completeness(
            brand,
            has_logo=find_logo(brand) is not None,
            has_book=_book_paths(brand)["pdf"].exists(),
        ),
    }


def _book_inputs(ws) -> dict:  # noqa: ANN001 — Workspace
    """Everything the book builders need, gathered once."""

    from content_engine.brand import load_identity
    from content_engine.theme import load_theme, logo_data_uri

    brand = ws.root / "brand"
    tagline = ""
    fact = ws.brain.get("company.tagline")
    if fact is not None:
        tagline = fact.value
    return {
        "company": ws.name,
        "tagline": tagline,
        "identity": load_identity(brand),
        "theme": load_theme(brand),
        "logo": logo_data_uri(brand),
    }


def get_brand_book_manifest(workspace: str) -> dict:
    """The master page map with per-page filled/ghost status — the wall."""

    from content_engine.renderers.brandbook import book_manifest

    ws = Workspace.load(workspace)
    return {"pages": book_manifest(**_book_inputs(ws))}


def get_brand_book_page(workspace: str, page_id: str) -> dict:
    """One page of the book as standalone HTML — real if filled, ghost if not."""

    from content_engine.renderers.brandbook import render_book_page

    ws = Workspace.load(workspace)
    return {"id": page_id, "html": render_book_page(**_book_inputs(ws), page_id=page_id)}


def render_brand_book(workspace: str, format: str = "pdf", preview: bool = False) -> dict:
    """Render the full guideline book from the stored system — identity,
    derived theme, and the real logo. Preview writes HTML only."""

    from content_engine.renderers.brandbook import brand_book_to_pdf, build_brand_book_html

    ws = Workspace.load(workspace)
    brand = ws.root / "brand"
    paths = _book_paths(brand)
    paths["dir"].mkdir(parents=True, exist_ok=True)

    page_html = build_brand_book_html(**_book_inputs(ws))
    paths["html"].write_text(page_html, encoding="utf-8")
    if preview or format == "html":
        return {"format": "html", "output_path": str(paths["html"])}
    brand_book_to_pdf(page_html, paths["pdf"])
    return {"format": "pdf", "output_path": str(paths["pdf"])}


def render_brand_touchpoints(workspace: str) -> dict:
    """Render every touchpoint asset (stationery, social kit, banners,
    presentation cover) from the current system into brand/touchpoints/."""

    from content_engine.renderers.touchpoints import render_touchpoints

    ws = Workspace.load(workspace)
    out_dir = ws.root / "brand" / "touchpoints"
    files = render_touchpoints(out_dir, **_book_inputs(ws))
    return {"rendered": True, "files": files}


def get_brand_touchpoints(workspace: str) -> dict:
    """The touchpoint files that exist, with paths the file proxy can stream."""

    ws = Workspace.load(workspace)
    out_dir = ws.root / "brand" / "touchpoints"
    files = []
    if out_dir.exists():
        for path in sorted(out_dir.iterdir()):
            if path.is_file():
                files.append({"filename": path.name, "path": str(path)})
    return {"files": files}


def get_brand_book(workspace: str) -> dict:
    """Where the rendered book lives, if it exists yet."""

    ws = Workspace.load(workspace)
    paths = _book_paths(ws.root / "brand")
    return {
        "pdf": str(paths["pdf"]) if paths["pdf"].exists() else None,
        "html": str(paths["html"]) if paths["html"].exists() else None,
    }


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


# ── composition ─────────────────────────────────────────────────────────────


def _resolved_dict(r) -> dict:
    return {
        "id": r.id,
        "title": r.title,
        "body": r.body,
        "mode": r.mode,
        "from": r.source,
        "forked_from": r.forked_from,
        "core_updated": r.core_updated,
        "missing": r.missing,
    }


def get_document(workspace: str, recipe: str, instance: str = "default") -> dict:
    """The composition manifest plus fully resolved sections, or
    manifest=None for a legacy instance."""

    from content_engine.engine import Engine

    ws = Workspace.load(workspace)
    engine = Engine(ws)
    engine.recipe(recipe)
    manifest = engine.manifest(recipe, instance)
    if manifest is None:
        return {"recipe": recipe, "instance": instance, "manifest": None, "sections": []}
    resolved = engine.resolved_document(recipe, instance) or []
    return {
        "recipe": recipe,
        "instance": instance,
        "manifest": manifest.to_dict(),
        "sections": [_resolved_dict(r) for r in resolved],
    }


def put_document(
    workspace: str,
    recipe: str,
    instance: str,
    manifest: dict,
) -> dict:
    """Create or replace the composition manifest for a document instance."""

    from content_engine.composition import DocumentManifest, save_manifest
    from content_engine.engine import Engine

    ws = Workspace.load(workspace)
    engine = Engine(ws)
    engine.recipe(recipe)
    parsed = DocumentManifest.from_dict(manifest)
    saved = save_manifest(engine.instance_dir(recipe, instance), parsed)
    return {"recipe": recipe, "instance": instance, "manifest": saved.to_dict()}


def override_section(
    workspace: str,
    recipe: str,
    instance: str,
    section_id: str,
    body: str,
    title: str | None = None,
) -> dict:
    """Fork a linked section for this document only: write the body into the
    instance and flip the manifest entry to overridden. The library core is
    untouched."""

    from content_engine.composition import ManifestSection, replace_section, save_manifest
    from content_engine.engine import Engine
    from content_engine.errors import LibraryError
    from content_engine.modules import SectionDraft

    ws = Workspace.load(workspace)
    engine = Engine(ws)
    manifest = engine.manifest(recipe, instance)
    if manifest is None:
        raise LibraryError("This document has no composition manifest.")
    entry = manifest.section(section_id)
    if entry is None:
        raise LibraryError(f"No section {section_id!r} in this document.")

    forked_from = ""
    if entry.library_id and ws.library.exists(entry.library_id):
        forked_from = ws.library.get(entry.library_id).updated

    draft_title = title or entry.title or section_id.replace("_", " ").title()
    engine.save_section(
        recipe,
        instance,
        SectionDraft(section_id=section_id, title=draft_title, body=body, status="approved"),
    )
    updated = ManifestSection(
        id=entry.id,
        source=entry.source,
        mode="overridden" if entry.library_id else "local",
        title=entry.title,
        forked_from=forked_from,
    )
    save_manifest(engine.instance_dir(recipe, instance), replace_section(manifest, updated))
    return get_document(workspace, recipe, instance)


def promote_section(
    workspace: str,
    recipe: str,
    instance: str,
    section_id: str,
    summary: str = "",
    actor: str = "founder",
) -> dict:
    """Push an overridden section body back into the library core (a new
    library version) and relink the document to it."""

    from content_engine.composition import ManifestSection, replace_section, save_manifest
    from content_engine.engine import Engine
    from content_engine.errors import LibraryError
    from content_engine.library.model import SectionRecord

    ws = Workspace.load(workspace)
    engine = Engine(ws)
    manifest = engine.manifest(recipe, instance)
    if manifest is None:
        raise LibraryError("This document has no composition manifest.")
    entry = manifest.section(section_id)
    if entry is None or not entry.library_id:
        raise LibraryError(f"Section {section_id!r} is not linked to a library section.")
    if entry.mode != "overridden":
        raise LibraryError(f"Section {section_id!r} has no override to promote.")

    bodies = engine._local_bodies(recipe, instance)
    if section_id not in bodies:
        raise LibraryError(f"Section {section_id!r} has no local body to promote.")
    local_title, local_body = bodies[section_id]

    core = ws.library.get(entry.library_id)
    ws.library.save(
        SectionRecord(
            id=core.id,
            kind=core.kind,
            title=core.title,
            body=local_body,
            facts=core.facts,
            status=core.status,
        ),
        summary=summary or f"Promoted from document {recipe}/{instance}",
        actor=actor,
        action="promoted",
    )
    updated = ManifestSection(id=entry.id, source=entry.source, mode="linked", title=entry.title)
    save_manifest(engine.instance_dir(recipe, instance), replace_section(manifest, updated))
    return get_document(workspace, recipe, instance)


def relink_section(workspace: str, recipe: str, instance: str, section_id: str) -> dict:
    """Drop an override and snap the section back to the library core."""

    from content_engine.composition import ManifestSection, replace_section, save_manifest
    from content_engine.engine import Engine
    from content_engine.errors import LibraryError

    ws = Workspace.load(workspace)
    engine = Engine(ws)
    manifest = engine.manifest(recipe, instance)
    if manifest is None:
        raise LibraryError("This document has no composition manifest.")
    entry = manifest.section(section_id)
    if entry is None or not entry.library_id:
        raise LibraryError(f"Section {section_id!r} is not linked to a library section.")

    section_file = engine.instance_dir(recipe, instance) / "sections" / f"{section_id}.md"
    section_file.unlink(missing_ok=True)
    updated = ManifestSection(id=entry.id, source=entry.source, mode="linked", title=entry.title)
    save_manifest(engine.instance_dir(recipe, instance), replace_section(manifest, updated))
    return get_document(workspace, recipe, instance)


def get_compose_plan(workspace: str, recipe: str) -> dict:
    """Per template slot: why it exists, whether the library fills it, and
    which facts are missing — the agent proposes compositions from this."""

    from content_engine.composition import compose_plan
    from content_engine.engine import Engine

    ws = Workspace.load(workspace)
    engine = Engine(ws)
    spec = engine.recipe(recipe)
    return compose_plan(spec, ws.library, set(ws.brain.keys()))
