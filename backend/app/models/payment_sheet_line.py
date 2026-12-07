"""A component calculation or independently payable unit on a payment sheet (D20).

See docs/02-data-model.md section 6. ``calculated_amount`` is computed once and is immutable;
``component_key``/``name``/``payee`` are snapshots so historical sheets never change when the
employment term is later edited.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Uuid,
    false,
)
from sqlalchemy import (
    Enum as SAEnum,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin
from app.models.enums import LinePaymentStatus, PayeeType, PaymentMethod


class PaymentSheetLine(TimestampMixin, db.Model):
    __tablename__ = "payment_sheet_line"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    payment_sheet_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payment_sheet.id"), nullable=False, index=True
    )

    component_key: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    payee: Mapped[PayeeType] = mapped_column(SAEnum(PayeeType), nullable=False)
    # Summary rows retain the component calculation; child rows record each payment (D20).
    is_summary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Copied from the employment term when the sheet is created. Not edited on the sheet (D35).
    is_advance: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false(), nullable=False
    )
    parent_line_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("payment_sheet_line.id"), nullable=True, index=True
    )
    demand_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    demand_kind: Mapped[str | None] = mapped_column(String, nullable=True)
    unit_rate: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    units: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    # Shabbat only: prorated required floor for the shortfall note. Not an extra charge (D27).
    minimum_units: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    calculated_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    employee_deduction: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )

    payment_method: Mapped[PaymentMethod | None] = mapped_column(
        SAEnum(PaymentMethod), nullable=True
    )
    payment_status: Mapped[LinePaymentStatus] = mapped_column(
        SAEnum(LinePaymentStatus), default=LinePaymentStatus.unpaid, nullable=False
    )
    reference: Mapped[str | None] = mapped_column(String, nullable=True)  # asmachta
    cash_payment_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    cash_reference: Mapped[str | None] = mapped_column(String, nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    sheet = relationship("PaymentSheet", back_populates="lines")
    shabbat_details = relationship(
        "ShabbatDetail", back_populates="line", cascade="all, delete-orphan"
    )
