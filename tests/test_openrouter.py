"""OpenRouter client: request parsing and error paths (no network)."""

from __future__ import annotations

import json

import pytest

import content_engine.llm.openrouter as orm
from content_engine.errors import LLMError
from content_engine.llm import default_client
from content_engine.llm.openrouter import OpenRouterClient


class _FakeResp:
    def __init__(self, payload: dict):
        self._payload = payload

    def read(self) -> bytes:
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_complete_parses_openai_shaped_response(monkeypatch):
    captured = {}

    def fake_urlopen(req, timeout=None):
        captured["url"] = req.full_url
        captured["body"] = json.loads(req.data)
        captured["auth"] = req.headers.get("Authorization")
        return _FakeResp({"choices": [{"message": {"content": "  drafted body  "}}]})

    monkeypatch.setattr(orm.urllib.request, "urlopen", fake_urlopen)
    client = OpenRouterClient(model="anthropic/claude-sonnet-4.5", api_key="sk-or-test")

    out = client.complete("system prompt", "user prompt")

    assert out == "drafted body"  # stripped
    assert captured["url"] == orm.OPENROUTER_URL
    assert captured["body"]["model"] == "anthropic/claude-sonnet-4.5"
    assert captured["auth"] == "Bearer sk-or-test"


def test_missing_key_raises(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(LLMError):
        OpenRouterClient(model="x", api_key=None).complete("s", "u")


def test_default_client_autodetects_openrouter(monkeypatch):
    monkeypatch.delenv("CONTENT_ENGINE_MOCK", raising=False)
    monkeypatch.delenv("CONTENT_ENGINE_PROVIDER", raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    assert isinstance(default_client(), OpenRouterClient)


def test_bad_response_shape_raises(monkeypatch):
    monkeypatch.setattr(
        orm.urllib.request, "urlopen", lambda req, timeout=None: _FakeResp({"nope": True})
    )
    with pytest.raises(LLMError):
        OpenRouterClient(model="x", api_key="k").complete("s", "u")
