"""The LLM boundary — inject your own client, or use the built-in default."""

from content_engine.llm.base import LLMClient, default_client
from content_engine.llm.mock import MockClient
from content_engine.llm.openrouter import OpenRouterClient

__all__ = ["LLMClient", "MockClient", "OpenRouterClient", "default_client"]
