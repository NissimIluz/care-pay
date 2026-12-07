"""Adding an employment term inserts one component and leaves existing terms and sheets."""

from decimal import ROUND_HALF_UP, Decimal

import pytest

from app import create_app
from app.config import Config
from app.extensions import db


@pytest.fixture
def client(tmp_path):
    class TestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        LOG_FILE = str(tmp_path / "requests.log")

    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        yield app.test_client()
        db.session.remove()
        db.drop_all()
    for handler in app.logger.handlers:
        handler.close()


def _employee(client):
    created = client.post(
        "/api/employees",
        json={
            "first_name": "Dana",
            "last_name": "Levi",
            "work_start_date": "2026-01-01",
        },
    )
    assert created.status_code == 201
    return created.json


def _keys(employee):
    return {term["component_key"] for term in employee["terms"]}


def test_add_term_appends_and_applies_only_to_future_sheets(client):
    employee = _employee(client)
    base = f"/api/employees/{employee['id']}"
    seeded = _keys(employee)
    before = client.post(f"{base}/sheets", json={"year": 2026, "month": 1})
    assert before.status_code == 201
    before_keys = {line["component_key"] for line in before.json["lines"]}
    assert before_keys == seeded

    monthly = client.post(
        f"{base}/terms",
        json={
            "name": "Travel",
            "category": "earning",
            "frequency": "monthly",
            "amount_type": "fixed_ils",
            "amount": "310",
            "payee": "employee",
            "employee_share_rate": "0.25",
            "methods": ["bank_transfer", "cash", "cash"],
            "default_method": "cash",
        },
    )
    assert monthly.status_code == 201
    created = monthly.json
    assert created["component_key"] == "travel"
    assert created["name"] == "Travel"
    assert created["amount"] == "310.00"
    assert Decimal(created["employee_share_rate"]) == Decimal("0.25")
    assert created["sort_order"] == 7
    assert created["is_active"] is True
    assert {row["method"]: row["is_default"] for row in created["methods"]} == {
        "bank_transfer": False,
        "cash": True,
    }

    weekly = client.post(
        f"{base}/terms",
        json={
            "name": "Travel",
            "category": "earning",
            "frequency": "weekly",
            "amount_type": "fixed_ils",
            "amount": "40",
            "payee": "employee",
            "methods": ["check"],
        },
    )
    assert weekly.status_code == 201
    assert weekly.json["component_key"] == "travel_2"

    percent = client.post(
        f"{base}/terms",
        json={
            "name": "Bonus rate",
            "category": "earning",
            "frequency": "monthly",
            "amount_type": "percent",
            "amount": "10",
            "base_component_key": "base_salary",
            "payee": "employee",
            "methods": ["bank_transfer"],
        },
    )
    assert percent.status_code == 201
    assert percent.json["base_component_key"] == "base_salary"

    detail = client.get(base).json
    by_key = {term["component_key"]: term for term in detail["terms"]}
    assert seeded <= set(by_key)
    for key in seeded:
        original = next(term for term in employee["terms"] if term["component_key"] == key)
        assert by_key[key]["amount"] == original["amount"]
        assert by_key[key]["name"] == original["name"]

    unchanged = client.get(f"{base}/sheets/{before.json['id']}").json
    assert {line["component_key"] for line in unchanged["lines"]} == before_keys

    later = client.post(f"{base}/sheets", json={"year": 2026, "month": 2})
    assert later.status_code == 201
    roots = [line for line in later.json["lines"] if line["parent_line_id"] is None]
    by_line = {line["component_key"]: line for line in roots}
    assert by_line["travel"]["calculated_amount"] == "310.00"
    assert by_line["travel"]["employee_deduction"] == "77.50"
    assert by_line["travel"]["is_summary"] is False
    assert by_line["travel"]["payment_method"] == "cash"
    weekly_count = len(later.json["weekly_demands"])
    assert by_line["travel_2"]["calculated_amount"] == str(
        (Decimal("40.00") * weekly_count).quantize(Decimal("0.01"))
    )
    assert by_line["travel_2"]["is_summary"] is False
    assert by_line["bonus_rate"]["calculated_amount"] == "650.00"


def test_add_term_rejects_invalid_shapes_without_inserting(client):
    employee = _employee(client)
    base = f"/api/employees/{employee['id']}"
    before = _keys(employee)

    cases = [
        {},
        {"name": "   ", "category": "earning", "frequency": "monthly",
         "amount_type": "fixed_ils", "amount": "1", "payee": "employee",
         "methods": ["cash"]},
        {"name": "Shabbat extra", "category": "earning", "frequency": "per_unit",
         "amount_type": "per_unit", "amount": "100", "payee": "employee",
         "methods": ["cash"]},
        {"name": "Missing base", "category": "earning", "frequency": "monthly",
         "amount_type": "percent", "amount": "5", "payee": "employee",
         "methods": ["bank_transfer"]},
        {"name": "Unknown base", "category": "earning", "frequency": "monthly",
         "amount_type": "percent", "amount": "5", "base_component_key": "missing",
         "payee": "employee", "methods": ["bank_transfer"]},
        {"name": "No method", "category": "earning", "frequency": "monthly",
         "amount_type": "fixed_ils", "amount": "5", "payee": "employee", "methods": []},
    ]
    for body in cases:
        response = client.post(f"{base}/terms", json=body)
        assert response.status_code == 400, body
        assert response.json["error"]["code"] == "validation_error"

    again = client.get(base).json
    assert _keys(again) == before


def test_reserved_display_name_does_not_reuse_catalog_key(client):
    employee = _employee(client)
    base = f"/api/employees/{employee['id']}"
    created = client.post(
        f"{base}/terms",
        json={
            "name": "Shabbat",
            "category": "earning",
            "frequency": "monthly",
            "amount_type": "fixed_ils",
            "amount": "10",
            "payee": "employee",
            "methods": ["cash"],
        },
    )
    assert created.status_code == 201
    assert created.json["component_key"] not in {
        "shabbat",
        "pocket_money",
        "food",
        "base_salary",
    }
    assert created.json["component_key"].startswith("shabbat_")


def _root_deductions(sheet: dict) -> dict[str, Decimal]:
    return {
        line["component_key"]: Decimal(line["employee_deduction"])
        for line in sheet["lines"]
        if line["parent_line_id"] is None
    }


def test_edit_insurance_employee_share(client):
    employee = _employee(client)
    base = f"/api/employees/{employee['id']}"
    insurance = next(
        term for term in employee["terms"] if term["component_key"] == "health_insurance"
    )
    january = client.post(f"{base}/sheets", json={"year": 2026, "month": 1})
    assert january.status_code == 201
    january_before = _root_deductions(january.json)

    updated = client.patch(
        f"{base}/terms/{insurance['id']}",
        json={"employee_share_rate": "0.25"},
    )
    assert updated.status_code == 200
    assert Decimal(updated.json["employee_share_rate"]) == Decimal("0.25")

    rejected = client.patch(
        f"{base}/terms/{insurance['id']}",
        json={"employee_share_rate": "1.5"},
    )
    assert rejected.status_code == 400
    assert rejected.json["error"]["code"] == "validation_error"

    february = client.post(f"{base}/sheets", json={"year": 2026, "month": 2})
    assert february.status_code == 201
    line = next(
        item
        for item in february.json["lines"]
        if item["component_key"] == "health_insurance" and item["parent_line_id"] is None
    )
    expected = (Decimal(line["calculated_amount"]) * Decimal("0.25")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    assert Decimal(line["employee_deduction"]) == expected
    assert expected > 0

    again = client.get(f"{base}/sheets/{january.json['id']}")
    assert _root_deductions(again.json) == january_before

    cleared = client.patch(
        f"{base}/terms/{insurance['id']}",
        json={"employee_share_rate": None},
    )
    assert cleared.status_code == 200
    assert cleared.json["employee_share_rate"] is None


def test_advance_is_edited_on_the_term_and_snapshotted_on_the_sheet(client):
    employee = _employee(client)
    base = f"/api/employees/{employee['id']}"
    terms = {term["component_key"]: term for term in employee["terms"]}
    assert terms["pocket_money"]["is_advance"] is False
    assert terms["food"]["is_advance"] is False

    rejected = client.patch(
        f"{base}/terms/{terms['base_salary']['id']}",
        json={"is_advance": True},
    )
    assert rejected.status_code == 400

    updated = client.patch(
        f"{base}/terms/{terms['pocket_money']['id']}",
        json={"is_advance": True},
    )
    assert updated.status_code == 200
    assert updated.json["is_advance"] is True

    january = client.post(f"{base}/sheets", json={"year": 2026, "month": 1})
    assert january.status_code == 201
    pocket = [
        line for line in january.json["lines"] if line["component_key"] == "pocket_money"
    ]
    assert pocket and all(line["is_advance"] is True for line in pocket)
    food = next(
        line for line in january.json["lines"]
        if line["component_key"] == "food" and line["parent_line_id"] is None
    )
    assert food["is_advance"] is False

    reverted = client.patch(
        f"{base}/terms/{terms['pocket_money']['id']}",
        json={"is_advance": False},
    )
    assert reverted.status_code == 200
    again = client.get(f"{base}/sheets/{january.json['id']}")
    assert all(
        line["is_advance"] is True
        for line in again.json["lines"]
        if line["component_key"] == "pocket_money"
    )

    february = client.post(f"{base}/sheets", json={"year": 2026, "month": 2})
    assert february.status_code == 201
    assert all(
        line["is_advance"] is False
        for line in february.json["lines"]
        if line["component_key"] == "pocket_money"
    )


def test_edit_shabbat_minimum_rejects_other_components_and_fractions(client):
    employee = _employee(client)
    base = f"/api/employees/{employee['id']}"
    terms = {term["component_key"]: term for term in employee["terms"]}

    updated = client.patch(f"{base}/terms/{terms['shabbat']['id']}", json={"min_units": 2})
    assert updated.status_code == 200
    assert updated.json["min_units"] == 2

    for value in (-1, 1.5, True, "no"):
        rejected = client.patch(
            f"{base}/terms/{terms['shabbat']['id']}", json={"min_units": value}
        )
        assert rejected.status_code == 400
        assert rejected.json["error"]["code"] == "validation_error"

    denied = client.patch(f"{base}/terms/{terms['food']['id']}", json={"min_units": 2})
    assert denied.status_code == 400

    listed = client.get(f"{base}/terms")
    shabbat = next(term for term in listed.json["terms"] if term["component_key"] == "shabbat")
    assert shabbat["min_units"] == 2
