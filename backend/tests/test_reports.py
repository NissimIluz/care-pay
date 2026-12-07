"""Reports use local SQLite fixtures; exports never hit the configured database or an LLM."""

from decimal import Decimal

import pytest

from app.extensions import db
from app.models.bank_account import BankAccount
from app.models.enums import SheetStatus
from app.services.reports import build_payslip, build_report
from tests.test_payment_demands import _component
from tests.test_payment_demands import payroll as payroll  # noqa: PLC0414 - explicit pytest fixture re-export


def test_employee_report_excludes_severance_from_content_and_totals_but_keeps_insurance(payroll):
    client, path, sheet = payroll
    severance = next(line for line in sheet.lines if line.component_key == "severance")
    severance.reference = "PRIVATE-SEVERANCE-REFERENCE"
    db.session.commit()
    before = client.get(path).json
    response = client.get(f"{path}/reports/employee")
    assert response.status_code == 200
    assert response.content_type == "text/html; charset=utf-8"
    html = response.get_data(as_text=True)
    assert "Employee payment report" in html
    assert "Test Worker" in html
    assert "2026-11" in html
    assert "National Insurance" in html
    assert "Insurance company" in html
    assert "Employee share: 37.34 ILS" in html
    assert "Employee deductions" in html
    assert "Severance" not in html
    assert "severance" not in html
    assert str(severance.id) not in html
    assert "PRIVATE-SEVERANCE-REFERENCE" not in html
    report = build_report(sheet, "employee")
    assert [t["payee"] for t in report["totals"]] == [
        "employee",
        "national_insurance",
        "insurance_company",
    ]
    expected = [t for t in before["payee_totals"] if t["payee"] != "severance_fund"]
    assert report["totals"] == expected
    assert client.get(path).json == before


def test_report_distinguishes_partial_payments_and_uses_paid_cash_or_transfer_receipts(payroll):
    client, path, sheet = payroll
    _, pocket = _component(client.get(path).json, "pocket_money")
    _, food = _component(client.get(path).json, "food")
    assert (
        client.patch(
            f"{path}/lines/{pocket[0]['id']}",
            json={
                "payment_method": "cash",
                "cash_payment_date": "2026-11-23",
                "cash_reference": "PAID-CASH-RECEIPT",
                "payment_status": "paid",
            },
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"{path}/lines/{food[0]['id']}",
            json={"reference": "PAID-BANK-RECEIPT", "payment_status": "paid"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"{path}/lines/{pocket[1]['id']}", json={"reference": "UNPAID-DRAFT-NOT-A-RECEIPT"}
        ).status_code
        == 200
    )
    response = client.get(f"{path}/reports/employee")
    html = response.get_data(as_text=True)
    assert "Partially paid" in html
    assert "PAID-CASH-RECEIPT" in html
    assert "PAID-BANK-RECEIPT" in html
    assert "2026-11-23" in html
    assert "UNPAID-DRAFT-NOT-A-RECEIPT" not in html
    rows = {row["id"]: row for row in build_report(sheet, "employee")["rows"]}
    assert rows[pocket[0]["id"]]["status"] == "Paid"
    assert rows[pocket[1]["id"]]["status"] == "Unpaid"
    assert rows[pocket[0]["parent_line_id"]]["status"] == "Partially paid"
    assert rows[pocket[0]["id"]]["reference"] == "PAID-CASH-RECEIPT"
    assert rows[pocket[1]["id"]]["reference"] is None
    assert "UNPAID-DRAFT-NOT-A-RECEIPT" in client.get(f"{path}/reports/internal").get_data(
        as_text=True
    )


def test_internal_report_contains_all_payment_rows_statuses_and_audit_data(payroll):
    client, path, sheet = payroll
    sheet.employee.bank_accounts.append(
        BankAccount(
            bank_name="Internal Bank", account_number="INTERNAL-ACCOUNT-123", branch_number="456"
        )
    )
    severance = next(line for line in sheet.lines if line.component_key == "severance")
    assert (
        client.patch(
            f"{path}/lines/{severance.id}",
            json={"reference": "SEVERANCE-PAID-RECEIPT", "payment_status": "paid"},
        ).status_code
        == 200
    )
    html = client.get(f"{path}/reports/internal").get_data(as_text=True)
    assert "Internal payment report" in html
    assert "Severance account" in html
    assert "SEVERANCE-PAID-RECEIPT" in html
    assert "INTERNAL-ACCOUNT-123" in html
    assert "Calculation and payment audit" in html
    assert "Weekly demand dates" in html
    assert "Eligible Shabbat" in html
    assert "Validation" in html
    assert "Not marked paid" in html
    assert "Paid at (UTC)" in html
    assert str(sheet.id) in html
    report = build_report(sheet, "internal")
    assert len(report["rows"]) == len(sheet.lines)
    assert report["audit"]["bank"]["account_number"] == "INTERNAL-ACCOUNT-123"
    assert len(report["totals"]) == 4


def test_user_supplied_names_and_references_are_escaped_and_export_is_not_cached(payroll):
    client, path, sheet = payroll
    script = '<script>alert("unsafe")</script>'
    sheet.employee.first_name = script
    db.session.commit()
    _, pocket = _component(client.get(path).json, "pocket_money")
    assert (
        client.patch(
            f"{path}/lines/{pocket[0]['id']}", json={"reference": script, "payment_status": "paid"}
        ).status_code
        == 200
    )
    for audience in ["employee", "internal", "payslip"]:
        response = client.get(f"{path}/reports/{audience}")
        html = response.get_data(as_text=True)
        assert script not in html
        assert "&lt;script&gt;" in html
        assert 'onclick="window.print()"' in html
        assert "@media print" in html
        assert "Print / Save as PDF" in html
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["Referrer-Policy"] == "no-referrer"
        assert response.headers["Content-Disposition"].startswith("inline;")
        assert "Pay now" not in html
        assert "https://" not in html  # no remote fonts, scripts or other third-party assets


@pytest.mark.parametrize(
    "status", [SheetStatus.open, SheetStatus.pending_approval, SheetStatus.closed]
)
def test_reports_work_in_every_lifecycle_state_without_recalculating_or_mutating(payroll, status):
    client, path, sheet = payroll
    sheet.status = status
    next(t for t in sheet.employee.terms if t.component_key == "pocket_money").amount = 999
    db.session.commit()
    before = client.get(path).json
    for audience in ["employee", "internal", "payslip"]:
        response = client.get(f"{path}/reports/{audience}")
        assert response.status_code == 200
        assert client.get(path).json == before
        assert "999.00" not in response.get_data(as_text=True)


def test_severance_filter_uses_payee_as_well_as_component_key(payroll):
    client, path, sheet = payroll
    severance = next(line for line in sheet.lines if line.component_key == "severance")
    severance.component_key = "custom_fund_component"
    severance.name = "PRIVATE-CUSTOM-FUND"
    db.session.commit()
    assert "PRIVATE-CUSTOM-FUND" not in client.get(f"{path}/reports/employee").get_data(
        as_text=True
    )
    assert "PRIVATE-CUSTOM-FUND" in client.get(f"{path}/reports/internal").get_data(as_text=True)


def test_reports_list_the_employee_bank_transfer_below_payee_totals(payroll):
    client, path, sheet = payroll
    sheet.employee.bank_accounts.append(
        BankAccount(
            bank_name="Leumi",
            bank_code="10",
            branch_number="800",
            account_number="111111",
            account_holder_name="Test Worker",
        )
    )
    db.session.commit()

    employee_report = build_report(sheet, "employee")
    employee_total = next(t for t in employee_report["totals"] if t["payee"] == "employee")
    bank = next(
        m["to_pay"] for m in employee_total["by_method"] if m["payment_method"] == "bank_transfer"
    )
    expected = Decimal(bank) + Decimal(employee_total["deduction_adjustment"])
    assert Decimal(employee_report["transfers"]["employee_amount"]) == expected
    assert employee_report["transfers"]["banks"][0]["account_number"] == "111111"
    assert employee_report["transfers"]["other_payees"] == []

    employee_html = client.get(f"{path}/reports/employee").get_data(as_text=True)
    transfer_section = employee_html.split("Payment to the employee", 1)[1].split(
        "Payment details", 1
    )[0]
    assert "Remaining to pay by bank transfer" in transfer_section
    assert 'class="pay-name">Cash' not in transfer_section
    assert 'class="pay-name">Check' not in transfer_section
    assert "Bank transfer made" not in transfer_section
    assert f"{expected:,.2f}" in transfer_section
    assert "Leumi" in transfer_section
    assert "111111" in transfer_section
    assert "800" in transfer_section
    assert "Test Worker" in transfer_section
    assert "Transfers to other payees" not in employee_html
    assert "Severance" not in employee_html

    internal_report = build_report(sheet, "internal")
    assert [item["payee"] for item in internal_report["transfers"]["other_payees"]] == [
        "national_insurance",
        "insurance_company",
        "severance_fund",
    ]
    internal_html = client.get(f"{path}/reports/internal").get_data(as_text=True)
    other = internal_html.split("Transfers to other payees", 1)[1].split("Payment details", 1)[0]
    assert "National Insurance" in other
    assert "Insurance company" in other
    assert "Severance account" in other
    for item in internal_report["transfers"]["other_payees"]:
        assert f"{Decimal(item['amount']):,.2f}" in other


def test_payslip_reconciles_gross_minus_deductions_to_the_employee_net_total(payroll):
    client, path, sheet = payroll
    before = client.get(path).json
    payslip = build_payslip(sheet)

    # Earnings are exactly the employee-payee component roots at their gross amounts.
    employee_roots = [
        line
        for line in before["lines"]
        if line["parent_line_id"] is None and line["payee"] == "employee"
    ]
    assert {item["name"] for item in payslip["earnings"]} == {
        line["name"] for line in employee_roots
    }
    assert Decimal(payslip["gross"]) == sum(
        (Decimal(line["calculated_amount"]) for line in employee_roots), Decimal(0)
    )

    # Deductions are the withheld employee share; here only the insurance half.
    assert [item["name"] for item in payslip["deductions"]] == ["Insurance"]
    assert Decimal(payslip["deductions_total"]) == Decimal(payslip["deductions"][0]["amount"])

    # Net pay equals the employee payee total (D17) and reconciles to gross - deductions.
    employee_total = next(t for t in before["payee_totals"] if t["payee"] == "employee")
    assert payslip["net"] == employee_total["to_pay"]
    assert Decimal(payslip["net"]) == Decimal(payslip["gross"]) - Decimal(
        payslip["deductions_total"]
    )

    html = client.get(f"{path}/reports/payslip").get_data(as_text=True)
    assert "Like a payslip" in html
    assert "not a statutory Israeli pay slip" in html
    assert "Test Worker" in html
    assert "2026-11" in html
    assert "Net pay" in html
    assert f"{Decimal(payslip['net']):,.2f}" in html
    assert client.get(path).json == before  # read-only, no mutation


def test_payslip_hides_severance_but_lists_other_employer_remittances(payroll):
    client, path, sheet = payroll
    severance = next(line for line in sheet.lines if line.component_key == "severance")
    severance.reference = "PRIVATE-SEVERANCE-REFERENCE"
    db.session.commit()

    payslip = build_payslip(sheet)
    assert [item["payee"] for item in payslip["contributions"]] == [
        "national_insurance",
        "insurance_company",
    ]

    html = client.get(f"{path}/reports/payslip").get_data(as_text=True)
    assert "Employer remittances" in html
    assert "National Insurance" in html
    assert "Insurance company" in html
    assert "Severance" not in html
    assert "severance" not in html
    assert "PRIVATE-SEVERANCE-REFERENCE" not in html


def test_payslip_shows_the_bank_transfer_amount_and_account(payroll):
    client, path, sheet = payroll
    sheet.employee.bank_accounts.append(
        BankAccount(
            bank_name="Leumi",
            bank_code="10",
            branch_number="800",
            account_number="111111",
            account_holder_name="Test Worker",
        )
    )
    db.session.commit()

    payslip = build_payslip(sheet)
    employee_total = next(
        t for t in client.get(path).json["payee_totals"] if t["payee"] == "employee"
    )
    bank = next(
        m["to_pay"] for m in employee_total["by_method"] if m["payment_method"] == "bank_transfer"
    )
    expected = Decimal(bank) + Decimal(employee_total["deduction_adjustment"])
    assert Decimal(payslip["transfers"]["employee_amount"]) == expected
    assert payslip["transfers"]["other_payees"] == []

    html = client.get(f"{path}/reports/payslip").get_data(as_text=True)
    assert "Remaining to pay by bank transfer" in html
    assert 'class="pay-name">Cash' not in html
    assert 'class="pay-name">Check' not in html
    assert f"{expected:,.2f}" in html
    assert "Leumi" in html
    assert "111111" in html


def test_payment_section_lists_cash_check_and_each_completed_bank_transfer(payroll):
    client, path, _sheet = payroll
    detail = client.get(path).json
    _, pocket = _component(detail, "pocket_money")
    _, food = _component(detail, "food")
    assert (
        client.patch(
            f"{path}/lines/{pocket[0]['id']}",
            json={"payment_method": "bank_transfer", "payment_status": "paid", "reference": "ASM-1"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"{path}/lines/{pocket[1]['id']}",
            json={"payment_method": "bank_transfer", "payment_status": "paid", "reference": "ASM-2"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"{path}/lines/{food[0]['id']}",
            json={
                "payment_method": "cash",
                "payment_status": "paid",
                "cash_payment_date": "2026-11-23",
            },
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"{path}/lines/{food[1]['id']}",
            json={"payment_method": "check"},
        ).status_code
        == 200
    )

    for audience in ("employee", "internal", "payslip"):
        html = client.get(f"{path}/reports/{audience}").get_data(as_text=True)
        section = html.split("Payment to the employee", 1)[1]
        assert "Cash" in section
        assert "Required" in section and "200.00" in section
        assert "Paid" in section
        assert "Check" in section
        assert "Bank transfer made - ASM-1" in section
        assert "Bank transfer made - ASM-2" in section
        assert "100.00" in section
        assert "Remaining to pay by bank transfer" in section
        # The paid cash week has no leftover, so that word is the check remainder only once
        # before the bank remainder heading repeats "Remaining".
        assert section.count("Remaining") >= 2

    hebrew = client.get(f"{path}/reports/payslip?lang=he").get_data(as_text=True)
    assert "נדרש" in hebrew
    assert "שולם" in hebrew
    assert "יתרה" in hebrew
    assert "העברה בנקאית שבוצעה - ASM-1" in hebrew
    assert "העברה בנקאית שבוצעה - ASM-2" in hebrew
    assert "נותר לתשלום בהעברה בנקאית" in hebrew


def test_invalid_audience_or_employee_sheet_pair_returns_404(payroll):
    client, path, _ = payroll
    assert client.get(f"{path}/reports/unknown").status_code == 404
    _, sheet_id = path.split("/sheets/")
    wrong = (
        f"/api/employees/00000000-0000-0000-0000-000000000001/sheets/{sheet_id}/reports/employee"
    )
    assert client.get(wrong).status_code == 404


def test_report_lang_translates_chrome_and_unknown_lang_stays_english(payroll):
    client, path, _sheet = payroll
    hebrew = client.get(f"{path}/reports/employee?lang=he").get_data(as_text=True)
    assert 'lang="he"' in hebrew
    assert 'dir="rtl"' in hebrew
    assert "דוח תשלום לעובד" in hebrew
    assert "Employee payment report" not in hebrew
    assert "שכר בסיס" in hebrew
    assert 'href="?lang=en"' in hebrew
    assert 'href="?lang=he"' in hebrew
    assert 'href="?lang=hi"' in hebrew
    assert 'lang="he" aria-current="page"' in hebrew
    assert 'aria-label="שפה"' in hebrew

    english = client.get(f"{path}/reports/employee?lang=zz").get_data(as_text=True)
    assert "Employee payment report" in english
    assert 'dir="ltr"' in english
    assert 'lang="en" aria-current="page"' in english
    assert 'aria-label="Language"' in english

    hebrew_slip = client.get(f"{path}/reports/payslip?lang=he").get_data(as_text=True)
    assert "<h1>כמו תלוש</h1>" in hebrew_slip
    assert "אינו תלוש שכר רשמי" in hebrew_slip

    payslip = client.get(f"{path}/reports/payslip?lang=hi").get_data(as_text=True)
    assert 'lang="hi"' in payslip
    assert "पेस्लिप जैसा" in payslip
    assert 'lang="hi" aria-current="page"' in payslip
    assert 'aria-label="भाषा"' in payslip
    assert "Severance" not in payslip
    assert "severance" not in payslip
