"""The LLM boundary — one narrow interface, so the engine never imports a vendor SDK.

The engine depends only on ``LLMClient.complete``. The product injects its own
configured client; the CLI builds a default. Provider is chosen by, in order:
an explicit argument/flag, ``CONTENT_ENGINE_PROVIDER``, then auto-detection
(OpenRouter if ``OPENROUTER_API_KEY`` is set, else Anthropic).
"""

from __future__ import annotations

import os
from typing import Protocol, runtime_checkable

from content_engine.errors import LLMError


@runtime_checkable
class LLMClient(Protocol):
    def complete(self, system: str, user: str) -> str:
        """Return the model's text completion for a system + user prompt."""
        ...


def default_client(
    model: str | None = None, *, mock: bool = False, provider: str | None = None
) -> LLMClient:
    """Build the default client for the chosen (or auto-detected) provider."""

    if mock or os.getenv("CONTENT_ENGINE_MOCK"):
        from content_engine.llm.mock import MockClient

        return MockClient()

    provider = provider or os.getenv("CONTENT_ENGINE_PROVIDER") or _autodetect()

    if provider == "openrouter":
        from content_engine.llm.openrouter import OpenRouterClient

        return OpenRouterClient(model=model)
    if provider == "anthropic":
        from content_engine.llm.anthropic import AnthropicClient

        return AnthropicClient(model=model or os.getenv("CONTENT_ENGINE_MODEL"))
    if provider == "mock":
        from content_engine.llm.mock import MockClient

        return MockClient()

    raise LLMError(f"Unknown provider '{provider}'. Use anthropic, openrouter, or mock.")


def _autodetect() -> str:
    if os.getenv("OPENROUTER_API_KEY"):
        return "openrouter"
    return "anthropic"
