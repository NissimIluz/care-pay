"""Employment-term component (dynamic, per employee).

See docs/02-data-model.md section 3 and docs/03-employment-terms.md. A percentage component
(e.g. National Insurance = 3.6% of base salary) stores the rate in ``amount`` and the component
it is derived from in ``base_component_key``.
"""
from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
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
from app.models.enums import AmountType, ComponentCategory, ComponentFrequency, PayeeType


class EmploymentTerm(TimestampMixin, db.Model):
    __tablename__ = "employment_term"
    __table_args__ = (
        CheckConstraint(
            "amount_type = 'percent' OR base_component_key IS NULL",
            name="ck_base_component_only_for_percent",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    employee_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("employee.id"), nullable=False)

    component_key: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    category: Mapped[ComponentCategory] = mapped_column(SAEnum(ComponentCategory), nullable=False)
    frequency: Mapped[ComponentFrequency] = mapped_column(
        SAEnum(ComponentFrequency), nullable=False
    )
    amount_type: Mapped[AmountType] = mapped_column(SAEnum(AmountType), nullable=False)
    # For fixed_ils/per_unit: the ILS value. For percent: the rate (e.g. 3.60 = 3.6%).
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    # Only for percent components: the component_key the percentage is applied to.
    base_component_key: Mapped[str | None] = mapped_column(String, nullable=True)
    payee: Mapped[PayeeType] = mapped_column(SAEnum(PayeeType), nullable=False)
    # Fraction the employee pays via deduction (e.g. 0.5 for insurance). NULL/0 = none.
    employee_share_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    # Contractual minimum units (e.g. minimum Shabbatot). A shortfall is noted, not charged.
    min_units: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Pocket money and food only. An advance is part of the salary, not extra pay (D35).
    is_advance: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false(), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    employee = relationship("Employee", back_populates="terms")
    payment_methods = relationship(
        "TermPaymentMethod", back_populates="term", cascade="all, delete-orphan"
    )
