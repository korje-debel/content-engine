"""Anthropic adapter — the shipped LLM client.

The ``anthropic`` SDK is an optional dependency (``pip install
'content-engine[llm]'``). It is imported lazily so the brain and the mock path
work with the SDK absent. Credentials resolve the SDK's usual way: an
``ANTHROPIC_API_KEY`` env var or an ``ant auth login`` profile.
"""

from __future__ import annotations

import importlib

from content_engine.errors import LLMError

DEFAULT_MODEL = "claude-opus-4-8"
MAX_TOKENS = 2048


class AnthropicClient:
    def __init__(self, model: str | None = None):
        self.model = model or DEFAULT_MODEL
        self._client = None  # built lazily on first call

    def _ensure(self):
        if self._client is not None:
            return self._client
        try:
            # This module is itself named anthropic, so load the SDK by name to keep
            # type checkers from resolving the import to this file.
            anthropic = importlib.import_module("anthropic")
        except ImportError as exc:
            raise LLMError(
                "The Anthropic client needs the SDK. Install it with "
                "`pip install 'content-engine[llm]'`, or run generation offline "
                "with --mock."
            ) from exc
        try:
            self._client = anthropic.Anthropic()  # resolves key from env / ant profile
        except Exception as exc:  # noqa: BLE001 — surface any auth/config failure uniformly
            raise LLMError(f"Could not initialise the Anthropic client: {exc}") from exc
        return self._client

    def complete(self, system: str, user: str) -> str:
        client = self._ensure()
        try:
            # Opus 4.8: no temperature/top_p/budget_tokens. Short drafts fit well
            # under the HTTP timeout, so a plain (non-streaming) call is fine.
            resp = client.messages.create(
                model=self.model,
                max_tokens=MAX_TOKENS,
                system=system,
                messages=[{"role": "user", "content": user}],
            )
        except Exception as exc:  # noqa: BLE001
            raise LLMError(f"Anthropic request failed: {exc}") from exc
        return "".join(b.text for b in resp.content if b.type == "text").strip()
