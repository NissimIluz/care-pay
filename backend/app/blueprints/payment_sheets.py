"""Payment-sheet endpoints. Contract: docs/07-api.md (Payment sheets).

Covers creation (compute-once), line payment recording, bulk pay, Shabbat selection, and the
lifecycle transitions (submit/close). See docs/05-payment-sheet.md.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation

from flask import Blueprint, make_response, render_template, request

from app.blueprints._helpers import get_employee_or_404, get_sheet_or_404, parse_date, require_json
from app.errors import ApiError
from app.extensions import db
from app.models.enums import LinePaymentStatus, PaymentMethod, SheetStatus
from app.models.payment_sheet import PaymentSheet
from app.models.payment_sheet_line import PaymentSheetLine
from app.schemas import serialize
from app.services import calculation, lifecycle, payments, reports, validation
from app.services import report_locale

bp = Blueprint("payment_sheets", __name__, url_prefix="/api/employees")


@bp.get("/<uuid:employee_id>/sheets")
def list_sheets(employee_id):
    employee = get_employee_or_404(employee_id)
    sheets = sorted(
        employee.payment_sheets,
        key=lambda s: (s.period_year, s.period_month),
        reverse=True,
    )
    return {"sheets": [serialize.sheet_summary(s) for s in sheets]}


@bp.post("/<uuid:employee_id>/sheets")
def create_sheet(employee_id):
    employee = get_employee_or_404(employee_id)
    body = require_json()
    year = _int(body.get("year"), "year")
    month = _int(body.get("month"), "month")
    if not (1 <= month <= 12):
        raise ApiError("validation_error", "month must be between 1 and 12.", 400)

    existing = (
        db.session.query(PaymentSheet)
        .filter_by(employee_id=employee.id, period_year=year, period_month=month)
        .one_or_none()
    )
    if existing is not None:
        return serialize.sheet_detail(existing), 200

    try:
        sheet = calculation.build_sheet(employee, year, month, None)
    except ValueError as exc:
        raise ApiError("invalid_period", str(exc), 409)
    db.session.add(sheet)
    db.session.commit()
    db.session.refresh(sheet)
    return serialize.sheet_detail(sheet), 201


@bp.get("/<uuid:employee_id>/sheets/<uuid:sheet_id>")
def get_sheet(employee_id, sheet_id):
    sheet = get_sheet_or_404(employee_id, sheet_id)
    return serialize.sheet_detail(sheet)


@bp.app_template_filter("money")
def _report_money(value):
    return f"{Decimal(value):,.2f}"


@bp.get("/<uuid:employee_id>/sheets/<uuid:sheet_id>/reports/<audience>")
def payment_report(employee_id, sheet_id, audience):
    sheet = get_sheet_or_404(employee_id, sheet_id)
    locale = report_locale.resolve(request.args.get("lang"))
    if audience == "payslip":
        report = report_locale.localize_payslip(reports.build_payslip(sheet), locale)
        template = "payslip.html"
    else:
        report = report_locale.localize_report(reports.build_report(sheet, audience), locale)
        template = "payment_report.html"
    response = make_response(
        render_template(
            template,
            report=report,
            payees=report_locale.payee_labels(locale),
            methods=report_locale.method_labels(locale),
            text=report_locale.labels(locale),
            locale=locale,
            text_dir="rtl" if locale == "he" else "ltr",
        )
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Disposition"] = (
        f'inline; filename="carepay-{audience}-{report["period"]}.html"'
    )
    return response


@bp.patch("/<uuid:employee_id>/sheets/<uuid:sheet_id>")
def update_sheet(employee_id, sheet_id):
    sheet = get_sheet_or_404(employee_id, sheet_id, for_update=True)
    _require_open(sheet, "Obligated days can only be changed while the sheet is open.")
    body = require_json()
    if "obligated_days" not in body:
        raise ApiError("validation_error", "obligated_days is required.", 400)

    value = _decimal(body["obligated_days"], "obligated_days")
    dim = calculation.days_in_month(sheet.period_year, sheet.period_month)
    if value < 0 or value > dim:
        raise ApiError("validation_error", f"obligated_days must be between 0 and {dim}.", 400)
    sheet.obligated_days = calculation.round2(value)
    calculation.recompute_prorated_lines(sheet)
    db.session.commit()
    return serialize.sheet_detail(sheet)


@bp.put("/<uuid:employee_id>/sheets/<uuid:sheet_id>/shabbat")
def update_shabbat(employee_id, sheet_id):
    sheet = get_sheet_or_404(employee_id, sheet_id, for_update=True)
    _require_open(sheet, "The Shabbat selection can only be changed while the sheet is open.")
    body = require_json()
    selections = body.get("selections")
    if not isinstance(selections, list):
        raise ApiError("validation_error", "selections must be a list.", 400)

    line = calculation.shabbat_line(sheet)
    if line is None:
        raise ApiError("not_found", "This sheet has no Shabbat line.", 404)

    by_date = {d.shabbat_date.isoformat(): d for d in line.shabbat_details}
    for sel in selections:
        detail = by_date.get(sel.get("date"))
        if detail is not None:
            detail.is_selected = bool(sel.get("is_selected"))
    calculation.recompute_shabbat_line(line)
    db.session.commit()
    return serialize.sheet_detail(sheet)


@bp.patch("/<uuid:employee_id>/sheets/<uuid:sheet_id>/lines/<uuid:line_id>")
def update_line(employee_id, sheet_id, line_id):
    sheet = get_sheet_or_404(employee_id, sheet_id, for_update=True)
    if sheet.status is SheetStatus.closed:
        raise ApiError("invalid_transition", "A closed sheet is immutable.", 409)
    line = _get_line(sheet, line_id)
    if line.is_summary:
        raise ApiError("summary_not_payable", "Record payments on individual demands.", 409)
    body = require_json()

    payments.require_line_update_allowed(line, body)
    _apply_payment_fields(line, body)

    if "payment_status" in body:
        _set_payment_status(line, body["payment_status"])

    db.session.commit()
    allowed = serialize._allowed_methods_by_component(sheet.employee).get(line.component_key, [])
    return serialize.line_out(line, allowed)


@bp.post("/<uuid:employee_id>/sheets/<uuid:sheet_id>/lines:bulk-pay")
def bulk_pay(employee_id, sheet_id):
    sheet = get_sheet_or_404(employee_id, sheet_id, for_update=True)
    if sheet.status is SheetStatus.closed:
        raise ApiError("invalid_transition", "A closed sheet is immutable.", 409)
    body = require_json()
    line_ids = body.get("line_ids") or []
    if not isinstance(line_ids, list) or not line_ids:
        raise ApiError("validation_error", "line_ids must be a non-empty list.", 400)

    by_id = {str(line.id): line for line in sheet.lines}
    results = []
    for raw_id in line_ids:
        line = by_id.get(str(raw_id))
        if line is None:
            results.append({"line_id": str(raw_id), "success": False, "reason": "not_found"})
            continue
        if line.is_summary:
            results.append(
                {"line_id": str(line.id), "success": False, "reason": "summary_not_payable"}
            )
            continue
        if line.payment_status is LinePaymentStatus.paid:
            results.append({"line_id": str(line.id), "success": True})
            continue
        blockers = _blockers_if_paid(line)
        if blockers:
            results.append({"line_id": str(line.id), "success": False, "reason": blockers[0]})
            continue
        line.payment_status = LinePaymentStatus.paid
        line.paid_at = datetime.now(UTC)
        results.append({"line_id": str(line.id), "success": True})
    db.session.commit()
    return {"results": results}


@bp.post("/<uuid:employee_id>/sheets/<uuid:sheet_id>/lines:pay-group")
def pay_group(employee_id, sheet_id):
    sheet = get_sheet_or_404(employee_id, sheet_id, for_update=True)
    body = require_json()
    cash_date = body.get("cash_payment_date")
    if cash_date not in (None, ""):
        cash_date = parse_date(cash_date, "cash_payment_date")
    else:
        cash_date = None
    result = payments.pay_group(
        sheet, body.get("payee"), body.get("payment_method"), body.get("reference"), cash_date
    )
    db.session.commit()
    return result


@bp.post("/<uuid:employee_id>/sheets/<uuid:sheet_id>/submit")
def submit_sheet(employee_id, sheet_id):
    sheet = get_sheet_or_404(employee_id, sheet_id, for_update=True)
    lifecycle.submit_for_approval(sheet, db.session)
    db.session.commit()
    return serialize.sheet_detail(sheet)


@bp.post("/<uuid:employee_id>/sheets/<uuid:sheet_id>/close")
def close_sheet(employee_id, sheet_id):
    sheet = get_sheet_or_404(employee_id, sheet_id, for_update=True)
    lifecycle.close(sheet, db.session)
    db.session.commit()
    return serialize.sheet_detail(sheet)


@bp.delete("/<uuid:employee_id>/sheets/<uuid:sheet_id>")
def delete_sheet(employee_id, sheet_id):
    sheet = get_sheet_or_404(employee_id, sheet_id, for_update=True)
    lifecycle.delete_open_sheet(sheet, db.session)
    db.session.commit()
    return "", 204


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _require_open(sheet, message: str) -> None:
    if sheet.status is not SheetStatus.open:
        raise ApiError("invalid_transition", message, 409)


def _get_line(sheet, line_id) -> PaymentSheetLine:
    for line in sheet.lines:
        if line.id == line_id:
            return line
    raise ApiError("not_found", "Payment sheet line not found.", 404)


def _apply_payment_fields(line, body: dict) -> None:
    if "payment_method" in body:
        value = body["payment_method"]
        if value is None:
            line.payment_method = None
        else:
            try:
                method = PaymentMethod(value)
            except ValueError:
                raise ApiError("validation_error", "Unknown payment method.", 400)
            allowed = serialize._allowed_methods_by_component(line.sheet.employee).get(
                line.component_key, []
            )
            if allowed and method.value not in allowed:
                raise ApiError(
                    "validation_error",
                    f"'{method.value}' is not an allowed method for this component.",
                    400,
                )
            line.payment_method = method
    if "reference" in body:
        line.reference = body["reference"] or None
    if "cash_payment_date" in body:
        from app.blueprints._helpers import parse_date

        value = body["cash_payment_date"]
        line.cash_payment_date = (
            None if value in (None, "") else parse_date(value, "cash_payment_date")
        )
    if "cash_reference" in body:
        line.cash_reference = body["cash_reference"] or None


def _set_payment_status(line, value) -> None:
    try:
        status = LinePaymentStatus(value)
    except ValueError:
        raise ApiError("validation_error", "Unknown payment status.", 400)
    if status is LinePaymentStatus.paid:
        blockers = _blockers_if_paid(line)
        if blockers:
            raise ApiError(
                "validation_error",
                "This line cannot be marked paid yet.",
                400,
                details={"blockers": blockers},
            )
        line.payment_status = LinePaymentStatus.paid
        line.paid_at = datetime.now(UTC)
    else:
        line.payment_status = LinePaymentStatus.unpaid
        line.paid_at = None


def _blockers_if_paid(line) -> list[str]:
    """What would block this line if it were marked paid now (excludes 'unpaid')."""
    original = line.payment_status
    line.payment_status = LinePaymentStatus.paid
    try:
        return [r for r in validation.line_blockers(line) if r != "unpaid"]
    finally:
        line.payment_status = original


def _int(value, field: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ApiError("validation_error", f"{field} must be an integer.", 400)


def _decimal(value, field: str) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError):
        raise ApiError("validation_error", f"{field} must be a number.", 400)
