"""Employee + bank-account endpoints. Contract: docs/07-api.md (Employees).

Controllers stay thin: validate input, call a service, serialize the result.
"""
from __future__ import annotations

from datetime import date

from flask import Blueprint, current_app, request

from app.blueprints._helpers import get_employee_or_404, parse_date, require_json
from app.extensions import db
from app.models.bank_account import BankAccount
from app.models.employee import Employee
from app.schemas import serialize
from app.services.term_initializer import seed_employee_terms

bp = Blueprint("employees", __name__, url_prefix="/api/employees")


@bp.get("")
def list_employees():
    employees = (
        db.session.query(Employee)
        .order_by(Employee.last_name, Employee.first_name)
        .all()
    )
    return {"employees": [serialize.employee_list_item(e) for e in employees]}


@bp.post("")
def create_employee():
    body = require_json()
    first_name = (body.get("first_name") or "").strip()
    last_name = (body.get("last_name") or "").strip()
    if not first_name or not last_name:
        from app.errors import ApiError

        raise ApiError("validation_error", "first_name and last_name are required.", 400)
    work_start = parse_date(body.get("work_start_date"), "work_start_date")

    employee = Employee(
        first_name=first_name, last_name=last_name, work_start_date=work_start
    )
    db.session.add(employee)
    db.session.flush()  # assign employee.id

    bank = body.get("bank_account") or {}
    if any(bank.get(k) for k in BANK_FIELDS):
        db.session.add(_build_bank(employee.id, bank))

    seed_employee_terms(employee.id, current_app.config["EMPLOYMENT_DEFAULTS"], db.session)
    db.session.commit()
    db.session.refresh(employee)
    return serialize.employee_detail(employee), 201


@bp.get("/<uuid:employee_id>")
def get_employee(employee_id):
    employee = get_employee_or_404(employee_id)
    return serialize.employee_detail(employee)


@bp.patch("/<uuid:employee_id>")
def update_employee(employee_id):
    employee = get_employee_or_404(employee_id)
    body = require_json()
    if "first_name" in body:
        employee.first_name = (body["first_name"] or "").strip() or employee.first_name
    if "last_name" in body:
        employee.last_name = (body["last_name"] or "").strip() or employee.last_name
    if "work_start_date" in body:
        employee.work_start_date = parse_date(body["work_start_date"], "work_start_date")
    if "is_active" in body:
        employee.is_active = bool(body["is_active"])
    db.session.commit()
    return serialize.employee_detail(employee)


@bp.get("/<uuid:employee_id>/bank-account")
def get_bank_account(employee_id):
    employee = get_employee_or_404(employee_id)
    accounts = serialize.bank_accounts_out(employee)
    return {
        "bank_account": accounts[0] if accounts else None,
        "bank_accounts": accounts,
    }


@bp.post("/<uuid:employee_id>/bank-accounts")
def add_bank_account(employee_id):
    """Insert one bank account. Existing rows are left unchanged."""
    employee = get_employee_or_404(employee_id)
    values = _bank_values(require_json())
    if not any(values.values()):
        from app.errors import ApiError

        raise ApiError("validation_error", "Enter at least one bank detail.", 400)
    account = BankAccount(employee_id=employee.id, **values)
    db.session.add(account)
    db.session.commit()
    return {"bank_account": serialize.bank_account_out(account)}, 201


@bp.put("/<uuid:employee_id>/bank-account")
def put_bank_account(employee_id):
    employee = get_employee_or_404(employee_id)
    body = require_json()
    accounts = serialize.ordered_bank_accounts(employee)
    if not accounts:
        account = _build_bank(employee.id, body)
        db.session.add(account)
    else:
        account = accounts[0]
        for field in BANK_FIELDS:
            setattr(account, field, body.get(field))
    db.session.commit()
    return {"bank_account": serialize.bank_account_out(account)}


BANK_FIELDS = (
    "bank_name",
    "bank_code",
    "branch_number",
    "account_number",
    "account_holder_name",
)


def _bank_values(body: dict) -> dict:
    values = {}
    for field in BANK_FIELDS:
        raw = body.get(field)
        if raw is None:
            values[field] = None
        else:
            text = str(raw).strip()
            values[field] = text or None
    return values


def _build_bank(employee_id, body: dict) -> BankAccount:
    return BankAccount(employee_id=employee_id, **_bank_values(body))
