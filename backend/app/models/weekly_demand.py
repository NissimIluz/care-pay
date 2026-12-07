"""One weekly payment demand on a sheet (pocket money and food share these rows).

See docs/02-data-model.md section 5b and decision D10. Each row is one date in the sheet
month, on or after the employee's work_start_date, that falls on the weekday employment
started. The operator does not select these; generation is deterministic.
"""
from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin


class WeeklyDemand(TimestampMixin, db.Model):
    __tablename__ = "weekly_demand"
    __table_args__ = (
        UniqueConstraint("payment_sheet_id", "demand_date", name="uq_weekly_demand_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    payment_sheet_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payment_sheet.id"), nullable=False
    )
    demand_date: Mapped[date] = mapped_column(Date, nullable=False)

    sheet = relationship("PaymentSheet", back_populates="weekly_demands")
