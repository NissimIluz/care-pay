"""Generic LLM provider interface. Vendor SDKs are wrapped behind this. See docs/06-ai-assistant.md."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ChatMessage:
    role: str  # "system" | "user" | "assistant"
    content: str


class LLMProvider:
    """Generic chat interface. Implementations wrap a specific vendor SDK."""

    def chat(self, messages: list[ChatMessage], **opts) -> str:
        raise NotImplementedError
