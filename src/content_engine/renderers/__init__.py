"""Renderers — markdown (default) now; typst/html as plugins later."""

from content_engine.errors import RenderError
from content_engine.renderers.base import AssembledDoc, Renderer, RenderSection
from content_engine.renderers.html import HtmlRenderer
from content_engine.renderers.markdown import MarkdownRenderer
from content_engine.renderers.pdf import PdfRenderer

RENDERERS: dict[str, Renderer] = {
    "markdown": MarkdownRenderer(),
    "html": HtmlRenderer(),
    "pdf": PdfRenderer(),
}


def get_renderer(name: str) -> Renderer:
    try:
        return RENDERERS[name]
    except KeyError as exc:
        available = ", ".join(sorted(RENDERERS))
        raise RenderError(f"Unknown renderer '{name}'. Available: {available}.") from exc


__all__ = [
    "RENDERERS",
    "AssembledDoc",
    "RenderSection",
    "Renderer",
    "get_renderer",
]
