"""Reference-data endpoints for the UI. Contract: docs/07-api.md (Reference data).

Read-only. Lets the frontend avoid hard-coding enum values and default rates.
"""
from __future__ import annotations

from flask import Blueprint, current_app

from app.models.enums import (
    ComponentCategory,
    ComponentFrequency,
    LinePaymentStatus,
    PayeeType,
    PaymentMethod,
    SheetStatus,
)
from app.schemas import serialize
from app.services.optional_features import optional_notices

bp = Blueprint("meta", __name__, url_prefix="/api/meta")


@bp.get("/enums")
def enums():
    return {
        "component_category": [e.value for e in ComponentCategory],
        "component_frequency": [e.value for e in ComponentFrequency],
        "payee_type": [e.value for e in PayeeType],
        "payment_method": [e.value for e in PaymentMethod],
        "sheet_status": [e.value for e in SheetStatus],
        "line_payment_status": [e.value for e in LinePaymentStatus],
    }


@bp.get("/defaults")
def defaults():
    return serialize.defaults_out(current_app.config["EMPLOYMENT_DEFAULTS"])


@bp.get("/setup")
def setup():
    """Which optional features are off because .env still needs a value."""
    return {"notices": optional_notices(current_app.config)}
