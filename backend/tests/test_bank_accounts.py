"""Adding a bank account inserts a row and leaves existing rows unchanged."""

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


def test_add_bank_account_appends_and_leaves_existing_rows(client):
    created = client.post(
        "/api/employees",
        json={
            "first_name": "Dana",
            "last_name": "Levi",
            "work_start_date": "2026-01-20",
            "bank_account": {
                "bank_name": "Leumi",
                "bank_code": "10",
                "branch_number": "800",
                "account_number": "111111",
                "account_holder_name": "Dana Levi",
            },
        },
    )
    assert created.status_code == 201
    employee = created.json
    first_account = employee["bank_accounts"][0]
    assert employee["bank_account"]["id"] == first_account["id"]
    base = f"/api/employees/{employee['id']}"

    second = client.post(
        f"{base}/bank-accounts",
        json={"bank_name": "Hapoalim", "account_number": "222222"},
    )
    assert second.status_code == 201
    second_account = second.json["bank_account"]
    assert second_account["id"] != first_account["id"]

    detail = client.get(base).json
    by_id = {row["id"]: row for row in detail["bank_accounts"]}
    assert by_id[first_account["id"]] == first_account
    assert by_id[second_account["id"]]["bank_name"] == "Hapoalim"
    assert by_id[second_account["id"]]["account_number"] == "222222"
    assert by_id[second_account["id"]]["bank_code"] is None

    blank = client.post(
        f"{base}/bank-accounts",
        json={"bank_name": "   ", "account_number": ""},
    )
    assert blank.status_code == 400
    again = client.get(base).json
    assert {row["id"] for row in again["bank_accounts"]} == set(by_id)
