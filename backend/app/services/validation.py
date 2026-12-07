"""Close-gate validation and the overdue red-warning rule.

See docs/05-payment-sheet.md sections 6 and 7.
"""

from __future__ import annotations

from datetime import date

from app.models.enums import LinePaymentStatus, PaymentMethod, SheetStatus


def line_blockers(line) -> list[str]:
    """Reasons a single line blocks closing. Empty list = OK (docs/05 section 6).

    - line not marked paid
    - bank_transfer/check paid with no reference (asmachta)
    - cash paid with no cash_payment_date
    """
    reasons: list[str] = []
    if line.is_summary:
        return reasons
    # An unpaid advance is not a debt, so it does not block closing (D35).
    if line.is_advance and line.payment_status is not LinePaymentStatus.paid:
        return reasons
    if line.payment_status is not LinePaymentStatus.paid:
        reasons.append("unpaid")
        return reasons
    if line.payment_method in (PaymentMethod.bank_transfer, PaymentMethod.check):
        if not (line.reference and line.reference.strip()):
            reasons.append("missing_reference")
    elif line.payment_method is PaymentMethod.cash and line.cash_payment_date is None:
        reasons.append("missing_cash_date")
    return reasons


def can_close(sheet) -> tuple[bool, list[dict]]:
    """Aggregate line_blockers over all lines. Returns (can_close, blockers)."""
    blockers: list[dict] = []
    for line in sheet.lines:
        for reason in line_blockers(line):
            blockers.append({"line_id": str(line.id), "reason": reason})
    return (len(blockers) == 0, blockers)


def is_overdue(
    period_year: int,
    period_month: int,
    status: SheetStatus,
    today: date | None = None,
) -> bool:
    """Red overdue warning for an open or pending_approval sheet. See docs/05 section 7 and D12.

    Closed sheets are never overdue. For open and pending_approval: no warning when the period
    is the current month, the next month, or the previous month before the 10th. Red warning
    when the period is the previous month on or after the 10th (D15: a Dec 2026 sheet warns
    from 10 Jan 2027 inclusive), or two or more months old.
    """
    if status is SheetStatus.closed:
        return False
    today = today or date.today()

    # Whole-month distance: how many months the period is behind the current month.
    months_behind = (today.year - period_year) * 12 + (today.month - period_month)

    if months_behind <= 0:
        # Current month or any future month (incl. next month).
        return False
    if months_behind == 1:
        # Previous month: overdue from the 10th of the current month, inclusive (D15).
        return today.day >= 10
    # Two or more months behind: always overdue.
    return True
