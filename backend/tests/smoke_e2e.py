"""Manual end-to-end smoke test against a live local database.

Run with DATABASE_URL pointing at the local SQLite file (or another database you intend to use):
    .\\.venv\\Scripts\\python.exe tests\\smoke_e2e.py
Not part of the pytest suite (it needs a DB). Exercises the full operator flow via the HTTP
layer: create employee -> read sheet -> set a payment -> submit -> close.
"""
from __future__ import annotations

import json

from app import create_app


def _j(resp):
    return resp.get_json()


def main() -> None:
    app = create_app()
    client = app.test_client()

    assert _j(client.get("/api/health"))["status"] == "ok"

    # Create employee (seeds employment terms).
    resp = client.post(
        "/api/employees",
        json={
            "first_name": "Dana",
            "last_name": "Levi",
            "work_start_date": "2026-01-20",
            "bank_account": {"bank_name": "Leumi", "account_number": "123456"},
        },
    )
    assert resp.status_code == 201, resp.status_code
    emp = _j(resp)
    emp_id = emp["id"]
    assert len(emp["terms"]) == 7, emp["terms"]
    assert emp["bank_account"]["bank_name"] == "Leumi"

    # Create the January 2026 sheet.
    resp = client.post(f"/api/employees/{emp_id}/sheets", json={"year": 2026, "month": 1})
    assert resp.status_code == 201, (resp.status_code, _j(resp))
    sheet = _j(resp)
    sheet_id = sheet["id"]
    print("sheet lines:")
    for line in sheet["lines"]:
        print(f"  {line['component_key']:20} {line['calculated_amount']:>10}  {line['payee']}")
    print("payee totals:", json.dumps(sheet["payee_totals"]))
    assert sheet["obligated_days"] == "12.00"

    # Reopening the same period returns the existing sheet (200, not a duplicate).
    resp = client.post(f"/api/employees/{emp_id}/sheets", json={"year": 2026, "month": 1})
    assert resp.status_code == 200, resp.status_code

    # Pay every line by bank transfer with a reference.
    for line in sheet["lines"]:
        r = client.patch(
            f"/api/employees/{emp_id}/sheets/{sheet_id}/lines/{line['id']}",
            json={"payment_method": "bank_transfer", "payment_status": "paid", "reference": "A1"},
        )
        assert r.status_code == 200, (line["component_key"], r.status_code, _j(r))

    # Submit then close.
    r = client.post(f"/api/employees/{emp_id}/sheets/{sheet_id}/submit")
    assert r.status_code == 200 and _j(r)["status"] == "pending_approval", _j(r)
    r = client.post(f"/api/employees/{emp_id}/sheets/{sheet_id}/close")
    assert r.status_code == 200 and _j(r)["status"] == "closed", (r.status_code, _j(r))

    # A closed sheet is immutable.
    r = client.post(f"/api/employees/{emp_id}/sheets/{sheet_id}/submit")
    assert r.status_code == 409, r.status_code

    # Meta endpoints.
    assert "payment_method" in _j(client.get("/api/meta/enums"))
    assert _j(client.get("/api/meta/defaults"))["base_salary"] is not None

    print("\nSMOKE OK: full lifecycle passed.")


if __name__ == "__main__":
    main()
