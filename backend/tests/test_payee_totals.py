"""Payment-method totals use payable rows and reconcile to the existing net payee totals."""

from datetime import date
from decimal import Decimal

from app.models.enums import LinePaymentStatus, PayeeType, PaymentMethod
from app.models.payment_sheet_line import PaymentSheetLine
from app.services import calculation
from tests.test_calculation import _make_employee


def _sheet():
    return calculation.build_sheet(_make_employee(date(2026, 11, 23)), 2026, 11, None)


def _employee_total(sheet):
    return next(total for total in calculation.payee_totals(sheet) if total["payee"] == "employee")


def test_two_pocket_money_weeks_split_between_paid_cash_and_unpaid_transfer():
    sheet = _sheet()
    summary = next(line for line in sheet.lines if line.component_key == "pocket_money")
    demands = calculation.payment_demands(summary)
    sheet.lines = [summary, *demands]
    demands[0].payment_method = PaymentMethod.cash
    demands[0].payment_status = LinePaymentStatus.paid
    total = _employee_total(sheet)
    assert total == {
        "payee": "employee",
        "to_pay": "200.00",
        "paid": "100.00",
        "remaining": "100.00",
        "deduction_adjustment": "0.00",
        "advance_adjustment": "0.00",
        "advances_paid_outside_bank": "0.00",
        "by_method": [
            {
                "payment_method": "bank_transfer",
                "to_pay": "100.00",
                "paid": "0.00",
                "remaining": "100.00",
            },
            {"payment_method": "cash", "to_pay": "100.00", "paid": "100.00", "remaining": "0.00"},
        ],
    }


def test_method_totals_reconcile_with_net_employee_total_and_all_other_payees():
    sheet = _sheet()
    # Different components sharing the same method belong in a single method subtotal.
    for line in sheet.lines:
        if line.parent_line_id and line.component_key in {"food", "pocket_money"}:
            line.payment_method = PaymentMethod.cash
            line.payment_status = LinePaymentStatus.paid
    for total in calculation.payee_totals(sheet):
        adjustment = Decimal(total["deduction_adjustment"])
        assert sum(Decimal(m["to_pay"]) for m in total["by_method"]) + adjustment == Decimal(
            total["to_pay"]
        )
        assert sum(Decimal(m["paid"]) for m in total["by_method"]) == Decimal(total["paid"])
        assert sum(Decimal(m["remaining"]) for m in total["by_method"]) + adjustment == Decimal(
            total["remaining"]
        )
        if total["payee"] == "employee":
            assert adjustment == Decimal("-37.34")
            assert total["by_method"][1] == {
                "payment_method": "cash",
                "to_pay": "600.00",
                "paid": "600.00",
                "remaining": "0.00",
            }
        else:
            assert adjustment == 0
            assert len(total["by_method"]) == 1
            assert total["by_method"][0]["payment_method"] == "bank_transfer"


def test_unselected_methods_checks_and_legacy_rows_are_counted_without_inventing_groups():
    sheet = _sheet()
    sheet.lines = [
        PaymentSheetLine(
            name="Legacy food",
            component_key="food",
            payee=PayeeType.employee,
            calculated_amount=Decimal("100.01"),
            payment_method=PaymentMethod.check,
            payment_status=LinePaymentStatus.paid,
        ),
        PaymentSheetLine(
            name="Legacy base",
            component_key="base_salary",
            payee=PayeeType.employee,
            calculated_amount=Decimal("100.02"),
            payment_method=None,
            payment_status=LinePaymentStatus.unpaid,
        ),
    ]
    total = _employee_total(sheet)
    assert total["to_pay"] == "200.03"
    assert total["remaining"] == "100.02"
    assert total["by_method"] == [
        {"payment_method": "check", "to_pay": "100.01", "paid": "100.01", "remaining": "0.00"},
        {"payment_method": None, "to_pay": "100.02", "paid": "0.00", "remaining": "100.02"},
    ]
    others = [t for t in calculation.payee_totals(sheet) if t["payee"] != "employee"]
    assert all(total["by_method"] == [] for total in others)


def test_empty_shabbat_summary_is_not_assigned_to_its_old_default_method():
    sheet = _sheet()
    summary = calculation.shabbat_line(sheet)
    for detail in summary.shabbat_details:
        detail.is_selected = False
    summary.minimum_units = Decimal(0)
    calculation.recompute_shabbat_line(summary)
    sheet.lines = [summary]
    total = _employee_total(sheet)
    assert total["to_pay"] == "0.00"
    assert total["by_method"] == []
