"""The `ce` CLI — a thin shell over the library (content_engine.Workspace/Brain).

Every command resolves a workspace, calls the library, and renders the result.
No business logic lives here.
"""

from __future__ import annotations

import datetime
from pathlib import Path

import typer
import yaml
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from content_engine.brain import Confidence, SetResult, Visibility, known_stages
from content_engine.engine import ConflictProposal, Engine
from content_engine.errors import ContentEngineError
from content_engine.fact_descriptions import RESEARCHABLE, describe
from content_engine.llm.base import default_client
from content_engine.recipes import list_recipes
from content_engine.renderers.showcase import showcase_html
from content_engine.research.base import FactRequest, default_researcher
from content_engine.theme import (
    generate_theme_spec,
    save_theme_spec,
    theme_from_mapping,
    validate_theme,
)
from content_engine.workspace import Workspace, scaffold

app = typer.Typer(
    name="ce",
    help="A company brain plus generators that project it into documents.",
    no_args_is_help=True,
)
brain_app = typer.Typer(
    name="brain",
    help="Inspect and edit the company brain.",
    no_args_is_help=True,
)
app.add_typer(brain_app)

theme_app = typer.Typer(
    name="theme",
    help="Generate and edit the company's design theme.",
    no_args_is_help=True,
)
app.add_typer(theme_app)

console = Console()
err_console = Console(stderr=True)

# Reused option type: the workspace path, auto-discovered when omitted.
WorkspaceOpt = Path | None


def _load(workspace: WorkspaceOpt) -> Workspace:
    return Workspace.load(workspace)


def _today() -> str:
    return datetime.date.today().isoformat()


def _fail(exc: ContentEngineError) -> None:
    err_console.print(f"[red]error:[/red] {exc}")
    raise typer.Exit(code=exc.exit_code)


# --------------------------------------------------------------------------- init


@app.command()
def init(
    name: str = typer.Argument(..., help="Company name"),
    path: Path = typer.Option(Path("."), "--path", help="Where to create the workspace"),
) -> None:
    """Scaffold a new workspace (engine.yaml + brain/ + content/)."""

    target = (path / _slug(name)) if path == Path(".") else path
    try:
        config_path = scaffold(target, name)
    except ContentEngineError as exc:
        _fail(exc)
    console.print(
        Panel.fit(
            f"[green]Workspace created[/green]\n"
            f"{config_path}\n\n"
            f"Next:\n"
            f"  cd {config_path.parent}\n"
            f"  ce brain ask\n"
            f"  ce brain status",
            title="content-engine",
        )
    )


# --------------------------------------------------------------------------- brain set


@brain_app.command("set")
def brain_set(
    key: str = typer.Argument(..., help="Dotted fact key, e.g. market.size"),
    value: str = typer.Argument(..., help="The fact value"),
    source: str = typer.Option("founder", "--source", "-s", help="Where this came from"),
    confidence: Confidence = typer.Option(Confidence.HIGH, "--confidence", "-c"),
    visibility: Visibility = typer.Option(Visibility.INTERNAL, "--visibility"),
    force: bool = typer.Option(False, "--force", "-f", help="Overwrite, clearing any dispute"),
    workspace: WorkspaceOpt = typer.Option(None, "--workspace", "-w"),
) -> None:
    """Set or update a single fact (records provenance)."""

    try:
        ws = _load(workspace)
        result = ws.brain.set(
            key,
            value,
            source=source,
            confidence=confidence,
            asserted=_today(),
            visibility=visibility,
            force=force,
        )
    except ContentEngineError as exc:
        _fail(exc)

    if result is SetResult.CONFLICT:
        console.print(
            f"[yellow]conflict:[/yellow] {key} already holds a different value from another "
            f"source. Kept both — see [bold]ce brain conflicts[/bold]. Use --force to override."
        )
    else:
        console.print(f"[green]{result.value}:[/green] {key} = {value}")


# --------------------------------------------------------------------------- brain get / show


@brain_app.command("get")
def brain_get(
    key: str = typer.Argument(...),
    workspace: WorkspaceOpt = typer.Option(None, "--workspace", "-w"),
) -> None:
    """Show one fact with its provenance."""

    try:
        ws = _load(workspace)
        fact = ws.brain.get(key)
    except ContentEngineError as exc:
        _fail(exc)
    if fact is None:
        console.print(f"[dim]{key} is not set.[/dim]")
        raise typer.Exit(code=1)
    console.print(
        f"[bold]{fact.key}[/bold] = {fact.value}\n"
        f"  source: {fact.source} · confidence: {fact.confidence.value} · "
        f"asserted: {fact.asserted} · visibility: {fact.visibility.value}"
    )
    for a in fact.disputed_by:
        console.print(f"  [yellow]disputed:[/yellow] {a.value} (source: {a.source})")


@brain_app.command("show")
def brain_show(
    domain: str | None = typer.Argument(None, help="Limit to one domain, e.g. market"),
    workspace: WorkspaceOpt = typer.Option(None, "--workspace", "-w"),
) -> None:
    """List facts and where each came from."""

    try:
        ws = _load(workspace)
        facts = ws.brain.domain(domain) if domain else ws.brain.all()
    except ContentEngineError as exc:
        _fail(exc)

    if not facts:
        console.print("[dim]No facts yet. Add some with 'ce brain set' or 'ce brain ask'.[/dim]")
        return

    table = Table(title=f"Brain · {ws.name}")
    table.add_column("Key", style="cyan")
    table.add_column("Value")
    table.add_column("Source", style="dim")
    table.add_column("Conf.")
    table.add_column("Visibility", style="dim")
    for f in facts:
        key = f"{f.key} [yellow]!*[/yellow]" if f.is_disputed else f.key
        table.add_row(key, f.value, f.source, f.confidence.value, f.visibility.value)
    console.print(table)


# --------------------------------------------------------------------------- brain status


@brain_app.command("status")
def brain_status(
    stage: str | None = typer.Option(None, "--stage", help="Override the workspace stage"),
    workspace: WorkspaceOpt = typer.Option(None, "--workspace", "-w"),
) -> None:
    """Show completeness and gaps for the company's stage (the advisor)."""

    try:
        ws = _load(workspace)
        target_stage = stage or ws.stage
        if target_stage not in known_stages():
            console.print(
                f"[red]Unknown stage '{target_stage}'.[/red] Known: {', '.join(known_stages())}"
            )
            raise typer.Exit(code=1)
        report = ws.brain.status(target_stage)
    except ContentEngineError as exc:
        _fail(exc)

    pct = round(report.completeness * 100)
    console.print(
        f"[bold]{ws.name}[/bold] · stage [cyan]{report.stage}[/cyan] · "
        f"brain {pct}% complete ({len(report.present)}/{len(report.expected)})"
    )
    if report.missing:
        console.print("[yellow]Missing:[/yellow]")
        for key in report.missing:
            console.print(f"  · {key}")
    else:
        console.print("[green]All expected facts present for this stage.[/green]")


# --------------------------------------------------------------------------- brain conflicts


@brain_app.command("conflicts")
def brain_conflicts(
    workspace: WorkspaceOpt = typer.Option(None, "--workspace", "-w"),
) -> None:
    """List facts where sources disagree."""

    try:
        ws = _load(workspace)
        conflicts = ws.brain.conflicts()
    except ContentEngineError as exc:
        _fail(exc)

    if not conflicts:
        console.print("[green]No conflicts.[/green]")
        return
    for f in conflicts:
        console.print(f"[bold]{f.key}[/bold]")
        console.print(f"  [green]current:[/green] {f.value} (source: {f.source})")
        for a in f.disputed_by:
            console.print(f"  [yellow]disputed:[/yellow] {a.value} (source: {a.source})")
        console.print(f"  resolve with: [bold]ce brain set {f.key} <value> --force[/bold]")


# --------------------------------------------------------------------------- brain ask


@brain_app.command("ask")
def brain_ask(
    workspace: WorkspaceOpt = typer.Option(None, "--workspace", "-w"),
) -> None:
    """Guided intake — walk the workspace's questions and record answers."""

    try:
        ws = _load(workspace)
    except ContentEngineError as exc:
        _fail(exc)

    questions = ws.config.intake
    if not questions:
        console.print("[dim]No intake questions defined in engine.yaml.[/dim]")
        return

    console.print(f"[bold]Teaching the brain about {ws.name}[/bold] — press Enter to skip.\n")
    saved = 0
    for q in questions:
        existing = ws.brain.get(q.key)
        suffix = f" [dim](current: {existing.value})[/dim]" if existing else ""
        console.print(Panel(q.question + suffix, title=q.key, border_style="blue"))
        answer = typer.prompt("  answer", default="", show_default=False).strip()
        if not answer:
            continue
        ws.brain.set(
            q.key,
            answer,
            source="founder",
            confidence=Confidence.HIGH,
            asserted=_today(),
            visibility=q.visibility,
        )
        saved += 1
    console.print(f"\n[green]Saved {saved} fact(s).[/green] Run [bold]ce brain status[/bold].")


# --------------------------------------------------------------------------- recipes


@app.command()
def recipes() -> None:
    """List the document recipes you can generate."""

    table = Table(title="Recipes")
    table.add_column("ID", style="cyan")
    table.add_column("Type")
    table.add_column("Title")
    table.add_column("Sections", style="dim")
    for r in list_recipes():
        table.add_row(r.id, r.type, r.title, str(len(r.sections)))
    console.print(table)


# --------------------------------------------------------------------------- new


@app.command()
def new(
    recipe: str = typer.Option(..., "--recipe", "-r", help="Recipe id, e.g. investor_memo"),
    instance: str = typer.Option("default", "--instance", "-i", help="Name for parallel variants"),
    answers: Path | None = typer.Option(None, "--answers", help="YAML of key: value answers"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Non-interactive: auto-approve"),
    mock: bool = typer.Option(False, "--mock", help="Draft offline (no API key needed)"),
    provider: str | None = typer.Option(None, "--provider", help="anthropic | openrouter"),
    model: str | None = typer.Option(None, "--model", help="LLM model override"),
    fmt: str | None = typer.Option(None, "--format", "-f", help="html | markdown"),
    workspace: WorkspaceOpt = typer.Option(None, "--workspace", "-w"),
) -> None:
    """Generate a document: fill gaps, draft each section, review, render."""

    try:
        ws = _load(workspace)
        engine = Engine(ws, llm=default_client(model, mock=mock, provider=provider))
        r = engine.recipe(recipe)
    except ContentEngineError as exc:
        _fail(exc)

    try:
        # 1. Apply any answers file, then fill remaining gaps.
        if answers:
            for key, value in _load_answers(answers).items():
                engine.record_answer(key, str(value))
        _fill_gaps(engine, recipe, interactive=not yes)

        # 2. Draft → review → save each section.
        console.print(f"\n[bold]Drafting {r.title} for {ws.name}[/bold]\n")
        for spec in r.sections:
            _draft_and_review(engine, recipe, instance, spec.id, spec.title, interactive=not yes)

        # 3. Render.
        out = engine.render(recipe, instance, renderer=fmt)
    except ContentEngineError as exc:
        _fail(exc)
    missing = engine.missing_facts(recipe)
    body = f"[green]Document ready[/green]\n{out}"
    if missing:
        body += f"\n\n[yellow]Still [TBD] (add to the brain):[/yellow] {', '.join(missing)}"
    console.print(Panel.fit(body, title="Done"))


# --------------------------------------------------------------------------- render


@app.command()
def render(
    recipe: str = typer.Argument(..., help="Recipe id to re-render"),
    instance: str = typer.Argument("default"),
    renderer: str | None = typer.Option(None, "--renderer", help="markdown (default)"),
    workspace: WorkspaceOpt = typer.Option(None, "--workspace", "-w"),
) -> None:
    """Re-render saved sections (no LLM calls)."""

    try:
        ws = _load(workspace)
        out = Engine(ws).render(recipe, instance, renderer)
    except ContentEngineError as exc:
        _fail(exc)
    console.print(f"[green]Rendered[/green] {out}")


# --------------------------------------------------------------------------- theme


@theme_app.command("new")
def theme_new(
    describe_text: str = typer.Option(..., "--describe", "-d", help="The look you want"),
    company: str | None = typer.Option(None, "--company", help="Name to show in the preview"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Save without prompting"),
    mock: bool = typer.Option(False, "--mock", help="Offline (uses the default theme)"),
    provider: str | None = typer.Option(None, "--provider", help="anthropic | openrouter"),
    model: str | None = typer.Option(None, "--model", help="LLM model override"),
    workspace: WorkspaceOpt = typer.Option(None, "--workspace", "-w"),
) -> None:
    """Generate a design theme from a description; preview, refine, and save it."""

    try:
        ws = _load(workspace)
    except ContentEngineError as exc:
        _fail(exc)
    llm = default_client(model, mock=mock, provider=provider)

    spec = generate_theme_spec(describe_text, llm)
    while True:
        preview = _write_preview(ws, spec, company)
        _show_spec(spec, preview)
        if yes:
            break
        action = typer.prompt("  [s]ave / [r]efine / [c]ancel", default="s").lower().strip()
        if action.startswith("c"):
            console.print("[dim]Cancelled — theme not saved.[/dim]")
            return
        if action.startswith("r"):
            note = typer.prompt("  what to change")
            spec = generate_theme_spec(note, llm, current=spec)
            continue
        break

    path = save_theme_spec(ws.root / "brand", spec)
    ws._theme = None
    console.print(f"[green]Saved theme[/green] {path}")


@theme_app.command("show")
def theme_show(workspace: WorkspaceOpt = typer.Option(None, "--workspace", "-w")) -> None:
    """Print the workspace's current theme tokens."""

    try:
        ws = _load(workspace)
    except ContentEngineError as exc:
        _fail(exc)
    t = ws.theme
    console.print(f"[bold]{ws.name}[/bold] theme  [dim]{t.mood}[/dim]")
    console.print(
        f"  paper {t.light.page} · ink {t.light.ink} · accent {t.light.accent}\n"
        f"  type {t.fonts.name} · density {t.layout.density} · radius {t.layout.radius}px"
    )


@theme_app.command("preview")
def theme_preview(
    company: str | None = typer.Option(None, "--company"),
    workspace: WorkspaceOpt = typer.Option(None, "--workspace", "-w"),
) -> None:
    """Render a sample branded document with the current theme."""

    try:
        ws = _load(workspace)
    except ContentEngineError as exc:
        _fail(exc)
    path = ws.root / "brand" / "theme-preview.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(showcase_html(ws.theme, company or ws.name), encoding="utf-8")
    console.print(f"[green]Preview[/green] {path}")


def _write_preview(ws: Workspace, spec: dict, company: str | None) -> Path:
    theme = theme_from_mapping(spec)
    path = ws.root / "brand" / "theme-preview.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(showcase_html(theme, company or ws.name), encoding="utf-8")
    return path


def _show_spec(spec: dict, preview: Path) -> None:
    pal = spec["palette"]
    console.print(
        f"\n[bold]Theme[/bold] [dim]{spec.get('mood', '')}[/dim]\n"
        f"  paper {pal['paper']} · ink {pal['ink']} · accent {pal['accent']}\n"
        f"  type {spec['type']['pairing']} · density {spec['layout']['density']}"
    )
    for warn in validate_theme(theme_from_mapping(spec)):
        console.print(f"  [yellow]{warn}[/yellow]")
    console.print(f"  preview: [cyan]{preview}[/cyan]")


# --------------------------------------------------------------------------- research


@app.command()
def research(
    topic: str | None = typer.Option(None, "--topic", "-t", help="What to research"),
    fill: str | None = typer.Option(None, "--fill", help="Fact keys to fill (comma-separated)"),
    stage: str | None = typer.Option(None, "--stage", help="Stage whose gaps to research"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Non-interactive"),
    mock: bool = typer.Option(False, "--mock", help="Offline placeholder research"),
    model: str | None = typer.Option(None, "--model", help="LLM model override"),
    workspace: WorkspaceOpt = typer.Option(None, "--workspace", "-w"),
) -> None:
    """Search the web and fill missing facts (conflicts need your approval)."""

    try:
        ws = _load(workspace)
    except ContentEngineError as exc:
        _fail(exc)
    engine = Engine(ws)

    keys = _research_keys(engine, fill, stage or ws.stage)
    if not keys:
        console.print("[green]Nothing to research — no researchable gaps.[/green]")
        return
    requests = [FactRequest(k, describe(k)) for k in keys]
    topic = topic or _derive_topic(ws)

    console.print(f"[bold]Researching[/bold] {ws.name}")
    console.print(f"  topic: {topic}\n  fields: {', '.join(keys)}\n")
    try:
        outcome = engine.research(topic, requests, researcher=default_researcher(model, mock=mock))
    except ContentEngineError as exc:
        _fail(exc)

    for f in outcome.applied:
        console.print(f"  [green]filled[/green] {f.key} = {f.value}  [dim]({f.source})[/dim]")
    for f in outcome.corroborated:
        console.print(f"  [dim]confirmed {f.key} (already known)[/dim]")

    _resolve_conflicts(engine, outcome.conflicts, interactive=not yes)

    console.print(
        f"\n[green]Done.[/green] {len(outcome.applied)} filled, "
        f"{len(outcome.conflicts)} conflict(s). Review with [bold]ce brain status[/bold]."
    )


def _research_keys(engine: Engine, fill: str | None, stage: str) -> list[str]:
    if fill:
        return [k.strip() for k in fill.split(",") if k.strip()]
    # Default: researchable facts still missing for the stage.
    if stage not in known_stages():
        return []
    missing = engine.ws.brain.status(stage).missing
    return [k for k in missing if k in RESEARCHABLE]


def _derive_topic(ws: Workspace) -> str:
    bits = [ws.name]
    for key in ("company.tagline", "market.target_customer"):
        fact = ws.brain.get(key)
        if fact:
            bits.append(fact.value)
    return " — ".join(bits)


def _resolve_conflicts(
    engine: Engine, conflicts: list[ConflictProposal], *, interactive: bool
) -> None:
    for c in conflicts:
        console.print(
            f"\n[yellow]conflict[/yellow] {c.key}\n"
            f"  known:      {c.existing_value}\n"
            f"  researched: {c.researched.value}  [dim]({c.researched.source})[/dim]"
        )
        if not interactive:
            engine.record_dispute(c)
            console.print("  [dim]recorded as a dispute (resolve via ce brain conflicts)[/dim]")
            continue
        prompt = "  [k]eep known / [a]ccept researched / [d]ispute"
        action = typer.prompt(prompt, default="k").lower().strip()
        if action.startswith("a"):
            engine.accept_researched(c)
            console.print("  [green]accepted researched value[/green]")
        elif action.startswith("d"):
            engine.record_dispute(c)
            console.print("  [dim]recorded as a dispute[/dim]")
        else:
            console.print("  [dim]kept known value[/dim]")


# --------------------------------------------------------------------------- new helpers


def _load_answers(path: Path) -> dict:
    if not path.exists():
        console.print(f"[red]No answers file at {path}.[/red]")
        raise typer.Exit(code=1)
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        console.print(f"[red]{path} must be a YAML mapping of key: value.[/red]")
        raise typer.Exit(code=1)
    return data


def _fill_gaps(engine: Engine, recipe: str, *, interactive: bool) -> None:
    missing = engine.missing_facts(recipe)
    if not missing or not interactive:
        return
    console.print("[dim]A few facts are missing — Enter to skip (they'll show as [TBD]).[/dim]")
    for key in missing:
        answer = typer.prompt(f"  {key}", default="", show_default=False).strip()
        if answer:
            engine.record_answer(key, answer)


def _draft_and_review(
    engine: Engine, recipe: str, instance: str, section_id: str, title: str, *, interactive: bool
) -> None:
    notes: str | None = None
    while True:
        draft = engine.draft_section(recipe, section_id, notes=notes)
        if not interactive:
            draft.status = "approved"
            engine.save_section(recipe, instance, draft)
            console.print(f"  [green]drafted[/green] {title}")
            return
        console.print(Panel(draft.body, title=title, border_style="blue"))
        action = typer.prompt("  [a]pprove / [r]evise / [s]kip", default="a").lower().strip()
        if action.startswith("r"):
            notes = typer.prompt("  revision notes")
            continue
        draft.status = "skipped" if action.startswith("s") else "approved"
        engine.save_section(recipe, instance, draft)
        return


def _slug(text: str) -> str:
    import re

    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "workspace"


if __name__ == "__main__":
    app()
