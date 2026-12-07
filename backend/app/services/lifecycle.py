"""Payment-sheet lifecycle transitions.

open -> pending_approval -> closed. A closed sheet can never reopen. Amounts freeze when the
sheet leaves 'open'. An open sheet can be deleted (D30). See docs/05-payment-sheet.md
section 5 and docs/decisions.md D6.
"""
from __future__ import annotations

from datetime import datetime, timezone

from app.errors import ApiError
from app.models.enums import SheetStatus
from app.services import validation

# Allowed forward transitions only.
_ALLOWED = {
    SheetStatus.open: {SheetStatus.pending_approval},
    SheetStatus.pending_approval: {SheetStatus.closed},
    SheetStatus.closed: set(),
}


def can_transition(current: SheetStatus, target: SheetStatus) -> bool:
    return target in _ALLOWED.get(current, set())


def submit_for_approval(sheet, session) -> None:
    """open -> pending_approval. Freezes amounts (only payment fields change afterwards)."""
    if not can_transition(sheet.status, SheetStatus.pending_approval):
        raise ApiError(
            "invalid_transition",
            f"Cannot submit a sheet in status '{sheet.status.value}'.",
            status=409,
        )
    sheet.status = SheetStatus.pending_approval
    session.add(sheet)


def close(sheet, session) -> None:
    """pending_approval -> closed. Runs close-gate validation first; closed is final."""
    if not can_transition(sheet.status, SheetStatus.closed):
        raise ApiError(
            "invalid_transition",
            f"Cannot close a sheet in status '{sheet.status.value}'.",
            status=409,
        )
    ok, blockers = validation.can_close(sheet)
    if not ok:
        raise ApiError(
            "validation_failed",
            "The sheet cannot be closed while it has validation errors.",
            status=422,
            details={"blockers": blockers},
        )
    sheet.status = SheetStatus.closed
    sheet.closed_at = datetime.now(timezone.utc)
    session.add(sheet)


def delete_open_sheet(sheet, session) -> None:
    """Remove an open sheet and its lines, Shabbat rows, and weekly demands (D30).

    Pending-approval and closed sheets stay. The employee and employment terms stay, so the
    same month can be created again. Parent demand links are cleared first; the database
    foreign keys do not cascade.
    """
    if sheet.status is not SheetStatus.open:
        raise ApiError(
            "invalid_transition",
            "Only an open payment sheet can be deleted.",
            status=409,
        )
    for line in sheet.lines:
        line.parent_line_id = None
    session.flush()
    session.delete(sheet)
