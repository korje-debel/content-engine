"""Markdown renderer — the zero-dependency default. Always available."""

from __future__ import annotations

from pathlib import Path

from content_engine.renderers.base import AssembledDoc
from content_engine.theme import Theme


class MarkdownRenderer:
    name = "markdown"
    extension = "md"

    def render(self, doc: AssembledDoc, theme: Theme, out_dir: Path, basename: str) -> Path:
        parts = [f"# {doc.title}", ""]
        for section in doc.sections:
            parts.append(f"## {section.title}")
            parts.append("")
            parts.append(section.body.strip())
            parts.append("")
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{basename}.{self.extension}"
        path.write_text("\n".join(parts).rstrip() + "\n", encoding="utf-8")
        return path
