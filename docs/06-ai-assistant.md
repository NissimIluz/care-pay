# 06 — AI assistant

A chat widget at the bottom of the payment sheet screen. It answers operator questions about
the **current payment sheet** (amounts, components, what's left to pay, why a number is what it
is). It is **read-only** with respect to data — it never mutates the sheet.

## Pluggable LLM layer

The provider is **pluggable**. We start with **OpenAI** (`from openai import OpenAI`) but code
against a generic interface so another provider can be swapped in via config.

```python
# services/ai/base.py
from dataclasses import dataclass

@dataclass
class ChatMessage:
    role: str      # "system" | "user" | "assistant"
    content: str

class LLMProvider:
    """Generic chat interface. Implementations wrap a specific vendor SDK."""
    def chat(self, messages: list[ChatMessage], **opts) -> str:
        raise NotImplementedError
```

```python
# services/ai/openai_provider.py
from openai import OpenAI
from .base import LLMProvider, ChatMessage

class OpenAIProvider(LLMProvider):
    def __init__(self, api_key: str, model: str):
        self._client = OpenAI(api_key=api_key)
        self._model = model

    def chat(self, messages: list[ChatMessage], **opts) -> str:
        resp = self._client.chat.completions.create(
            model=self._model,
            messages=[{"role": m.role, "content": m.content} for m in messages],
            temperature=opts.get("temperature", 0.2),
        )
        return resp.choices[0].message.content
```

```python
# services/ai/factory.py
def get_provider(config) -> LLMProvider:
    if config.AI_PROVIDER == "openai":
        return OpenAIProvider(config.OPENAI_API_KEY, config.OPENAI_MODEL)
    raise ValueError(f"Unknown AI provider: {config.AI_PROVIDER}")
```

Configuration (see [`.env.example`](../.env.example)):

```
AI_PROVIDER=openai
OPENAI_API_KEY=...
OPENAI_MODEL=gpt-4o
```

Swapping to another vendor later means adding a `FooProvider(LLMProvider)` and a branch in the
factory — nothing else changes.

## Request context

The chat endpoint builds a **system prompt** containing a compact, structured snapshot of the
current payment sheet so answers are grounded:

- Employee name and GUID, period, sheet status, obligated days, and days in the month.
- Each line: component, calculated amount, payee, payment method, paid/unpaid, reference/cash
  date presence.
- Split weekly/Shabbat components identify summaries as non-additional totals and child
  payments by demand kind/date, so the assistant can explain partial payments without
  counting summaries and children twice (D20).
- Payee totals (to pay / paid / remaining).
- Any active validation errors and the overdue-warning state.

The snapshot is assembled server-side from the DB (never trust the client for amounts). The
operator's message is appended as a `user` turn. Conversation history for the session may be
sent too (bounded length).

## Endpoint

See [API](07-api.md):

```
POST /api/employees/:employeeId/sheets/:sheetId/ai/chat
body: { "message": "why is national insurance 234?", "history": [...], "locale": "he" }
resp: { "reply": "..." }
```

`locale` is optional: `en`, `he`, or `hi`. When it is sent, the system prompt asks the model
to reply in that language, and the unavailable / assistant-off replies use that language.
When it is omitted, replies stay English.

## Guardrails

- **Read-only:** the assistant has no tools that write data in this milestone.
- **Grounding:** amounts in answers come from the server-provided snapshot, not model memory.
- **Scope:** the system prompt instructs the model to answer only about the current sheet and
  general payroll explanations, and to say when it doesn't know.
- **Secrets:** the API key lives only in server config; the browser never sees it.
- **Cost/limits:** bounded history length and max tokens; errors from the provider return a
  graceful message to the UI.

## Missing configuration

`OPENAI_API_KEY` may be empty. That is the normal result of `start.py` creating `.env` from
the example. The API stays up. `GET /api/meta/setup` returns a notice, every screen shows it,
and the chat panel disables its input. `POST .../ai/chat` returns the same notice as `reply`
and does not call the provider. Filling in the key and restarting removes the notice.

## UI

A collapsible chat panel docked at the bottom of the payment sheet screen (`AiChat.tsx`):
message list + input box. Sending calls the endpoint; the reply is appended. The panel shows a
subtle "grounded on this sheet" hint. While the assistant is off, the panel shows the setup
notice instead of accepting a question.
