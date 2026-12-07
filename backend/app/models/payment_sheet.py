"""Monthly payment sheet (one per employee per month).

See docs/02-data-model.md section 5 and docs/05-payment-sheet.md for the lifecycle.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    Numeric,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin
from app.models.enums import SheetStatus


class PaymentSheet(TimestampMixin, db.Model):
    __tablename__ = "payment_sheet"
    __table_args__ = (
        UniqueConstraint("employee_id", "period_year", "period_month", name="uq_sheet_period"),
        # Upper bound (days in the month) is enforced in the service. See docs D13.
        CheckConstraint("obligated_days >= 0", name="ck_obligated_days_non_negative"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    employee_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("employee.id"), nullable=False)
    period_year: Mapped[int] = mapped_column(Integer, nullable=False)
    period_month: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-12
    status: Mapped[SheetStatus] = mapped_column(
        SAEnum(SheetStatus), default=SheetStatus.open, nullable=False, index=True
    )
    # Days the employee is obligated to work this month. May be fractional (D13).
    obligated_days: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    employee = relationship("Employee", back_populates="payment_sheets")
    lines = relationship(
        "PaymentSheetLine", back_populates="sheet", cascade="all, delete-orphan"
    )
    weekly_demands = relationship(
        "WeeklyDemand", back_populates="sheet", cascade="all, delete-orphan"
    )
