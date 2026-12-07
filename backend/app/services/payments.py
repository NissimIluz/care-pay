"""Record one payee/method group's unpaid demands without altering earlier payments (D22)."""

from datetime import UTC, datetime

from app.errors import ApiError
from app.models.enums import LinePaymentStatus, PayeeType, PaymentMethod, SheetStatus


def require_line_update_allowed(line, changes):
    """A recorded payment accepts only standalone Undo; corrections follow separately (D24)."""
    if line.payment_status is LinePaymentStatus.paid and changes != {"payment_status": "unpaid"}:
        raise ApiError(
            "paid_line_locked", "Undo this payment before changing its details.", 409
        )


def pay_group(sheet, payee, payment_method, reference, cash_payment_date=None) -> dict:
    """Validate all unpaid demands first; apply evidence only when the whole set is valid.

    The controller holds the sheet row lock until commit. Already-paid demands are never
    touched, including on retries or when payments were completed since the UI last fetched.
    """
    if sheet.status is SheetStatus.closed:
        raise ApiError("invalid_transition", "A closed sheet is immutable.", 409)
    try:
        payee = PayeeType(payee)
        payment_method = PaymentMethod(payment_method)
    except (ValueError, TypeError):
        raise ApiError("validation_error", "A valid payee and payment method are required.", 400)
    if not isinstance(reference, str) or not reference.strip():
        raise ApiError("validation_error", "A non-blank reference is required.", 400)
    reference = reference.strip()
    if payment_method is not PaymentMethod.cash and cash_payment_date is not None:
        raise ApiError("validation_error", "A payment date is only accepted for cash.", 400)
    unpaid = [
        line
        for line in sheet.lines
        if not line.is_summary
        and line.payment_status is LinePaymentStatus.unpaid
        and line.payee is payee
        and line.payment_method is payment_method
    ]
    blockers = [
        {"line_id": str(line.id), "reason": "missing_cash_date"}
        for line in unpaid
        if payment_method is PaymentMethod.cash and cash_payment_date is None
    ]
    if blockers:
        raise ApiError(
            "validation_failed",
            "Provide the cash payment date before marking this group paid.",
            422,
            details={"blockers": blockers},
        )
    paid_at = datetime.now(UTC)
    for line in unpaid:
        if line.payment_method is PaymentMethod.cash:
            line.cash_reference = reference
            if cash_payment_date is not None:
                line.cash_payment_date = cash_payment_date
        else:
            line.reference = reference
        line.payment_status = LinePaymentStatus.paid
        line.paid_at = paid_at
    return {"updated_count": len(unpaid), "updated_line_ids": [str(line.id) for line in unpaid]}
