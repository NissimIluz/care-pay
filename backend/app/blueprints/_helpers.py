"""Small request/loader helpers shared by the thin blueprint controllers."""

from __future__ import annotations

from datetime import date

from flask import request

from app.errors import ApiError
from app.extensions import db
from app.models.employee import Employee
from app.models.payment_sheet import PaymentSheet


def require_json() -> dict:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiError("validation_error", "A JSON object body is required.", 400)
    return body


def parse_date(value, field: str) -> date:
    if not value:
        raise ApiError("validation_error", f"{field} is required.", 400)
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        raise ApiError("validation_error", f"{field} must be an ISO date (YYYY-MM-DD).", 400)


def get_employee_or_404(employee_id) -> Employee:
    employee = db.session.get(Employee, employee_id)
    if employee is None:
        raise ApiError("not_found", "Employee not found.", 404)
    return employee


def get_sheet_or_404(employee_id, sheet_id, *, for_update=False) -> PaymentSheet:
    sheet = db.session.get(
        PaymentSheet, sheet_id, with_for_update=for_update, populate_existing=for_update
    )
    if sheet is None or sheet.employee_id != employee_id:
        raise ApiError("not_found", "Payment sheet not found.", 404)
    return sheet
