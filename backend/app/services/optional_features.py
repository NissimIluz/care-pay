"""Optional features that need extra .env values.

Payroll runs with the example configuration. A missing value turns that feature
off and produces a notice; it does not stop the API.
"""
from __future__ import annotations

ASSISTANT_NOTICE = (
    "The assistant is off until OPENAI_API_KEY is set in .env. "
    "The rest of CarePay works without it. Save .env and restart."
)


def _value(config, name: str) -> str:
    if isinstance(config, dict):
        raw = config.get(name, "")
    else:
        raw = getattr(config, name, "")
    return "" if raw is None else str(raw).strip()


def optional_notices(config) -> list[dict[str, str]]:
    """Notices for features the current config cannot use."""
    notices: list[dict[str, str]] = []
    provider = _value(config, "AI_PROVIDER") or "openai"
    if provider == "openai" and not _value(config, "OPENAI_API_KEY"):
        notices.append({"feature": "assistant", "message": ASSISTANT_NOTICE})
    return notices
