"""HTTP API — the TypeScript / web integration seam.

A thin FastAPI wrapper over ``service.py`` so a TS product (or any HTTP client)
can drive the engine: list recipes, read/write the brain, research, generate a
branded document, and generate a theme. FastAPI + uvicorn are an optional
dependency (``pip install 'content-engine[api]'``), imported lazily.

Run it with ``ce-serve`` (defaults to 127.0.0.1:8000).
"""

from __future__ import annotations

import os

from content_engine import service
from content_engine.errors import ContentEngineError


def build_app():
    """Construct the FastAPI app. Requires the [api] extra."""

    from pathlib import Path

    from fastapi import Body, FastAPI, HTTPException, Query

    app = FastAPI(title="content-engine", version="0.1.0")

    # When CE_WORKSPACE_ROOT is set (it is in every deployment), a client-
    # supplied workspace path must resolve inside it. Without this, a crafted
    # path — or Workspace.load's own upward search — escapes its company.
    workspace_root = os.environ.get("CE_WORKSPACE_ROOT", "").strip()

    def _confine(workspace: str) -> str:
        if not workspace_root:
            return workspace
        root = Path(workspace_root).resolve()
        target = Path(workspace)
        if not target.is_absolute():
            target = root / target
        target = target.resolve()
        if not (target == root or target.is_relative_to(root)):
            raise HTTPException(
                status_code=400,
                detail="Workspace is outside the configured workspace root.",
            )
        return str(target)

    def _guard(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except ContentEngineError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/workspace")
    def workspace(body: dict = Body(...)):
        return _guard(service.create_workspace, _confine(body["workspace"]), body["name"])

    @app.get("/recipes")
    def recipes():
        return service.list_recipes()

    @app.get("/recipe")
    def recipe(workspace: str = Query(...), id: str = Query(...)):
        return _guard(service.recipe_detail, _confine(workspace), id)

    @app.post("/section")
    def section(body: dict = Body(...)):
        return _guard(
            service.save_section,
            _confine(body["workspace"]),
            body["recipe"],
            body["section_id"],
            body["title"],
            body["body"],
            body.get("instance", "default"),
            body.get("status", "approved"),
        )

    @app.get("/sections")
    def sections(workspace: str = Query(...), recipe: str = Query(...), instance: str = "default"):
        return _guard(service.list_saved_sections, _confine(workspace), recipe, instance)

    @app.post("/render")
    def render(body: dict = Body(...)):
        return _guard(
            service.render_document,
            _confine(body["workspace"]),
            body["recipe"],
            body.get("instance", "default"),
            body.get("format"),
            body.get("theme"),
        )

    @app.post("/preview")
    def preview(body: dict = Body(...)):
        return _guard(
            service.preview_document,
            _confine(body["workspace"]),
            body["recipe"],
            body.get("instance", "default"),
            body.get("theme"),
        )

    # ── the deck surface ────────────────────────────────────────────────

    @app.post("/design")
    def design(body: dict = Body(...)):
        return _guard(
            service.design_deck,
            _confine(body["workspace"]),
            body["recipe"],
            body.get("instance", "default"),
            bool(body.get("mock", False)),
            str(body.get("guidance", "")),
        )

    @app.get("/design")
    def get_design(
        workspace: str = Query(...), recipe: str = Query(...), instance: str = "default"
    ):
        return _guard(service.get_deck_design, _confine(workspace), recipe, instance)

    @app.post("/design/render")
    def design_render(body: dict = Body(...)):
        return _guard(
            service.render_deck,
            _confine(body["workspace"]),
            body["recipe"],
            body.get("instance", "default"),
            body.get("format", "pdf"),
            body.get("theme"),
            bool(body.get("preview", False)),
        )

    # ── brand & themes ──────────────────────────────────────────────────

    @app.get("/brand")
    def brand(workspace: str = Query(...)):
        return _guard(service.get_brand, _confine(workspace))

    @app.post("/brand/theme")
    def brand_theme(body: dict = Body(...)):
        return _guard(service.put_brand_theme, _confine(body["workspace"]), body["spec"])

    @app.post("/brand/logo")
    def brand_logo(body: dict = Body(...)):
        return _guard(
            service.put_brand_logo,
            _confine(body["workspace"]),
            body["filename"],
            body["content_base64"],
        )

    @app.get("/brand/identity")
    def brand_identity(workspace: str = Query(...)):
        return _guard(service.get_brand_identity, _confine(workspace))

    @app.post("/brand/identity")
    def brand_identity_put(body: dict = Body(...)):
        return _guard(
            service.put_brand_identity, _confine(body["workspace"]), body["identity"]
        )

    @app.post("/brand/book/render")
    def brand_book_render(body: dict = Body(...)):
        return _guard(
            service.render_brand_book,
            _confine(body["workspace"]),
            body.get("format", "pdf"),
            bool(body.get("preview", False)),
        )

    @app.get("/brand/book")
    def brand_book(workspace: str = Query(...)):
        return _guard(service.get_brand_book, _confine(workspace))

    @app.get("/brand/book/manifest")
    def brand_book_manifest(workspace: str = Query(...)):
        return _guard(service.get_brand_book_manifest, _confine(workspace))

    @app.post("/brand/touchpoints/render")
    def brand_touchpoints_render(body: dict = Body(...)):
        return _guard(service.render_brand_touchpoints, _confine(body["workspace"]))

    @app.get("/brand/touchpoints")
    def brand_touchpoints(workspace: str = Query(...)):
        return _guard(service.get_brand_touchpoints, _confine(workspace))

    @app.get("/brand/book/page")
    def brand_book_page(workspace: str = Query(...), page: str = Query(...)):
        from fastapi.responses import HTMLResponse

        result = _guard(service.get_brand_book_page, _confine(workspace), page)
        return HTMLResponse(result["html"])

    @app.get("/themes")
    def themes(workspace: str = Query(...)):
        return _guard(service.list_themes, _confine(workspace))

    @app.post("/themes")
    def save_theme(body: dict = Body(...)):
        return _guard(
            service.save_workspace_theme,
            _confine(body["workspace"]),
            body["name"],
            body["spec"],
        )

    @app.get("/file")
    def file(workspace: str = Query(...), path: str = Query(...)):
        from pathlib import Path

        from fastapi.responses import FileResponse

        ws_root = Path(_confine(workspace)).resolve()
        target = Path(path)
        if not target.is_absolute():
            target = ws_root / target
        target = target.resolve()
        if not target.is_relative_to(ws_root):
            raise HTTPException(status_code=400, detail="Path is outside the workspace.")
        if not target.is_file():
            raise HTTPException(status_code=404, detail="File not found.")
        media_types = {
            ".pdf": "application/pdf",
            ".html": "text/html",
            ".md": "text/markdown",
        }
        return FileResponse(
            target,
            media_type=media_types.get(target.suffix, "application/octet-stream"),
            filename=target.name,
        )

    @app.get("/facts")
    def facts(workspace: str = Query(...), domain: str | None = None):
        return _guard(service.list_facts, _confine(workspace), domain)

    @app.post("/facts")
    def set_fact(body: dict = Body(...)):
        return _guard(
            service.set_fact,
            _confine(body["workspace"]),
            body["key"],
            body["value"],
            body.get("source", "founder"),
            body.get("confidence", "high"),
            body.get("visibility", "internal"),
        )

    @app.get("/status")
    def status(workspace: str = Query(...), stage: str | None = None):
        return _guard(service.brain_status, _confine(workspace), stage)

    @app.post("/generate")
    def generate(body: dict = Body(...)):
        return _guard(
            service.generate_document,
            _confine(body["workspace"]),
            body["recipe"],
            body.get("format", "html"),
            body.get("instance", "default"),
            body.get("answers"),
            body.get("mock", False),
        )

    @app.post("/research")
    def research(body: dict = Body(...)):
        return _guard(
            service.research,
            _confine(body["workspace"]),
            body.get("topic"),
            body.get("fill"),
            body.get("mock", False),
        )

    @app.post("/theme")
    def theme(body: dict = Body(...)):
        return _guard(
            service.generate_theme,
            _confine(body["workspace"]),
            body["describe"],
            body.get("save", False),
            body.get("mock", False),
        )

    # ── section library ──────────────────────────────────────────────────

    @app.get("/library")
    def library_list(workspace: str = Query(...)):
        return _guard(service.library_list, _confine(workspace))

    @app.get("/library/section")
    def library_get(workspace: str = Query(...), id: str = Query(...)):
        return _guard(service.library_get, _confine(workspace), id)

    @app.post("/library/section")
    def library_save(body: dict = Body(...)):
        return _guard(
            lambda: service.library_save(
                _confine(body["workspace"]),
                body["id"],
                body["body"],
                kind=body.get("kind", "custom"),
                title=body.get("title"),
                facts=body.get("facts"),
                status=body.get("status", "approved"),
                summary=body.get("summary", ""),
                actor=body.get("actor", "founder"),
                action=body.get("action", "updated"),
            )
        )

    @app.get("/library/history")
    def library_history(workspace: str = Query(...), id: str = Query(...)):
        return _guard(service.library_history, _confine(workspace), id)

    @app.post("/library/restore")
    def library_restore(body: dict = Body(...)):
        return _guard(
            lambda: service.library_restore(
                _confine(body["workspace"]),
                body["id"],
                body["snapshot"],
                actor=body.get("actor", "founder"),
            )
        )

    @app.delete("/library/section")
    def library_archive(body: dict = Body(...)):
        return _guard(
            lambda: service.library_archive(
                _confine(body["workspace"]),
                body["id"],
                actor=body.get("actor", "founder"),
            )
        )

    # ── composition ──────────────────────────────────────────────────────

    @app.get("/document")
    def get_document(
        workspace: str = Query(...), recipe: str = Query(...), instance: str = "default"
    ):
        return _guard(service.get_document, _confine(workspace), recipe, instance)

    @app.post("/document")
    def put_document(body: dict = Body(...)):
        return _guard(
            service.put_document,
            _confine(body["workspace"]),
            body["recipe"],
            body.get("instance", "default"),
            body["manifest"],
        )

    @app.post("/document/override")
    def override_section(body: dict = Body(...)):
        return _guard(
            service.override_section,
            _confine(body["workspace"]),
            body["recipe"],
            body.get("instance", "default"),
            body["section_id"],
            body["body"],
            body.get("title"),
        )

    @app.post("/document/promote")
    def promote_section(body: dict = Body(...)):
        return _guard(
            service.promote_section,
            _confine(body["workspace"]),
            body["recipe"],
            body.get("instance", "default"),
            body["section_id"],
            body.get("summary", ""),
            body.get("actor", "founder"),
        )

    @app.post("/document/relink")
    def relink_section(body: dict = Body(...)):
        return _guard(
            service.relink_section,
            _confine(body["workspace"]),
            body["recipe"],
            body.get("instance", "default"),
            body["section_id"],
        )

    @app.get("/compose/plan")
    def compose_plan(workspace: str = Query(...), recipe: str = Query(...)):
        return _guard(service.get_compose_plan, _confine(workspace), recipe)

    return app


def main() -> None:
    try:
        app = build_app()
        import uvicorn
    except ImportError:
        import sys

        sys.stderr.write(
            "The HTTP API needs FastAPI + uvicorn. Install with "
            "`pip install 'content-engine[api]'`.\n"
        )
        raise SystemExit(1) from None
    uvicorn.run(app, host=os.getenv("CE_HOST", "127.0.0.1"), port=int(os.getenv("CE_PORT", "8000")))


if __name__ == "__main__":
    main()
