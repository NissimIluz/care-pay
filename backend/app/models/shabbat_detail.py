"""Per-Shabbat selection within a payment sheet's Shabbat line.

See docs/02-data-model.md section 7. Only Saturdays on or after work_start_date are seeded.
The operator selects which of those are billable. Each selected Saturday is one charge.
A shortfall under the prorated minimum is a note, not an extra charge (decision D27).
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, Date, ForeignKey, Numeric, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin


class ShabbatDetail(TimestampMixin, db.Model):
    __tablename__ = "shabbat_detail"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    payment_sheet_line_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payment_sheet_line.id"), nullable=False
    )
    shabbat_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_selected: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rate: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    line = relationship("PaymentSheetLine", back_populates="shabbat_details")
