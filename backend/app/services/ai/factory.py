"""Select the LLM provider from config. See docs/06-ai-assistant.md.

Adding a vendor = add a Provider(LLMProvider) and a branch here; nothing else changes.
"""
from __future__ import annotations

from .base import LLMProvider
from .openai_provider import OpenAIProvider


def get_provider(config) -> LLMProvider:
    if config.AI_PROVIDER == "openai":
        return OpenAIProvider(config.OPENAI_API_KEY, config.OPENAI_MODEL)
    raise ValueError(f"Unknown AI provider: {config.AI_PROVIDER}")
