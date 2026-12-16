"""Anthropic web-search researcher — the shipped default backend.

Uses the server-side `web_search` tool: Claude writes its own search queries,
runs them, reads results, and returns candidate facts with source URLs — no
scraper, no second API key. The `anthropic` SDK is an optional dependency
(`pip install 'content-engine[llm]'`), imported lazily.
"""

from __future__ import annotations

import importlib
import json

from content_engine.brain import Confidence
from content_engine.errors import LLMError
from content_engine.research.base import FactRequest, ResearchedFact

DEFAULT_MODEL = "claude-opus-4-8"
WEB_SEARCH_TOOL = {"type": "web_search_20260209", "name": "web_search"}
MAX_TOKENS = 4096
MAX_CONTINUATIONS = 6  # server-tool loops can pause_turn; bound the resumes

_SYSTEM = (
    "You are a research assistant. Use web_search to find current, factual "
    "information from credible sources. Cite the source URL for every value. "
    "Never invent a value — omit anything you cannot source."
)


class AnthropicWebResearcher:
    def __init__(self, model: str | None = None):
        self.model = model or DEFAULT_MODEL
        self._client = None

    def _ensure(self):
        if self._client is not None:
            return self._client
        try:
            # This module is itself named anthropic, so load the SDK by name to keep
            # type checkers from resolving the import to this file.
            anthropic = importlib.import_module("anthropic")
        except ImportError as exc:
            raise LLMError(
                "Web research needs the Anthropic SDK. Install with "
                "`pip install 'content-engine[llm]'`, or run offline with --mock."
            ) from exc
        try:
            self._client = anthropic.Anthropic()
        except Exception as exc:  # noqa: BLE001
            raise LLMError(f"Could not initialise the Anthropic client: {exc}") from exc
        return self._client

    def research(self, topic: str, wanted: list[FactRequest]) -> list[ResearchedFact]:
        client = self._ensure()
        user = _build_prompt(topic, wanted)
        messages = [{"role": "user", "content": user}]

        try:
            resp = client.messages.create(
                model=self.model,
                max_tokens=MAX_TOKENS,
                system=_SYSTEM,
                tools=[WEB_SEARCH_TOOL],
                messages=messages,
            )
            # Server tools may pause after their internal iteration cap; resume.
            for _ in range(MAX_CONTINUATIONS):
                if resp.stop_reason != "pause_turn":
                    break
                messages = [messages[0], {"role": "assistant", "content": resp.content}]
                resp = client.messages.create(
                    model=self.model,
                    max_tokens=MAX_TOKENS,
                    system=_SYSTEM,
                    tools=[WEB_SEARCH_TOOL],
                    messages=messages,
                )
        except Exception as exc:  # noqa: BLE001
            raise LLMError(f"Web research request failed: {exc}") from exc

        text = "".join(b.text for b in resp.content if b.type == "text")
        return _parse_facts(text, {r.key for r in wanted})


def _build_prompt(topic: str, wanted: list[FactRequest]) -> str:
    lines = [
        f"Research this company / topic: {topic}",
        "",
        "Find current, factual values for these fields. Search the web for each:",
    ]
    lines.extend(f"- {req.key}: {req.description}" for req in wanted)
    lines += [
        "",
        "Return ONLY a JSON array (no prose, no code fences) of objects:",
        '  {"key": <one of the field keys above>, "value": <concise string>,',
        '   "source": <the URL you found it at>, "confidence": "high"|"medium"|"low"}',
        "Omit any field you cannot source credibly. Never invent values.",
    ]
    return "\n".join(lines)


def _parse_facts(text: str, valid_keys: set[str]) -> list[ResearchedFact]:
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1 or end < start:
        return []
    try:
        rows = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return []

    facts: list[ResearchedFact] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        key = str(row.get("key", "")).strip()
        value = str(row.get("value", "")).strip()
        source = str(row.get("source", "")).strip()
        if key not in valid_keys or not value or not source:
            continue
        try:
            conf = Confidence(str(row.get("confidence", "medium")).lower())
        except ValueError:
            conf = Confidence.MEDIUM
        facts.append(ResearchedFact(key=key, value=value, source=source, confidence=conf))
    return facts
