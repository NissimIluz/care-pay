"""Calculation-engine and rule tests.

The worked examples from docs/05-payment-sheet.md section 8 must reproduce exactly. These run
on in-memory model instances (no database), so they pin the pure business logic.
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from app.config import EmploymentDefaults
from app.models.employee import Employee
from app.models.enums import LinePaymentStatus, PaymentMethod, SheetStatus
from app.services import calculation, validation
from app.services.reports import _transfer_instructions
from app.services.term_initializer import seed_employee_terms


class _NullSession:
    def add(self, _obj):  # seed_employee_terms calls session.add
        pass


def _doc_defaults() -> EmploymentDefaults:
    """Pin the docs/05 worked-example values so tests ignore any ambient .env override."""
    return EmploymentDefaults(
        base_salary=Decimal("6500"),
        shabbat_rate=Decimal("440"),
        min_shabbatot=3,
        pocket_money_weekly=Decimal("100"),
        food_weekly=Decimal("200"),
        national_insurance_percent=Decimal("3.6"),
        national_insurance_base="base_salary",
        health_insurance_monthly=Decimal("280"),
        health_insurance_employee_share=Decimal("0.5"),
        severance_percent=Decimal("8.33"),
        severance_base="base_salary",
    )


def _make_employee(work_start: date) -> Employee:
    emp = Employee(first_name="Test", last_name="Worker", work_start_date=work_start)
    emp.id = uuid.uuid4()
    emp.terms = seed_employee_terms(emp.id, _doc_defaults(), _NullSession())
    return emp


def _amounts(sheet) -> dict[str, Decimal]:
    return {line.component_key: line.calculated_amount for line in sheet.lines
            if line.parent_line_id is None}


def _totals(sheet) -> dict[str, str]:
    return {t["payee"]: t["to_pay"] for t in calculation.payee_totals(sheet)}


def _line(sheet, key):
    return next(line for line in sheet.lines if line.component_key == key)


# --------------------------------------------------------------------------- #
# docs/05 section 8a - full month
# --------------------------------------------------------------------------- #
def test_worked_example_full_month():
    # Employment starts before the month; Feb 2026 has 4 Tuesdays and 4 Saturdays.
    emp = _make_employee(date(2026, 1, 6))  # a Tuesday
    sheet = calculation.build_sheet(emp, 2026, 2, None)

    amounts = _amounts(sheet)
    assert amounts["base_salary"] == Decimal("6500.00")
    assert amounts["shabbat"] == Decimal("1760.00")  # 4 selected * 440
    assert amounts["pocket_money"] == Decimal("400.00")  # 4 * 100
    assert amounts["food"] == Decimal("800.00")  # 4 * 200
    assert amounts["national_insurance"] == Decimal("370.13")  # 3.6% of every other amount
    assert amounts["health_insurance"] == Decimal("280.00")
    assert amounts["severance"] == Decimal("541.45")  # 8.33% * 6500

    assert _line(sheet, "health_insurance").employee_deduction == Decimal("140.00")

    totals = _totals(sheet)
    assert totals["employee"] == "9320.00"
    assert totals["national_insurance"] == "370.13"
    assert totals["insurance_company"] == "280.00"
    assert totals["severance_fund"] == "541.45"


# --------------------------------------------------------------------------- #
# docs/05 section 8b - partial first month, start Tuesday 20 Jan 2026
# --------------------------------------------------------------------------- #
def test_worked_example_partial_month_start_20_jan_2026():
    emp = _make_employee(date(2026, 1, 20))  # a Tuesday
    sheet = calculation.build_sheet(emp, 2026, 1, None)

    assert sheet.obligated_days == Decimal("12.00")
    assert calculation.days_in_month(2026, 1) == 31
    assert len(sheet.weekly_demands) == 2  # 20 Jan, 27 Jan

    amounts = _amounts(sheet)
    assert amounts["base_salary"] == Decimal("2516.13")
    assert amounts["shabbat"] == Decimal("880.00")  # 2 selected * 440; minimum 1.16 is not charged
    assert amounts["pocket_money"] == Decimal("200.00")
    assert amounts["food"] == Decimal("400.00")
    assert amounts["national_insurance"] == Decimal("155.31")
    assert amounts["health_insurance"] == Decimal("108.39")
    assert amounts["severance"] == Decimal("209.59")  # 8.33% * 2516.13

    assert _line(sheet, "health_insurance").employee_deduction == Decimal("54.20")
    assert _line(sheet, "shabbat").minimum_units == Decimal("1.16")

    assert _totals(sheet)["employee"] == "3941.93"

    # Both Shabbatot selected and above the prorated minimum -> no explanation needed.
    billing = calculation.shabbat_billing(sheet, contract_minimum=3)
    assert billing["needs_explanation"] is False


# --------------------------------------------------------------------------- #
# docs/05 section 8b variant - only 1 Shabbat selected
# --------------------------------------------------------------------------- #
def test_shabbat_shortfall_is_a_note_and_is_not_charged():
    emp = _make_employee(date(2026, 1, 20))
    sheet = calculation.build_sheet(emp, 2026, 1, None)

    shabbat = _line(sheet, "shabbat")
    # Deselect one of the two Shabbatot. The prorated minimum is 1.16.
    shabbat.shabbat_details[0].is_selected = False
    calculation.recompute_shabbat_line(shabbat)

    assert shabbat.units == Decimal("1")
    assert shabbat.calculated_amount == Decimal("440.00")
    assert _totals(sheet)["employee"] == "3501.93"
    assert [child.demand_kind for child in calculation.payment_demands(shabbat)] == ["shabbat"]

    billing = calculation.shabbat_billing(sheet, contract_minimum=3)
    assert billing["needs_explanation"] is True
    assert billing["selected_count"] == 1
    assert billing["billed_units"] == "1.00"
    assert billing["required_units"] == "1.16"
    assert billing["explanation"] == (
        "1 Shabbat was selected. The contract minimum is 3, "
        "prorated to 1.16 because this period covers 12.00 of 31 days. "
        "The shortfall is not charged."
    )


def test_obligated_days_recompute_changes_prorated_amounts():
    emp = _make_employee(date(2026, 1, 20))
    sheet = calculation.build_sheet(emp, 2026, 1, None)
    sheet.employee = emp  # a DB-loaded sheet has its employee; wire it for the in-memory test

    # Operator overrides obligated days to a full month.
    sheet.obligated_days = Decimal("31.00")
    calculation.recompute_prorated_lines(sheet)

    amounts = _amounts(sheet)
    assert amounts["base_salary"] == Decimal("6500.00")
    assert amounts["shabbat"] == Decimal("880.00")  # still the two selected Shabbatot
    assert amounts["national_insurance"] == Decimal("316.85")
    assert amounts["severance"] == Decimal("541.45")
    # Weekly demands are not prorated (D10): still the two January Tuesdays.
    assert amounts["pocket_money"] == Decimal("200.00")


def test_period_before_work_start_is_rejected():
    emp = _make_employee(date(2026, 3, 1))
    try:
        calculation.build_sheet(emp, 2026, 1, None)
    except ValueError:
        return
    raise AssertionError("Expected ValueError for a period before work start")


# --------------------------------------------------------------------------- #
# docs/05 section 7 - overdue rule (D12/D15)
# --------------------------------------------------------------------------- #
def test_overdue_warning_rule():
    O = SheetStatus.open
    P = SheetStatus.pending_approval

    # Current month and next month never warn.
    assert validation.is_overdue(2027, 1, O, today=date(2027, 1, 15)) is False
    assert validation.is_overdue(2027, 2, O, today=date(2027, 1, 15)) is False

    # Previous month: OK before the 10th, overdue on/after the 10th (inclusive).
    assert validation.is_overdue(2026, 12, O, today=date(2027, 1, 9)) is False
    assert validation.is_overdue(2026, 12, O, today=date(2027, 1, 10)) is True
    assert validation.is_overdue(2026, 12, P, today=date(2027, 1, 10)) is True

    # Two or more months old: always overdue.
    assert validation.is_overdue(2026, 11, O, today=date(2027, 1, 9)) is True

    # Closed never warns.
    assert validation.is_overdue(2026, 11, SheetStatus.closed, today=date(2027, 6, 1)) is False


def test_advance_counts_only_after_it_is_paid_and_stays_out_of_national_insurance():
    emp = _make_employee(date(2026, 1, 6))
    for term in emp.terms:
        if term.component_key in {"pocket_money", "food"}:
            term.is_advance = True
    sheet = calculation.build_sheet(emp, 2026, 2, None)

    assert _line(sheet, "pocket_money").is_advance is True
    assert _line(sheet, "base_salary").is_advance is False
    children = [
        line for line in sheet.lines if line.parent_line_id == _line(sheet, "pocket_money").id
    ]
    assert children and all(child.is_advance for child in children)
    # 10,281.45 without pocket money and food is 9,081.45; 3.6% is 326.93.
    assert _amounts(sheet)["national_insurance"] == Decimal("326.93")

    before = next(t for t in calculation.payee_totals(sheet) if t["payee"] == "employee")
    assert before["to_pay"] == "8120.00"
    assert before["paid"] == "0.00"
    assert before["remaining"] == "8120.00"

    _, blockers = validation.can_close(sheet)
    unpaid_ids = {item["line_id"] for item in blockers if item["reason"] == "unpaid"}
    advance_ids = {str(line.id) for line in sheet.lines if line.is_advance and not line.is_summary}
    assert advance_ids.isdisjoint(unpaid_ids)

    paid = children[0]
    paid.payment_status = LinePaymentStatus.paid
    paid.payment_method = PaymentMethod.cash
    after = next(t for t in calculation.payee_totals(sheet) if t["payee"] == "employee")
    assert after["to_pay"] == "8120.00"
    assert after["paid"] == "100.00"
    assert after["remaining"] == "8020.00"
    assert after["advance_adjustment"] == "-100.00"
    assert after["advances_paid_outside_bank"] == "100.00"
    assert "missing_cash_date" in validation.line_blockers(paid)

    emp.bank_accounts = []
    transfer = _transfer_instructions(calculation.payee_totals(sheet), emp, False)
    assert transfer["cash"]["to_pay"] == "100.00"
    assert transfer["cash"]["paid"] == "100.00"
    assert transfer["cash"]["remaining"] is None
    assert transfer["check"] is None
    assert transfer["employee_amount"] == "8020.00"

    paid.payment_method = PaymentMethod.bank_transfer
    paid.reference = "ADV-1"
    bank_paid = next(t for t in calculation.payee_totals(sheet) if t["payee"] == "employee")
    assert bank_paid["advances_paid_outside_bank"] == "0.00"
    bank_transfer = _transfer_instructions(
        calculation.payee_totals(sheet),
        emp,
        False,
        [
            {
                "payee": "employee",
                "is_summary": False,
                "payment_method": "bank_transfer",
                "payment_status": "paid",
                "calculated_amount": "100.00",
                "reference": "ADV-1",
            }
        ],
    )
    assert bank_transfer["cash"] is None
    assert bank_transfer["bank_transfers"] == [{"reference": "ADV-1", "amount": "100.00"}]
    # The 100 was already transferred, so it is not added on top of what is left.
    assert bank_transfer["employee_amount"] == "8020.00"
