"""OpenAI implementation of LLMProvider. See docs/06-ai-assistant.md.

Imports the SDK lazily so the app can boot without the dependency/key when AI is unused.
"""
from __future__ import annotations

from .base import ChatMessage, LLMProvider


class OpenAIProvider(LLMProvider):
    def __init__(self, api_key: str, model: str) -> None:
        from openai import OpenAI  # lazy import

        self._client = OpenAI(api_key=api_key)
        self._model = model

    def chat(self, messages: list[ChatMessage], **opts) -> str:
        resp = self._client.chat.completions.create(
            model=self._model,
            messages=[{"role": m.role, "content": m.content} for m in messages],
            temperature=opts.get("temperature", 0.2),
        )
        return resp.choices[0].message.content or ""
