"""Allowed payment methods per employment-term component.

See docs/02-data-model.md section 4. Exactly one row per component has is_default = True.
"""
from __future__ import annotations

import uuid

from sqlalchemy import Boolean, Enum as SAEnum, ForeignKey, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin
from app.models.enums import PaymentMethod


class TermPaymentMethod(TimestampMixin, db.Model):
    __tablename__ = "term_payment_method"
    __table_args__ = (
        UniqueConstraint("employment_term_id", "method", name="uq_term_method"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    employment_term_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employment_term.id"), nullable=False
    )
    method: Mapped[PaymentMethod] = mapped_column(SAEnum(PaymentMethod), nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    term = relationship("EmploymentTerm", back_populates="payment_methods")
