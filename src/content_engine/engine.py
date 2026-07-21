"""The Engine — turns brain facts into a rendered document.

Orchestration only: it reads the brain, drafts sections via a module, persists
them, and renders. It never prompts the user — interactive review lives in the
CLI, which calls the fine-grained methods (missing_facts, draft_section,
save_section, render). The non-interactive ``generate`` runs the whole flow for
scripts, CI, and tests.
"""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from content_engine import composition
from content_engine.brain import Confidence, Visibility
from content_engine.design import DesignPlan, load_design, save_design
from content_engine.design.designer import design_deck_plan
from content_engine.errors import ConfigError, RenderError
from content_engine.llm.base import LLMClient, default_client
from content_engine.modules import MODULES_BY_TYPE, Module, SectionDraft
from content_engine.recipes import RECIPES, Recipe, get_recipe, load_recipe_dir
from content_engine.renderers import AssembledDoc, RenderSection, get_renderer
from content_engine.research.base import FactRequest, ResearchedFact, WebResearcher
from content_engine.theme import logo_data_uri, resolve_theme
from content_engine.workspace import Workspace


@dataclass
class GenerateResult:
    recipe_id: str
    instance: str
    sections: list[SectionDraft]
    output_path: Path | None = None
    missing_facts: list[str] = field(default_factory=list)


@dataclass
class ConflictProposal:
    """A researched fact that contradicts a known one — needs human approval."""

    key: str
    existing_value: str
    existing_visibility: Visibility
    researched: ResearchedFact


@dataclass
class ResearchOutcome:
    applied: list[ResearchedFact] = field(default_factory=list)  # new gaps, written
    corroborated: list[ResearchedFact] = field(default_factory=list)  # already known, unchanged
    conflicts: list[ConflictProposal] = field(default_factory=list)  # need approval, not written


class Engine:
    def __init__(self, workspace: Workspace, llm: LLMClient | None = None):
        self.ws = workspace
        self.llm = llm or default_client()
        # Built-in recipes, overridden/extended by the workspace's own recipes/.
        self.catalog = {**RECIPES, **load_recipe_dir(self.ws.root / "recipes")}

    # ---- recipe / fact planning -------------------------------------------

    def recipe(self, recipe_id: str) -> Recipe:
        return get_recipe(recipe_id, self.catalog)

    def missing_facts(self, recipe_id: str) -> list[str]:
        known = self.ws.brain.keys()
        return [k for k in self.recipe(recipe_id).required_keys() if k not in known]

    def _facts_for(self, keys: list[str]) -> dict[str, str]:
        out: dict[str, str] = {}
        for key in keys:
            fact = self.ws.brain.get(key)
            if fact is not None:
                out[key] = fact.value
        return out

    def record_answer(
        self,
        key: str,
        value: str,
        *,
        asserted: str | None = None,
        visibility: Visibility = Visibility.EXTERNAL_SAFE,
    ) -> None:
        """Write a generation-time answer back into the brain (source: founder)."""

        self.ws.brain.set(
            key,
            value,
            source="founder",
            confidence=Confidence.HIGH,
            asserted=asserted or _today(),
            visibility=visibility,
        )

    # ---- drafting ----------------------------------------------------------

    def _module(self, recipe: Recipe) -> Module:
        cls = MODULES_BY_TYPE.get(recipe.type)
        if cls is None:
            raise NotImplementedError(f"No module for recipe type '{recipe.type}' yet.")
        return cls(self.llm)

    def draft_section(
        self, recipe_id: str, section_id: str, *, notes: str | None = None
    ) -> SectionDraft:
        recipe = self.recipe(recipe_id)
        spec = next((s for s in recipe.sections if s.id == section_id), None)
        if spec is None:
            raise KeyError(f"Recipe '{recipe_id}' has no section '{section_id}'.")
        facts = self._facts_for(spec.fact_keys)
        body = self._module(recipe).draft(spec, facts, recipe_title=recipe.title, notes=notes)
        return SectionDraft(
            section_id=spec.id,
            title=spec.title,
            body=body,
            status="drafted",
            facts_used=list(facts.keys()),
        )

    # ---- artifact persistence ---------------------------------------------

    def instance_dir(self, recipe_id: str, instance: str) -> Path:
        category = self.recipe(recipe_id).category
        return self.ws.root / "artifacts" / category / recipe_id / instance

    def save_section(self, recipe_id: str, instance: str, draft: SectionDraft) -> Path:
        sections = self.instance_dir(recipe_id, instance) / "sections"
        sections.mkdir(parents=True, exist_ok=True)
        path = sections / f"{draft.section_id}.md"
        front = {
            "section": draft.section_id,
            "recipe": recipe_id,
            "title": draft.title,
            "status": draft.status,
        }
        path.write_text(
            f"---\n{yaml.safe_dump(front, sort_keys=False)}---\n{draft.body.strip()}\n",
            encoding="utf-8",
        )
        return path

    def saved_sections(self, recipe_id: str, instance: str) -> list[SectionDraft]:
        recipe = self.recipe(recipe_id)
        sections_dir = self.instance_dir(recipe_id, instance) / "sections"
        drafts: list[SectionDraft] = []
        for spec in recipe.sections:  # preserve recipe order
            path = sections_dir / f"{spec.id}.md"
            if path.exists():
                drafts.append(_load_section(path))
        return drafts

    def _local_bodies(self, recipe_id: str, instance: str) -> dict[str, tuple[str, str]]:
        """Every non-skipped section file of an instance, by section id —
        composition needs them all, including ids outside the recipe."""

        sections_dir = self.instance_dir(recipe_id, instance) / "sections"
        bodies: dict[str, tuple[str, str]] = {}
        if sections_dir.exists():
            for path in sorted(sections_dir.glob("*.md")):
                draft = _load_section(path)
                if draft.status != "skipped":
                    bodies[draft.section_id] = (draft.title, draft.body)
        return bodies

    # ---- composition -------------------------------------------------------

    def manifest(self, recipe_id: str, instance: str) -> composition.DocumentManifest | None:
        return composition.load_manifest(self.instance_dir(recipe_id, instance))

    def resolved_document(
        self, recipe_id: str, instance: str
    ) -> list[composition.ResolvedSection] | None:
        """The composed document (manifest order, library-linked bodies pulled
        live), or None for a legacy instance without a manifest."""

        manifest = self.manifest(recipe_id, instance)
        if manifest is None:
            return None
        return composition.resolve_manifest(
            manifest, self.ws.library, self._local_bodies(recipe_id, instance)
        )

    # ---- rendering ---------------------------------------------------------

    def _render_drafts(self, recipe_id: str, instance: str) -> list[SectionDraft]:
        """The sections a render (document or deck) actually draws."""

        resolved = self.resolved_document(recipe_id, instance)
        if resolved is not None:
            # Composed document: manifest order, linked sections pulled from
            # the library at render time.
            return [
                SectionDraft(section_id=r.id, title=r.title, body=r.body, status="approved")
                for r in resolved
                if r.body and not r.missing
            ]
        # Legacy instance — original behavior, untouched.
        return [d for d in self.saved_sections(recipe_id, instance) if d.status != "skipped"]

    def render(
        self,
        recipe_id: str,
        instance: str = "default",
        renderer: str | None = None,
        theme: str | None = None,
        basename: str | None = None,
    ) -> Path:
        recipe = self.recipe(recipe_id)
        drafts = self._render_drafts(recipe_id, instance)
        brand_dir = self.ws.root / "brand"
        # Theme precedence: explicit request → the document's manifest → the
        # company default (brand/theme.yaml) → engine default.
        manifest = self.manifest(recipe_id, instance)
        theme_name = theme or (manifest.theme if manifest else "")
        resolved_theme = resolve_theme(brand_dir, theme_name or None)

        doc = AssembledDoc(
            company=self.ws.name,
            doc_title=recipe.title,
            subtitle=self._fact("company.tagline"),
            sections=[RenderSection(title=d.title, body=d.body) for d in drafts],
            meta=self._cover_meta(),
            logo=logo_data_uri(brand_dir),
        )
        r = get_renderer(renderer or recipe.renderer)
        out_dir = self.instance_dir(recipe_id, instance) / "output"
        # A fixed basename (previews) overwrites in place instead of minting
        # a new version — restyles never pollute the version history.
        return r.render(
            doc,
            resolved_theme,
            out_dir,
            basename=basename or self._next_basename(out_dir, recipe_id),
        )

    # ---- the deck surface --------------------------------------------------

    def design_deck(
        self, recipe_id: str, instance: str = "default", guidance: str = ""
    ) -> DesignPlan:
        """Have the designer map this document's sections into a deck plan
        (LLM with a deterministic fallback) and persist it as design.yaml."""

        recipe = self.recipe(recipe_id)
        drafts = self._render_drafts(recipe_id, instance)
        if not drafts:
            raise ConfigError("Nothing to design yet — draft the document first.")
        manifest = self.manifest(recipe_id, instance)
        plan = design_deck_plan(
            self.llm,
            self.ws.name,
            (manifest.title if manifest and manifest.title else recipe.title),
            manifest.audience if manifest else "",
            [(d.section_id, d.title, d.body) for d in drafts],
            guidance=guidance,
        )
        return save_design(self.instance_dir(recipe_id, instance), plan)

    def get_design(self, recipe_id: str, instance: str = "default") -> DesignPlan | None:
        return load_design(self.instance_dir(recipe_id, instance))

    def render_deck(
        self,
        recipe_id: str,
        instance: str = "default",
        fmt: str = "html",
        theme: str | None = None,
        basename: str | None = None,
    ) -> Path:
        from content_engine.renderers.deck import build_deck_html, deck_html_to_pdf
        from content_engine.theme.load import LOGO_MEDIA

        recipe = self.recipe(recipe_id)
        plan = self.get_design(recipe_id, instance)
        if plan is None:
            raise ConfigError("No deck design yet — design the deck first.")
        drafts = self._render_drafts(recipe_id, instance)
        sections = {d.section_id: (d.title, d.body) for d in drafts}
        manifest = self.manifest(recipe_id, instance)
        brand_dir = self.ws.root / "brand"
        theme_name = theme or plan.theme or (manifest.theme if manifest else "")
        resolved_theme = resolve_theme(brand_dir, theme_name or None)

        # Brand-bucket images resolve to data URIs here — the plan only ever
        # names files; the renderer only ever sees safe embedded bytes.
        import base64

        pages = []
        for page in plan.pages:
            blocks = []
            for block in page.blocks:
                if block.get("type") == "image":
                    name = str(block.get("src", "")).removeprefix("brand:")
                    path = brand_dir / "images" / Path(name).name
                    if path.exists():
                        media = LOGO_MEDIA.get(path.suffix.lower(), "image/png")
                        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
                        block = {**block, "_data_uri": f"data:{media};base64,{encoded}"}
                blocks.append(block)
            pages.append(type(page)(layout=page.layout, blocks=blocks, note=page.note))
        plan = type(plan)(surface=plan.surface, theme=plan.theme, pages=pages)

        html_str = build_deck_html(
            plan,
            sections,
            self.ws.name,
            (manifest.title if manifest and manifest.title else recipe.title),
            resolved_theme,
            logo=logo_data_uri(brand_dir),
        )
        out_dir = self.instance_dir(recipe_id, instance) / "output"
        out_dir.mkdir(parents=True, exist_ok=True)
        base = basename or self._next_basename(out_dir, f"{recipe_id}-deck")
        if fmt == "html":
            path = out_dir / f"{base}.html"
            path.write_text(html_str, encoding="utf-8")
            return path
        if fmt == "pdf":
            path = out_dir / f"{base}.pdf"
            deck_html_to_pdf(html_str, path)
            return path
        raise RenderError(f"Deck format must be html or pdf, not {fmt!r}.")

    def _next_basename(self, out_dir: Path, recipe_id: str) -> str:
        """A fresh ``<recipe>-v<n>`` per render, so every rendered version keeps
        its own bytes. (Rendering to a fixed basename overwrote prior versions —
        any caller-side version history pointed at one mutating file.)"""

        pattern = re.compile(rf"^{re.escape(recipe_id)}-v(\d+)\.[a-z]+$")
        highest = 0
        if out_dir.exists():
            for path in out_dir.iterdir():
                match = pattern.match(path.name)
                if match:
                    highest = max(highest, int(match.group(1)))
        return f"{recipe_id}-v{highest + 1}"

    def _fact(self, key: str) -> str:
        fact = self.ws.brain.get(key)
        return fact.value if fact else ""

    def _cover_meta(self) -> dict[str, str]:
        meta = {
            "stage": self._fact("company.stage"),
            "contact": self._fact("contact.email"),
            "date": _today(),
            "confidentiality": "Confidential",
        }
        return {k: v for k, v in meta.items() if v}

    # ---- research (collector) ---------------------------------------------

    def research(
        self,
        topic: str,
        requests: list[FactRequest],
        *,
        researcher: WebResearcher,
        asserted: str | None = None,
    ) -> ResearchOutcome:
        """Search the web and sort candidate facts into the brain.

        Genuine gaps are written automatically (source: the found URL). Facts that
        merely confirm what's known are reported, not rewritten. Facts that
        contradict a known value are returned as proposals — never auto-written —
        for the caller to approve.
        """

        asserted = asserted or _today()
        outcome = ResearchOutcome()
        for fact in researcher.research(topic, requests):
            existing = self.ws.brain.get(fact.key)
            if existing is None:
                self.ws.brain.set(
                    fact.key,
                    fact.value,
                    source=fact.source,
                    confidence=fact.confidence,
                    asserted=asserted,
                    visibility=Visibility.EXTERNAL_SAFE,  # web data is public
                )
                outcome.applied.append(fact)
            elif existing.value.strip() == fact.value.strip():
                outcome.corroborated.append(fact)
            else:
                outcome.conflicts.append(
                    ConflictProposal(
                        key=fact.key,
                        existing_value=existing.value,
                        existing_visibility=existing.visibility,
                        researched=fact,
                    )
                )
        return outcome

    def accept_researched(self, proposal: ConflictProposal, *, asserted: str | None = None) -> None:
        """Approve a conflicting researched fact — it overwrites, preserving sensitivity."""

        self.ws.brain.set(
            proposal.key,
            proposal.researched.value,
            source=proposal.researched.source,
            confidence=proposal.researched.confidence,
            asserted=asserted or _today(),
            visibility=proposal.existing_visibility,
            force=True,
        )

    def record_dispute(self, proposal: ConflictProposal, *, asserted: str | None = None) -> None:
        """Keep the existing value but record the researched one as a dispute."""

        self.ws.brain.set(
            proposal.key,
            proposal.researched.value,
            source=proposal.researched.source,
            confidence=proposal.researched.confidence,
            asserted=asserted or _today(),
            visibility=proposal.existing_visibility,
        )

    # ---- non-interactive one-shot -----------------------------------------

    def generate(
        self,
        recipe_id: str,
        *,
        instance: str = "default",
        answers: dict[str, str] | None = None,
        renderer: str | None = None,
        asserted: str | None = None,
    ) -> GenerateResult:
        """Draft → auto-approve → save → render, with no prompting."""

        for key, value in (answers or {}).items():
            self.record_answer(key, value, asserted=asserted)

        recipe = self.recipe(recipe_id)
        drafts: list[SectionDraft] = []
        for spec in recipe.sections:
            draft = self.draft_section(recipe_id, spec.id)
            draft.status = "approved"
            self.save_section(recipe_id, instance, draft)
            drafts.append(draft)

        output = self.render(recipe_id, instance, renderer)
        return GenerateResult(
            recipe_id=recipe_id,
            instance=instance,
            sections=drafts,
            output_path=output,
            missing_facts=self.missing_facts(recipe_id),
        )


def _today() -> str:
    return datetime.date.today().isoformat()


def _load_section(path: Path) -> SectionDraft:
    text = path.read_text(encoding="utf-8")
    front: dict = {}
    body = text
    if text.startswith("---"):
        _, _, rest = text.partition("---\n")
        raw_front, _, body = rest.partition("\n---\n")
        front = yaml.safe_load(raw_front) or {}
    return SectionDraft(
        section_id=str(front.get("section", path.stem)),
        title=str(front.get("title", path.stem.title())),
        body=body.strip(),
        status=str(front.get("status", "approved")),
    )
