"""MCP server — exposes the document engine as tools for Claude and other clients.

The engine becomes a service: an assistant can list recipes, read and write the
company brain, research facts, generate a branded document, and generate a theme
— all against a workspace path. The MCP SDK is an optional dependency
(``pip install 'content-engine[mcp]'``); tool logic lives in ``service.py`` so it
stays thin and testable.

Run it with ``ce-mcp`` (stdio transport), or wire it into a client's config.
"""

from __future__ import annotations

import sys

from content_engine import service

TOOLS = [
    service.list_recipes,
    service.list_facts,
    service.set_fact,
    service.brain_status,
    service.generate_document,
    service.research,
    service.generate_theme,
]


def build_server():
    """Construct the FastMCP server with every service function registered."""

    from mcp.server.fastmcp import FastMCP

    server = FastMCP("content-engine")
    for fn in TOOLS:
        server.tool()(fn)
    return server


def main() -> None:
    try:
        server = build_server()
    except ImportError:
        sys.stderr.write(
            "The MCP server needs the SDK. Install it with `pip install 'content-engine[mcp]'`.\n"
        )
        raise SystemExit(1) from None
    server.run()


if __name__ == "__main__":
    main()
