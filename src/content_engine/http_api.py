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

    from fastapi import Body, FastAPI, HTTPException, Query

    app = FastAPI(title="content-engine", version="0.1.0")

    def _guard(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except ContentEngineError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/workspace")
    def workspace(body: dict = Body(...)):
        return _guard(service.create_workspace, body["workspace"], body["name"])

    @app.get("/recipes")
    def recipes():
        return service.list_recipes()

    @app.get("/recipe")
    def recipe(workspace: str = Query(...), id: str = Query(...)):
        return _guard(service.recipe_detail, workspace, id)

    @app.post("/section")
    def section(body: dict = Body(...)):
        return _guard(
            service.save_section,
            body["workspace"],
            body["recipe"],
            body["section_id"],
            body["title"],
            body["body"],
            body.get("instance", "default"),
        )

    @app.post("/render")
    def render(body: dict = Body(...)):
        return _guard(
            service.render_document,
            body["workspace"],
            body["recipe"],
            body.get("instance", "default"),
            body.get("format"),
        )

    @app.get("/file")
    def file(workspace: str = Query(...), path: str = Query(...)):
        from pathlib import Path

        from fastapi.responses import FileResponse

        ws_root = Path(workspace).resolve()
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
        return _guard(service.list_facts, workspace, domain)

    @app.post("/facts")
    def set_fact(body: dict = Body(...)):
        return _guard(
            service.set_fact,
            body["workspace"],
            body["key"],
            body["value"],
            body.get("source", "founder"),
            body.get("confidence", "high"),
            body.get("visibility", "internal"),
        )

    @app.get("/status")
    def status(workspace: str = Query(...), stage: str | None = None):
        return _guard(service.brain_status, workspace, stage)

    @app.post("/generate")
    def generate(body: dict = Body(...)):
        return _guard(
            service.generate_document,
            body["workspace"],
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
            body["workspace"],
            body.get("topic"),
            body.get("fill"),
            body.get("mock", False),
        )

    @app.post("/theme")
    def theme(body: dict = Body(...)):
        return _guard(
            service.generate_theme,
            body["workspace"],
            body["describe"],
            body.get("save", False),
            body.get("mock", False),
        )

    # ── section library ──────────────────────────────────────────────────

    @app.get("/library")
    def library_list(workspace: str = Query(...)):
        return _guard(service.library_list, workspace)

    @app.get("/library/section")
    def library_get(workspace: str = Query(...), id: str = Query(...)):
        return _guard(service.library_get, workspace, id)

    @app.post("/library/section")
    def library_save(body: dict = Body(...)):
        return _guard(
            lambda: service.library_save(
                body["workspace"],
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
        return _guard(service.library_history, workspace, id)

    @app.post("/library/restore")
    def library_restore(body: dict = Body(...)):
        return _guard(
            lambda: service.library_restore(
                body["workspace"],
                body["id"],
                body["snapshot"],
                actor=body.get("actor", "founder"),
            )
        )

    @app.delete("/library/section")
    def library_archive(body: dict = Body(...)):
        return _guard(
            lambda: service.library_archive(
                body["workspace"],
                body["id"],
                actor=body.get("actor", "founder"),
            )
        )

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
