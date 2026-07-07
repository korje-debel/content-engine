"""A small, dependency-free Markdown → HTML converter for our content subset.

The LLM produces plain prose with the occasional list, blockquote, bold/italic,
and inline code. We deliberately support only that subset — it keeps the output
predictable and the engine dependency-free. HTML in the source is escaped first,
so model output can never inject markup.
"""

from __future__ import annotations

import html
import re

_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITALIC = re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)")
_CODE = re.compile(r"`(.+?)`")
_LINK = re.compile(r"\[(.+?)\]\((https?://[^\s)]+)\)")
_BULLET = re.compile(r"^\s*[-*]\s+")
_NUMBER = re.compile(r"^\s*\d+\.\s+")


def _strip(pattern: re.Pattern[str], line: str) -> str:
    return pattern.sub("", line)


def markdown_to_html(text: str) -> str:
    blocks = re.split(r"\n\s*\n", text.strip())
    return "\n".join(_block(b) for b in blocks if b.strip())


def _block(block: str) -> str:
    lines = block.splitlines()
    first = lines[0].lstrip()

    if first.startswith("#"):
        level = len(first) - len(first.lstrip("#"))
        return f"<h{min(level, 6)}>{_inline(first.lstrip('#').strip())}</h{min(level, 6)}>"

    if all(re.match(r"\s*[-*]\s+", ln) for ln in lines):
        items = "".join(f"<li>{_inline(_strip(_BULLET, ln))}</li>" for ln in lines)
        return f"<ul>{items}</ul>"

    if all(re.match(r"\s*\d+\.\s+", ln) for ln in lines):
        items = "".join(f"<li>{_inline(_strip(_NUMBER, ln))}</li>" for ln in lines)
        return f"<ol>{items}</ol>"

    if all(ln.lstrip().startswith(">") for ln in lines):
        inner = " ".join(re.sub(r"^\s*>\s?", "", ln) for ln in lines)
        return f"<blockquote>{_inline(inner)}</blockquote>"

    return f"<p>{_inline(' '.join(lines))}</p>"


def _inline(text: str) -> str:
    out = html.escape(text, quote=False)
    out = _CODE.sub(r"<code>\1</code>", out)
    out = _BOLD.sub(r"<strong>\1</strong>", out)
    out = _ITALIC.sub(r"<em>\1</em>", out)
    out = _LINK.sub(r'<a href="\2">\1</a>', out)
    return out
