"""Employment-term endpoints. Contract: docs/07-api.md (Employment terms).

Catalog terms are auto-created on employee creation. The operator can add further terms;
creates and edits affect only future sheets (existing lines are snapshots).
See docs/03-employment-terms.md.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from flask import Blueprint

from app.blueprints._helpers import get_employee_or_404, require_json
from app.errors import ApiError
from app.extensions import db
from app.models.employment_term import EmploymentTerm
from app.models.enums import AmountType, PaymentMethod
from app.models.payment_method import TermPaymentMethod
from app.schemas import serialize
from app.services.terms import _share, create_employee_term

bp = Blueprint("employment_terms", __name__, url_prefix="/api/employees")


def _get_term(employee, term_id) -> EmploymentTerm:
    term = db.session.get(EmploymentTerm, term_id)
    if term is None or term.employee_id != employee.id:
        raise ApiError("not_found", "Employment term not found.", 404)
    return term


def _decimal(value, field: str) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError):
        raise ApiError("validation_error", f"{field} must be a number.", 400)


def _whole_number(value, label: str) -> int:
    """A non-negative integer. Booleans and fractions are rejected."""
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ApiError("validation_error", f"{label} must be a whole number of 0 or more.", 400)
    return value


@bp.get("/<uuid:employee_id>/terms")
def list_terms(employee_id):
    employee = get_employee_or_404(employee_id)
    terms = sorted(employee.terms, key=lambda t: t.sort_order)
    return {"terms": [serialize.term_out(t) for t in terms]}


@bp.post("/<uuid:employee_id>/terms")
def create_term(employee_id):
    employee = get_employee_or_404(employee_id)
    term = create_employee_term(employee, require_json(), db.session)
    db.session.commit()
    return serialize.term_out(term), 201


@bp.patch("/<uuid:employee_id>/terms/<uuid:term_id>")
def update_term(employee_id, term_id):
    employee = get_employee_or_404(employee_id)
    term = _get_term(employee, term_id)
    body = require_json()

    if "name" in body:
        term.name = (body["name"] or "").strip() or term.name
    if "amount" in body:
        term.amount = _decimal(body["amount"], "amount")
    if "employee_share_rate" in body:
        term.employee_share_rate = _share(body["employee_share_rate"])
    if "is_advance" in body:
        if term.component_key not in {"pocket_money", "food"}:
            raise ApiError(
                "validation_error",
                "Only pocket money and food can be an advance on salary.",
                400,
            )
        if not isinstance(body["is_advance"], bool):
            raise ApiError("validation_error", "is_advance must be true or false.", 400)
        term.is_advance = body["is_advance"]
    if "min_units" in body:
        if term.component_key != "shabbat":
            raise ApiError(
                "validation_error",
                "Only Shabbat pay has a minimum number of Shabbatot.",
                400,
            )
        term.min_units = _whole_number(body["min_units"], "Minimum Shabbatot")
    if "is_active" in body:
        term.is_active = bool(body["is_active"])
    if "base_component_key" in body:
        value = body["base_component_key"] or None
        if value is not None and term.amount_type is not AmountType.percent:
            raise ApiError(
                "validation_error",
                "base_component_key is only valid for percent components.",
                400,
            )
        term.base_component_key = value

    db.session.commit()
    return serialize.term_out(term)


@bp.get("/<uuid:employee_id>/terms/<uuid:term_id>/methods")
def get_term_methods(employee_id, term_id):
    employee = get_employee_or_404(employee_id)
    term = _get_term(employee, term_id)
    return {"methods": serialize.term_out(term)["methods"]}


@bp.put("/<uuid:employee_id>/terms/<uuid:term_id>/methods")
def put_term_methods(employee_id, term_id):
    employee = get_employee_or_404(employee_id)
    term = _get_term(employee, term_id)
    body = require_json()

    raw_methods = body.get("methods") or []
    default_method = body.get("default_method")
    if not raw_methods:
        raise ApiError("validation_error", "At least one payment method is required.", 400)

    try:
        methods = [PaymentMethod(m) for m in raw_methods]
    except ValueError:
        raise ApiError("validation_error", "Unknown payment method.", 400)
    if default_method is not None:
        try:
            default = PaymentMethod(default_method)
        except ValueError:
            raise ApiError("validation_error", "Unknown default payment method.", 400)
        if default not in methods:
            raise ApiError("validation_error", "The default method must be in the list.", 400)
    else:
        default = methods[0]

    term.payment_methods = [
        TermPaymentMethod(method=m, is_default=(m == default)) for m in methods
    ]
    db.session.commit()
    return {"methods": serialize.term_out(term)["methods"]}
