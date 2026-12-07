"""AI assistant endpoint. Contract: docs/07-api.md (AI assistant) and docs/06-ai-assistant.md.

The assistant is read-only: it answers questions grounded on a server-built snapshot of the
current payment sheet. It never mutates data.
"""
from __future__ import annotations

from flask import Blueprint, current_app

from app.blueprints._helpers import get_sheet_or_404, require_json
from app.errors import ApiError
from app.services.ai import context
from app.services.ai.factory import get_provider
from app.services.optional_features import optional_notices

bp = Blueprint("ai", __name__, url_prefix="/api/employees")

_UNAVAILABLE = {
    "en": "The assistant is unavailable right now. Please try again in a moment.",
    "he": "העוזר לא זמין כרגע. נסו שוב בעוד רגע.",
    "hi": "सहायक अभी उपलब्ध नहीं है. कृपया थोड़ी देर बाद फिर कोशिश करें.",
}
_ASSISTANT_OFF = {
    "he": (
        "העוזר כבוי עד שמגדירים OPENAI_API_KEY בקובץ .env. "
        "שאר CarePay עובד בלעדיו. שמרו את .env והפעילו מחדש."
    ),
    "hi": (
        "सहायक तब तक बंद है जब तक .env में OPENAI_API_KEY सेट नहीं होता. "
        "CarePay का बाकी हिस्सा इसके बिना काम करता है. .env सहेजें और फिर से शुरू करें."
    ),
}


@bp.post("/<uuid:employee_id>/sheets/<uuid:sheet_id>/ai/chat")
def chat(employee_id, sheet_id):
    sheet = get_sheet_or_404(employee_id, sheet_id)
    body = require_json()
    message = (body.get("message") or "").strip()
    if not message:
        raise ApiError("validation_error", "message is required.", 400)
    locale = body.get("locale")
    if locale not in {"en", "he", "hi"}:
        locale = None

    config = current_app.config
    assistant_off = next(
        (notice for notice in optional_notices(config) if notice["feature"] == "assistant"),
        None,
    )
    if assistant_off is not None:
        if locale in {"he", "hi"}:
            return {"reply": _ASSISTANT_OFF[locale]}
        return {"reply": assistant_off["message"]}

    messages = context.build_messages(sheet, message, body.get("history"), locale)
    try:
        provider = get_provider(_ConfigView(config))
        reply = provider.chat(messages)
    except Exception:  # surface a graceful message, log the detail
        current_app.logger.exception("AI provider error")
        return {"reply": _UNAVAILABLE[locale or "en"]}, 200
    return {"reply": reply}


class _ConfigView:
    """Adapt Flask's config dict to the attribute access the AI factory expects."""

    def __init__(self, config) -> None:
        self.AI_PROVIDER = config.get("AI_PROVIDER")
        self.OPENAI_API_KEY = config.get("OPENAI_API_KEY")
        self.OPENAI_MODEL = config.get("OPENAI_MODEL")
