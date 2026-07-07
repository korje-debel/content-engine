"""OpenRouter adapter — one key, many models (Claude, GPT, Gemini, Llama…).

OpenRouter exposes an OpenAI-compatible chat endpoint, so this is a plain HTTPS
POST — implemented with the standard library, no extra dependency. Pick any model
with ``--model vendor/model`` (e.g. ``anthropic/claude-sonnet-4.5``,
``openai/gpt-4o``); browse slugs at https://openrouter.ai/models. Credentials come
from the ``OPENROUTER_API_KEY`` environment variable.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from content_engine.errors import LLMError

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "anthropic/claude-sonnet-4.5"
MAX_TOKENS = 2048
TIMEOUT_S = 120


class OpenRouterClient:
    def __init__(self, model: str | None = None, api_key: str | None = None):
        self.model = model or os.getenv("CONTENT_ENGINE_MODEL") or DEFAULT_MODEL
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY")

    def complete(self, system: str, user: str) -> str:
        if not self.api_key:
            raise LLMError(
                "OpenRouter needs a key. Set OPENROUTER_API_KEY, or run offline with --mock."
            )
        payload = json.dumps(
            {
                "model": self.model,
                "max_tokens": MAX_TOKENS,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            OPENROUTER_URL,
            data=payload,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "X-Title": "content-engine",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:  # noqa: S310 (fixed https URL)
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = _read_error(exc)
            hint = (
                " — check the model slug at https://openrouter.ai/models" if exc.code == 404 else ""
            )
            raise LLMError(f"OpenRouter request failed ({exc.code}){hint}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise LLMError(f"Could not reach OpenRouter: {exc.reason}") from exc

        try:
            return data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, AttributeError) as exc:
            raise LLMError(f"Unexpected OpenRouter response shape: {data}") from exc


def _read_error(exc: urllib.error.HTTPError) -> str:
    try:
        return exc.read().decode("utf-8")[:500]
    except Exception:  # noqa: BLE001
        return str(exc)
