"""Response serializers: model/object graph -> JSON-ready dicts.

Money is serialized as decimal strings and dates as ISO strings so the frontend keeps full
precision (docs/07-api.md). Kept out of the blueprints so controllers stay thin.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from app.services import calculation, validation


def _money(value: Decimal | None) -> str | None:
    return None if value is None else str(calculation.round2(value))


def _num(value: Decimal | None) -> str | None:
    return None if value is None else str(value)


def _iso(value: date | datetime | None) -> str | None:
    return None if value is None else value.isoformat()


def _enum(value) -> str | None:
    return None if value is None else value.value


# --------------------------------------------------------------------------- #
# Employees / bank / terms
# --------------------------------------------------------------------------- #
def bank_account_out(bank) -> dict | None:
    if bank is None:
        return None
    return {
        "id": str(bank.id),
        "bank_name": bank.bank_name,
        "bank_code": bank.bank_code,
        "branch_number": bank.branch_number,
        "account_number": bank.account_number,
        "account_holder_name": bank.account_holder_name,
    }


def ordered_bank_accounts(employee) -> list:
    """Oldest account first. A missing timestamp stays before dated rows."""
    return sorted(
        employee.bank_accounts,
        key=lambda bank: (
            bank.created_at.isoformat() if bank.created_at else "",
            str(bank.id),
        ),
    )


def bank_accounts_out(employee) -> list[dict]:
    return [bank_account_out(bank) for bank in ordered_bank_accounts(employee)]


def term_out(term) -> dict:
    return {
        "id": str(term.id),
        "component_key": term.component_key,
        "name": term.name,
        "category": _enum(term.category),
        "frequency": _enum(term.frequency),
        "amount_type": _enum(term.amount_type),
        "amount": _num(term.amount),
        "base_component_key": term.base_component_key,
        "payee": _enum(term.payee),
        "employee_share_rate": _num(term.employee_share_rate),
        "is_advance": bool(term.is_advance),
        "min_units": term.min_units,
        "is_active": term.is_active,
        "sort_order": term.sort_order,
        "methods": [
            {"method": _enum(m.method), "is_default": m.is_default}
            for m in sorted(term.payment_methods, key=lambda m: m.method.value)
        ],
    }


def employee_list_item(employee) -> dict:
    return {
        "id": str(employee.id),
        "first_name": employee.first_name,
        "last_name": employee.last_name,
        "work_start_date": _iso(employee.work_start_date),
        "is_active": employee.is_active,
    }


def employee_detail(employee, today=None) -> dict:
    sheets = sorted(
        employee.payment_sheets,
        key=lambda s: (s.period_year, s.period_month),
        reverse=True,
    )
    accounts = bank_accounts_out(employee)
    return {
        "id": str(employee.id),
        "first_name": employee.first_name,
        "last_name": employee.last_name,
        "work_start_date": _iso(employee.work_start_date),
        "is_active": employee.is_active,
        "created_at": _iso(employee.created_at),
        "bank_account": accounts[0] if accounts else None,
        "bank_accounts": accounts,
        "terms": [term_out(t) for t in sorted(employee.terms, key=lambda t: t.sort_order)],
        "sheets": [sheet_summary(s, today=today) for s in sheets],
    }


# --------------------------------------------------------------------------- #
# Payment sheets
# --------------------------------------------------------------------------- #
def sheet_summary(sheet, today=None) -> dict:
    """Compact payment-history row for Screen 2."""
    return {
        "id": str(sheet.id),
        "period": {"year": sheet.period_year, "month": sheet.period_month},
        "status": _enum(sheet.status),
        "overdue": validation.is_overdue(
            sheet.period_year, sheet.period_month, sheet.status, today=today
        ),
        "payee_totals": calculation.payee_totals(sheet),
    }


def _allowed_methods_by_component(employee) -> dict:
    out: dict = {}
    for term in employee.terms:
        methods = sorted(term.payment_methods, key=lambda m: m.method.value)
        out[term.component_key] = [m.method.value for m in methods]
    return out


def line_out(line, allowed_methods: list[str]) -> dict:
    demands = calculation.payment_demands(line) if line.is_summary else []
    status = (
        (
            "paid"
            if demands and all(_enum(d.payment_status) == "paid" for d in demands)
            else "unpaid"
        )
        if line.is_summary
        else _enum(line.payment_status)
    )
    return {
        "id": str(line.id),
        "component_key": line.component_key,
        "name": line.name,
        "payee": _enum(line.payee),
        "is_summary": bool(line.is_summary),
        "is_advance": bool(line.is_advance),
        "parent_line_id": str(line.parent_line_id) if line.parent_line_id else None,
        "demand_date": _iso(line.demand_date),
        "demand_kind": line.demand_kind,
        "unit_rate": _money(line.unit_rate),
        "units": _num(line.units),
        "minimum_units": _num(line.minimum_units),
        "calculated_amount": _money(line.calculated_amount),
        "employee_deduction": _money(line.employee_deduction),
        "payment_method": _enum(line.payment_method),
        "payment_status": status,
        "reference": line.reference,
        "cash_payment_date": _iso(line.cash_payment_date),
        "cash_reference": line.cash_reference,
        "paid_at": _iso(line.paid_at),
        "blockers": validation.line_blockers(line),
        "allowed_methods": allowed_methods,
    }


def sheet_detail(sheet, today=None) -> dict:
    allowed = _allowed_methods_by_component(sheet.employee)
    shabbat_term = next((t for t in sheet.employee.terms if t.component_key == "shabbat"), None)
    contract_minimum = shabbat_term.min_units if shabbat_term else None

    ordered_lines = sorted(
        sheet.lines,
        key=lambda line: (
            _term_order(sheet.employee, line.component_key),
            line.parent_line_id is not None,
            line.demand_date is None,
            line.demand_date or date.max,
        ),
    )
    sh_line = calculation.shabbat_line(sheet)
    shabbat_rows = []
    if sh_line is not None:
        shabbat_rows = [
            {
                "id": str(d.id),
                "date": _iso(d.shabbat_date),
                "is_selected": d.is_selected,
                "rate": _money(d.rate),
            }
            for d in sorted(sh_line.shabbat_details, key=lambda d: d.shabbat_date)
        ]

    can_close, blockers = validation.can_close(sheet)
    return {
        "id": str(sheet.id),
        "period": {"year": sheet.period_year, "month": sheet.period_month},
        "status": _enum(sheet.status),
        "obligated_days": _num(sheet.obligated_days),
        "days_in_month": calculation.days_in_month(sheet.period_year, sheet.period_month),
        "overdue": validation.is_overdue(
            sheet.period_year, sheet.period_month, sheet.status, today=today
        ),
        "lines": [line_out(line, allowed.get(line.component_key, [])) for line in ordered_lines],
        "shabbat": shabbat_rows,
        "shabbat_billing": calculation.shabbat_billing(sheet, contract_minimum),
        "weekly_demands": [
            {"date": _iso(d.demand_date)}
            for d in sorted(sheet.weekly_demands, key=lambda d: d.demand_date)
        ],
        "payee_totals": calculation.payee_totals(sheet),
        "validation": {"can_close": can_close, "blockers": blockers},
    }


def _term_order(employee, component_key: int) -> int:
    for t in employee.terms:
        if t.component_key == component_key:
            return t.sort_order
    return 999


# --------------------------------------------------------------------------- #
# Reference data
# --------------------------------------------------------------------------- #
def defaults_out(defaults) -> dict:
    return {
        "base_salary": _num(defaults.base_salary),
        "shabbat_rate": _num(defaults.shabbat_rate),
        "min_shabbatot": defaults.min_shabbatot,
        "pocket_money_weekly": _num(defaults.pocket_money_weekly),
        "food_weekly": _num(defaults.food_weekly),
        "national_insurance_percent": _num(defaults.national_insurance_percent),
        "national_insurance_base": defaults.national_insurance_base,
        "health_insurance_monthly": _num(defaults.health_insurance_monthly),
        "health_insurance_employee_share": _num(defaults.health_insurance_employee_share),
        "severance_percent": _num(defaults.severance_percent),
        "severance_base": defaults.severance_base,
    }
