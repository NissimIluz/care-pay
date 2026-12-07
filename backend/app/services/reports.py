"""Read-only, audience-specific monthly payment reports (D23, D31)."""

from decimal import Decimal
from types import SimpleNamespace

from app.errors import ApiError
from app.schemas import serialize
from app.services import calculation

PAYEES = {
    "employee": "Employee",
    "national_insurance": "National Insurance",
    "insurance_company": "Insurance company",
    "severance_fund": "Severance account",
}
METHODS = {"bank_transfer": "Bank transfer", "check": "Check", "cash": "Cash"}
STATUSES = {"open": "Open", "pending_approval": "Pending approval", "closed": "Closed"}
BLOCKERS = {
    "unpaid": "Not marked paid",
    "missing_reference": "Missing reference",
    "missing_cash_date": "Missing cash payment date",
}


def _visible(line, audience):
    return audience == "internal" or (
        line.component_key != "severance" and line.payee.value != "severance_fund"
    )


def _unit_label(line):
    if line["is_summary"]:
        return "Component total"
    if line["demand_kind"] == "minimum":
        return "Contract minimum adjustment"
    if line["demand_date"]:
        prefix = "Week starting" if line["demand_kind"] == "weekly" else "Shabbat"
        return f"{prefix} {line['demand_date']}"
    return "Monthly payment"


def _status_code(line, children):
    if line["is_summary"]:
        if not children and line["calculated_amount"] == "0.00":
            return "no_payment_due"
        if children and all(child["payment_status"] == "paid" for child in children):
            return "paid"
        if any(child["payment_status"] == "paid" for child in children):
            return "partially_paid"
        return "unpaid"
    return "paid" if line["payment_status"] == "paid" else "unpaid"


def _status(line, children):
    return {
        "paid": "Paid",
        "partially_paid": "Partially paid",
        "unpaid": "Unpaid",
        "no_payment_due": "No payment due",
    }[_status_code(line, children)]


def _method_amount(total, method, field) -> Decimal:
    for row in total["by_method"]:
        if row["payment_method"] == method:
            return Decimal(row[field])
    return Decimal("0.00")


def _method_bucket(total, method) -> dict | None:
    """Required, paid, and leftover for one method. Omitted when both required and paid are zero."""
    to_pay = _method_amount(total, method, "to_pay")
    paid = _method_amount(total, method, "paid")
    if to_pay == 0 and paid == 0:
        return None
    remaining = _method_amount(total, method, "remaining")
    return {
        "to_pay": str(calculation.round2(to_pay)),
        "paid": str(calculation.round2(paid)),
        "remaining": str(calculation.round2(remaining)) if remaining > 0 else None,
    }


def _paid_bank_transfers(lines) -> list[dict]:
    """One entry per employee bank transfer already marked paid, in sheet order."""
    transfers = []
    for line in lines or []:
        if (
            line.get("payee") != "employee"
            or line.get("is_summary")
            or line.get("payment_method") != "bank_transfer"
            or line.get("payment_status") != "paid"
        ):
            continue
        amount = Decimal(line.get("calculated_amount") or "0")
        if amount == 0:
            continue
        transfers.append(
            {
                "reference": line.get("reference") or "",
                "amount": str(calculation.round2(amount)),
            }
        )
    return transfers


def _transfer_instructions(totals, employee, internal: bool, lines=None) -> dict:
    """How the employee is paid, below the payee table (D31, D42).

    Cash and check each show what is required, what was paid, and what is left when that
    leftover is not zero. A method with nothing required and nothing paid is omitted.
    Each bank transfer already marked paid is its own line. The bank figure is only what
    remains to pay by bank transfer, so a transfer already made is not added again.
    Other payees appear only on the internal report, each at the bank transfer still left.
    """
    by_payee = {total["payee"]: total for total in totals}
    employee_total = by_payee.get("employee")
    amount = Decimal("0.00")
    cash = None
    check = None
    exceeds = False
    if employee_total is not None:
        cash = _method_bucket(employee_total, "cash")
        check = _method_bucket(employee_total, "check")
        amount = (
            Decimal(employee_total["remaining"])
            - _method_amount(employee_total, "cash", "remaining")
            - _method_amount(employee_total, "check", "remaining")
            - _method_amount(employee_total, None, "remaining")
        )
        exceeds = amount < 0
        if exceeds:
            amount = Decimal("0.00")
    instructions = {
        "employee_amount": str(calculation.round2(amount)),
        "show_bank_remaining": amount > 0 or exceeds,
        "cash": cash,
        "check": check,
        "bank_transfers": _paid_bank_transfers(lines),
        "deduction_exceeds_transfer": exceeds,
        "banks": serialize.bank_accounts_out(employee),
        "other_payees": [],
    }
    if internal:
        instructions["other_payees"] = [
            {
                "payee": payee,
                "amount": str(
                    calculation.round2(
                        _method_amount(by_payee[payee], "bank_transfer", "remaining")
                    )
                ),
            }
            for payee in ("national_insurance", "insurance_company", "severance_fund")
            if payee in by_payee
        ]
    return instructions


def build_report(sheet, audience):
    """Project before rendering so an employee document never contains severance data."""
    if audience not in {"employee", "internal"}:
        raise ApiError("not_found", "Report type not found.", 404)
    internal = audience == "internal"
    visible_models = [line for line in sheet.lines if _visible(line, audience)]
    visible_ids = {str(line.id) for line in visible_models}
    data = serialize.sheet_detail(sheet)
    lines = [line for line in data["lines"] if line["id"] in visible_ids]
    rows = []
    for line in lines:
        children = [child for child in lines if child["parent_line_id"] == line["id"]]
        show_evidence = not line["is_summary"] and (internal or line["payment_status"] == "paid")
        receipt = line["cash_reference"] if line["payment_method"] == "cash" else line["reference"]
        rows.append(
            {
                "id": line["id"],
                "name": line["name"],
                "component_key": line["component_key"],
                "demand_kind": line["demand_kind"],
                "demand_date": line["demand_date"],
                "unit": _unit_label(line),
                "is_summary": line["is_summary"],
                "is_child": bool(line["parent_line_id"]),
                "payee_code": line["payee"],
                "payee": PAYEES[line["payee"]],
                "amount": line["calculated_amount"],
                "status_code": _status_code(line, children),
                "status": _status(line, children),
                "method_code": line["payment_method"],
                "method": "Per demand"
                if line["is_summary"]
                else METHODS.get(line["payment_method"], "Not selected"),
                "reference": receipt if show_evidence else None,
                "cash_date": line["cash_payment_date"]
                if show_evidence and line["payment_method"] == "cash"
                else None,
                "deduction": line["employee_deduction"],
                "audit": line if internal else None,
            }
        )
    # Reuse the calculation read model so deductions and paid amounts retain D17/D21 semantics.
    totals = calculation.payee_totals(SimpleNamespace(lines=visible_models))
    if not internal:
        totals = [total for total in totals if total["payee"] != "severance_fund"]
    row_names = {row["id"]: f"{row['name']} - {row['unit']}" for row in rows}
    report = {
        "internal": internal,
        "title": "Internal payment report" if internal else "Employee payment report",
        "employee_name": f"{sheet.employee.first_name} {sheet.employee.last_name}",
        "work_start_date": sheet.employee.work_start_date.isoformat(),
        "period": f"{sheet.period_year:04d}-{sheet.period_month:02d}",
        "sheet_status": STATUSES[data["status"]],
        "status_code": data["status"],
        "overdue": data["overdue"],
        "obligated_days": data["obligated_days"],
        "days_in_month": data["days_in_month"],
        "rows": rows,
        "totals": totals,
        "transfers": _transfer_instructions(totals, sheet.employee, internal, data["lines"]),
        "shabbat_billing": data["shabbat_billing"],
    }
    if internal:
        banks = serialize.bank_accounts_out(sheet.employee)
        report["audit"] = {
            "employee_id": str(sheet.employee_id),
            "sheet_id": str(sheet.id),
            "created_at": serialize._iso(sheet.created_at),
            "updated_at": serialize._iso(sheet.updated_at),
            "closed_at": serialize._iso(sheet.closed_at),
            "bank": banks[0] if banks else None,
            "banks": banks,
            "shabbat": data["shabbat"],
            "weekly_demands": data["weekly_demands"],
            "can_close": data["validation"]["can_close"],
            "blockers": [
                {
                    "line_id": blocker["line_id"],
                    "reason_code": blocker["reason"],
                    "line": row_names.get(blocker["line_id"], blocker["line_id"]),
                    "reason": BLOCKERS.get(blocker["reason"], blocker["reason"]),
                }
                for blocker in data["validation"]["blockers"]
            ],
        }
    return report


def build_payslip(sheet):
    """Employee-facing summary laid out like a payslip (D41).

    Derived from stored sheet amounts like the other reports (D23). This is a courtesy
    document, not a statutory Israeli pay slip (there is no obligation to issue one). It
    presents the same employee projection as the employee report, grouped the way a payslip
    reads: gross earnings are the employee-payee components, deductions are their
    withheld employee share, and net pay is the employee payee total, which is gross earnings
    minus those deductions (D17). Severance is never shown to the employee (D31). Employer
    remittances (National Insurance, health insurance) are listed for information only and are
    not part of net pay. Nothing is recalculated or mutated.
    """
    data = serialize.sheet_detail(sheet)
    roots = [line for line in data["lines"] if line["parent_line_id"] is None]

    earnings = [
        {
            "name": line["name"],
            "component_key": line["component_key"],
            "units": line["units"],
            "unit_rate": line["unit_rate"],
            "amount": line["calculated_amount"],
        }
        for line in roots
        if line["payee"] == "employee" and not line.get("is_advance")
    ]
    deductions = [
        {"name": line["name"], "component_key": line["component_key"], "amount": line["employee_deduction"]}
        for line in roots
        if line["employee_deduction"] not in (None, "0.00")
    ]

    # Drop severance before anything employee-facing is derived (D31).
    totals = [total for total in data["payee_totals"] if total["payee"] != "severance_fund"]
    employee_total = next((total for total in totals if total["payee"] == "employee"), None)

    gross = sum((Decimal(item["amount"]) for item in earnings), Decimal(0))
    deductions_total = sum((Decimal(item["amount"]) for item in deductions), Decimal(0))
    # Prefer the authoritative employee total so net matches the employee report exactly.
    net = (
        Decimal(employee_total["to_pay"])
        if employee_total is not None
        else gross - deductions_total
    )

    return {
        "title": "Like a payslip",
        "employee_name": f"{sheet.employee.first_name} {sheet.employee.last_name}",
        "work_start_date": sheet.employee.work_start_date.isoformat(),
        "period": f"{sheet.period_year:04d}-{sheet.period_month:02d}",
        "sheet_status": STATUSES[data["status"]],
        "status_code": data["status"],
        "overdue": data["overdue"],
        "obligated_days": data["obligated_days"],
        "days_in_month": data["days_in_month"],
        "earnings": earnings,
        "gross": str(calculation.round2(gross)),
        "deductions": deductions,
        "deductions_total": str(calculation.round2(deductions_total)),
        "net": str(calculation.round2(net)),
        "contributions": [
            {"payee": total["payee"], "amount": total["to_pay"]}
            for total in totals
            if total["payee"] != "employee"
        ],
        "transfers": _transfer_instructions(totals, sheet.employee, False, data["lines"]),
    }
