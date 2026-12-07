"""Independent payment tracking, allocation and lifecycle, with a local in-memory database."""

from datetime import date
from decimal import Decimal

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.employee import Employee
from app.models.enums import SheetStatus
from app.models.payment_sheet import PaymentSheet
from app.models.payment_sheet_line import PaymentSheetLine
from app.models.shabbat_detail import ShabbatDetail
from app.models.weekly_demand import WeeklyDemand
from app.services import calculation
from tests.test_calculation import _make_employee


@pytest.fixture
def payroll(tmp_path):
    class TestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        LOG_FILE = str(tmp_path / "requests.log")

    app = create_app(TestConfig)
    with app.app_context():
        # Enforce the self-referencing parent IDs as well as the ordinary sheet FKs.
        from sqlalchemy import event

        @event.listens_for(db.engine, "connect")
        def enable_foreign_keys(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")

        db.create_all()
        employee = _make_employee(date(2026, 11, 23))
        db.session.add(employee)
        sheet = calculation.build_sheet(employee, 2026, 11, None)
        db.session.add(sheet)
        db.session.commit()
        path = f"/api/employees/{employee.id}/sheets/{sheet.id}"
        yield app.test_client(), path, sheet
        db.session.remove()
        db.drop_all()
    for handler in app.logger.handlers:
        handler.close()


def _component(data, key):
    parent = next(
        line for line in data["lines"] if line["component_key"] == key and line["is_summary"]
    )
    return parent, [line for line in data["lines"] if line["parent_line_id"] == parent["id"]]


def test_example_has_two_separate_weeks_and_one_shabbat(payroll):
    client, path, _ = payroll
    data = client.get(path).json
    for key, amount in [("pocket_money", "100.00"), ("food", "200.00")]:
        parent, demands = _component(data, key)
        assert [d["demand_date"] for d in demands] == ["2026-11-23", "2026-11-30"]
        assert [d["calculated_amount"] for d in demands] == [amount, amount]
        assert len({d["id"] for d in demands}) == 2
        assert sum(Decimal(d["calculated_amount"]) for d in demands) == Decimal(
            parent["calculated_amount"]
        )
    _, shabbat = _component(data, "shabbat")
    assert [(d["demand_date"], d["calculated_amount"]) for d in shabbat] == [
        ("2026-11-28", "440.00")
    ]


def test_paying_one_week_preserves_sibling_and_counts_only_that_payment(payroll):
    client, path, _ = payroll
    data = client.get(path).json
    parent, demands = _component(data, "food")
    response = client.patch(
        f"{path}/lines/{demands[0]['id']}",
        json={"reference": "FOOD-WEEK-1", "payment_status": "paid"},
    )
    assert response.status_code == 200
    assert response.json["paid_at"]
    refreshed = client.get(path).json
    _, children = _component(refreshed, "food")
    assert [c["payment_status"] for c in children] == ["paid", "unpaid"]
    assert [c["reference"] for c in children] == ["FOOD-WEEK-1", None]
    total = next(t for t in refreshed["payee_totals"] if t["payee"] == "employee")
    before = next(t for t in data["payee_totals"] if t["payee"] == "employee")
    assert total["to_pay"] == before["to_pay"]
    assert total["paid"] == "200.00"
    assert Decimal(total["remaining"]) == Decimal(total["to_pay"]) - Decimal(200)
    assert (
        client.patch(
            f"{path}/lines/{parent['id']}", json={"payment_status": "paid", "reference": "summary"}
        ).status_code
        == 409
    )


def test_shabbat_shortfall_is_a_note_and_recalculation_preserves_paid_shabbat(payroll):
    client, path, _ = payroll
    _, demands = _component(client.get(path).json, "shabbat")
    shabbat = demands[0]
    assert (
        client.patch(
            f"{path}/lines/{shabbat['id']}",
            json={"reference": "SATURDAY", "payment_status": "paid"},
        ).status_code
        == 200
    )
    # A full month's minimum is three Shabbatot. One selected Saturday is still only 440.
    response = client.patch(path, json={"obligated_days": "30"})
    assert response.status_code == 200
    parent, children = _component(response.json, "shabbat")
    assert parent["calculated_amount"] == "440.00"
    assert [(c["demand_kind"], c["calculated_amount"]) for c in children] == [("shabbat", "440.00")]
    assert children[0]["id"] == shabbat["id"]
    assert children[0]["reference"] == "SATURDAY"
    assert children[0]["payment_status"] == "paid"
    billing = response.json["shabbat_billing"]
    assert billing["needs_explanation"] is True
    assert billing["billed_units"] == "1.00"
    assert billing["required_units"] == "3.00"
    assert "The shortfall is not charged." in billing["explanation"]
    response = client.put(
        f"{path}/shabbat", json={"selections": [{"date": "2026-11-28", "is_selected": False}]}
    )
    assert response.status_code == 409
    assert response.json["error"]["code"] == "paid_amount_locked"
    # Finish the failed request's transaction (Flask-SQLAlchemy normally does this at teardown).
    db.session.rollback()
    assert client.get(path).json["shabbat"][0]["is_selected"] is True


def test_bulk_pay_reports_per_demand_validation_and_does_not_pay_summaries(payroll):
    client, path, _ = payroll
    parent, children = _component(client.get(path).json, "pocket_money")
    first = f"{path}/lines/{children[0]['id']}"
    assert client.patch(first, json={"payment_method": "cash"}).status_code == 200
    assert client.patch(first, json={"payment_status": "paid"}).status_code == 400
    assert client.patch(first, json={"cash_payment_date": "2026-11-23"}).status_code == 200
    response = client.post(
        f"{path}/lines:bulk-pay", json={"line_ids": [c["id"] for c in children] + [parent["id"]]}
    )
    assert response.json["results"] == [
        {"line_id": children[0]["id"], "success": True},
        {"line_id": children[1]["id"], "success": False, "reason": "missing_reference"},
        {"line_id": parent["id"], "success": False, "reason": "summary_not_payable"},
    ]


def test_every_demand_must_be_paid_before_closing_and_closed_is_immutable(payroll):
    client, path, _ = payroll
    data = client.get(path).json
    payable = [line for line in data["lines"] if not line["is_summary"]]
    for line in payable[:-1]:
        assert (
            client.patch(
                f"{path}/lines/{line['id']}",
                json={"reference": f"REF-{line['id']}", "payment_status": "paid"},
            ).status_code
            == 200
        )
    assert client.post(f"{path}/submit").status_code == 200
    response = client.post(f"{path}/close")
    assert response.status_code == 422
    assert response.json["error"]["details"]["blockers"] == [
        {"line_id": payable[-1]["id"], "reason": "unpaid"}
    ]
    assert (
        client.patch(
            f"{path}/lines/{payable[-1]['id']}",
            json={"reference": "LAST", "payment_status": "paid"},
        ).status_code
        == 200
    )
    assert client.post(f"{path}/close").status_code == 200
    assert (
        client.patch(
            f"{path}/lines/{payable[0]['id']}", json={"payment_status": "unpaid"}
        ).status_code
        == 409
    )
    assert client.put(f"{path}/shabbat", json={"selections": []}).status_code == 409
    assert client.patch(path, json={"obligated_days": "1"}).status_code == 409


def test_zero_selection_charges_nothing_and_notes_the_minimum(payroll):
    client, path, _ = payroll
    response = client.put(
        f"{path}/shabbat", json={"selections": [{"date": "2026-11-28", "is_selected": False}]}
    )
    parent, children = _component(response.json, "shabbat")
    assert parent["calculated_amount"] == "0.00"
    assert children == []
    assert response.json["shabbat_billing"]["needs_explanation"] is True
    data = client.patch(path, json={"obligated_days": "0"}).json
    parent, children = _component(data, "shabbat")
    assert parent["calculated_amount"] == "0.00"
    assert children == []
    assert data["shabbat_billing"]["needs_explanation"] is False
    assert parent["blockers"] == []
    assert len(_component(data, "food")[1]) == 2


def test_weekly_demands_keep_snapshotted_amounts_after_term_edit(payroll):
    client, path, sheet = payroll
    before = _component(client.get(path).json, "food")[1]
    term = next(t for t in sheet.employee.terms if t.component_key == "food")
    term.amount = Decimal(999)
    db.session.commit()
    data = client.patch(path, json={"obligated_days": "10.5"}).json
    assert _component(data, "food")[1] == before


def test_no_saturday_charges_nothing_and_keeps_the_minimum_note():
    employee = _make_employee(date(2026, 11, 30))
    sheet = calculation.build_sheet(employee, 2026, 11, None)
    line = calculation.shabbat_line(sheet)
    assert not line.shabbat_details
    assert line.calculated_amount == Decimal("0.00")
    assert line.minimum_units == Decimal("0.10")
    calculation.recompute_shabbat_line(line)
    assert line.calculated_amount == Decimal("0.00")
    assert calculation.payment_demands(line) == []
    billing = calculation.shabbat_billing(sheet, contract_minimum=3)
    assert billing["needs_explanation"] is True
    assert "The shortfall is not charged." in billing["explanation"]


def test_method_breakdown_updates_after_payment_method_change_and_undo_in_history(payroll):
    client, path, _ = payroll
    _, demands = _component(client.get(path).json, "pocket_money")
    first = f"{path}/lines/{demands[0]['id']}"
    second = f"{path}/lines/{demands[1]['id']}"
    assert (
        client.patch(
            first,
            json={
                "payment_method": "cash",
                "payment_status": "paid",
                "cash_payment_date": "2026-11-23",
            },
        ).status_code
        == 200
    )

    def employee_total():
        return next(t for t in client.get(path).json["payee_totals"] if t["payee"] == "employee")

    paid = employee_total()
    assert paid["by_method"][1] == {
        "payment_method": "cash",
        "to_pay": "100.00",
        "paid": "100.00",
        "remaining": "0.00",
    }
    assert client.patch(second, json={"payment_method": "check"}).status_code == 200
    changed = employee_total()
    assert [m["payment_method"] for m in changed["by_method"]] == ["bank_transfer", "check", "cash"]
    assert changed["by_method"][1] == {
        "payment_method": "check",
        "to_pay": "100.00",
        "paid": "0.00",
        "remaining": "100.00",
    }
    assert changed["to_pay"] == paid["to_pay"]
    assert client.patch(first, json={"payment_status": "unpaid"}).status_code == 200
    undone = employee_total()
    assert undone["by_method"][-1] == {
        "payment_method": "cash",
        "to_pay": "100.00",
        "paid": "0.00",
        "remaining": "100.00",
    }
    employee_path, _ = path.split("/sheets/")
    history = client.get(employee_path).json["sheets"][0]["payee_totals"]
    listed = client.get(f"{employee_path}/sheets").json["sheets"][0]["payee_totals"]
    assert next(t for t in history if t["payee"] == "employee") == undone
    assert history == listed


def test_pay_group_updates_all_matching_demands_and_preserves_earlier_payments(payroll):
    client, path, _ = payroll
    _, pocket = _component(client.get(path).json, "pocket_money")
    _, shabbat = _component(client.get(path).json, "shabbat")
    assert (
        client.patch(
            f"{path}/lines/{pocket[0]['id']}",
            json={"reference": "EARLIER-PAYMENT", "payment_status": "paid"},
        ).status_code
        == 200
    )
    # Same employee, different method must remain unpaid.
    assert (
        client.patch(
            f"{path}/lines/{shabbat[0]['id']}",
            json={"payment_method": "check", "reference": "CHECK-DRAFT"},
        ).status_code
        == 200
    )
    before = client.get(path).json
    targets = {
        line["id"]
        for line in before["lines"]
        if not line["is_summary"]
        and line["payee"] == "employee"
        and line["payment_method"] == "bank_transfer"
        and line["payment_status"] == "unpaid"
    }
    response = client.post(
        f"{path}/lines:pay-group",
        json={
            "payee": "employee",
            "payment_method": "bank_transfer",
            "reference": " GROUP-TRANSFER ",
        },
    )
    assert response.status_code == 200
    assert response.json["updated_count"] == len(targets)
    assert set(response.json["updated_line_ids"]) == targets
    after = client.get(path).json
    by_id = {line["id"]: line for line in before["lines"]}
    for line in after["lines"]:
        if line["id"] in targets:
            assert line["reference"] == "GROUP-TRANSFER"
            assert line["payment_status"] == "paid"
            assert line["paid_at"]
            assert line["calculated_amount"] == by_id[line["id"]]["calculated_amount"]
        elif not line["is_summary"]:
            assert line == by_id[line["id"]]
    # A retry with another reference must not change any paid evidence or timestamp.
    retry = client.post(
        f"{path}/lines:pay-group",
        json={"payee": "employee", "payment_method": "bank_transfer", "reference": "RETRY"},
    )
    assert retry.json == {"updated_count": 0, "updated_line_ids": []}
    assert client.get(path).json == after


def test_cash_group_requires_date_and_uses_same_evidence_only_on_unpaid_cash_demands(payroll):
    client, path, _ = payroll
    _, pocket = _component(client.get(path).json, "pocket_money")
    _, food = _component(client.get(path).json, "food")
    for line in pocket + food:
        assert (
            client.patch(f"{path}/lines/{line['id']}", json={"payment_method": "cash"}).status_code
            == 200
        )
    assert (
        client.patch(
            f"{path}/lines/{pocket[0]['id']}",
            json={
                "payment_status": "paid",
                "cash_reference": "EARLIER-CASH",
                "cash_payment_date": "2026-11-23",
            },
        ).status_code
        == 200
    )
    before = client.get(path).json
    body = {"payee": "employee", "payment_method": "cash", "reference": "CASH-GROUP"}
    missing = client.post(f"{path}/lines:pay-group", json=body)
    assert missing.status_code == 422
    assert {b["reason"] for b in missing.json["error"]["details"]["blockers"]} == {
        "missing_cash_date"
    }
    assert client.get(path).json == before
    response = client.post(
        f"{path}/lines:pay-group", json={**body, "cash_payment_date": "2026-11-30"}
    )
    assert response.status_code == 200
    assert response.json["updated_count"] == 3
    by_id = {line["id"]: line for line in before["lines"]}
    for line in client.get(path).json["lines"]:
        if line["id"] in response.json["updated_line_ids"]:
            assert line["cash_reference"] == "CASH-GROUP"
            assert line["cash_payment_date"] == "2026-11-30"
            assert line["payment_status"] == "paid"
        elif not line["is_summary"]:
            assert line == by_id[line["id"]]


@pytest.mark.parametrize("payee", ["national_insurance", "insurance_company", "severance_fund"])
def test_other_payees_are_separate_even_when_they_share_a_method(payroll, payee):
    client, path, _ = payroll
    before = client.get(path).json
    response = client.post(
        f"{path}/lines:pay-group",
        json={"payee": payee, "payment_method": "bank_transfer", "reference": "PAYEE-ONLY"},
    )
    assert response.status_code == 200
    assert response.json["updated_count"] == 1
    by_id = {line["id"]: line for line in before["lines"]}
    for line in client.get(path).json["lines"]:
        if line["payee"] == payee:
            assert line["reference"] == "PAYEE-ONLY"
            assert line["payment_status"] == "paid"
        else:
            assert line == by_id[line["id"]]


@pytest.mark.parametrize(
    "overrides",
    [
        {"payee": None},
        {"payee": "unknown"},
        {"payment_method": None},
        {"payment_method": "unknown"},
        {"reference": "  "},
        {"reference": 123},
        {"cash_payment_date": "not-a-date"},
        {"cash_payment_date": "2026-11-30"},
    ],
)
def test_invalid_group_or_evidence_cannot_modify_any_payment(payroll, overrides):
    client, path, _ = payroll
    before = client.get(path).json
    body = {"payee": "employee", "payment_method": "bank_transfer", "reference": "GROUP"}
    assert client.post(f"{path}/lines:pay-group", json={**body, **overrides}).status_code == 400
    assert client.get(path).json == before


def test_group_request_requires_scope_and_does_not_accept_a_sheet_wide_fallback(payroll):
    client, path, _ = payroll
    before = client.get(path).json
    assert client.post(f"{path}/lines:pay-group", json={"reference": "UNSCOPED"}).status_code == 400
    assert client.get(path).json == before


def test_pay_group_works_in_approval_but_cannot_pay_a_closed_or_different_sheet(payroll):
    client, path, _ = payroll
    assert client.post(f"{path}/submit").status_code == 200
    for payee in ["employee", "national_insurance", "insurance_company", "severance_fund"]:
        assert (
            client.post(
                f"{path}/lines:pay-group",
                json={"payee": payee, "payment_method": "bank_transfer", "reference": "APPROVAL"},
            ).status_code
            == 200
        )
    assert client.post(f"{path}/close").status_code == 200
    before = client.get(path).json
    body = {"payee": "employee", "payment_method": "bank_transfer", "reference": "CLOSED"}
    assert client.post(f"{path}/lines:pay-group", json=body).status_code == 409
    assert client.get(path).json == before
    _, sheet_id = path.split("/sheets/")
    other_employee = f"/api/employees/00000000-0000-0000-0000-000000000001/sheets/{sheet_id}"
    assert client.post(f"{other_employee}/lines:pay-group", json=body).status_code == 404
    assert client.get(path).json == before


def test_existing_bulk_pay_preserves_an_earlier_payment_timestamp(payroll):
    client, path, _ = payroll
    _, pocket = _component(client.get(path).json, "pocket_money")
    paid = client.patch(
        f"{path}/lines/{pocket[0]['id']}", json={"payment_status": "paid", "reference": "EARLIER"}
    ).json
    assert (
        client.post(
            f"{path}/lines:bulk-pay", json={"line_ids": [paid["id"], paid["id"]]}
        ).status_code
        == 200
    )
    _, after = _component(client.get(path).json, "pocket_money")
    assert after[0] == paid


def test_open_sheet_can_be_deleted_and_the_month_created_again(payroll):
    client, path, sheet = payroll
    employee_id = sheet.employee_id
    line_ids = [line.id for line in sheet.lines]

    response = client.delete(path)
    assert response.status_code == 204
    assert response.get_data() == b""
    assert client.get(path).status_code == 404
    assert db.session.get(PaymentSheet, sheet.id) is None
    assert db.session.query(PaymentSheetLine).filter_by(payment_sheet_id=sheet.id).count() == 0
    assert db.session.query(WeeklyDemand).filter_by(payment_sheet_id=sheet.id).count() == 0
    assert (
        db.session.query(ShabbatDetail)
        .filter(ShabbatDetail.payment_sheet_line_id.in_(line_ids))
        .count()
        == 0
    )
    assert db.session.get(Employee, employee_id) is not None

    created = client.post(
        f"/api/employees/{employee_id}/sheets", json={"year": 2026, "month": 11}
    )
    assert created.status_code == 201
    assert created.json["status"] == "open"
    assert created.json["id"] != str(sheet.id)


def test_sheet_that_left_open_cannot_be_deleted(payroll):
    client, path, sheet = payroll
    assert client.post(f"{path}/submit").status_code == 200

    pending = client.delete(path)
    assert pending.status_code == 409
    assert pending.json["error"]["code"] == "invalid_transition"
    assert client.get(path).status_code == 200

    sheet.status = SheetStatus.closed
    db.session.commit()
    closed = client.delete(path)
    assert closed.status_code == 409
    assert client.get(path).json["status"] == "closed"
