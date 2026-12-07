"""Employee model. See docs/02-data-model.md section 1."""
from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import Boolean, Date, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin


class Employee(TimestampMixin, db.Model):
    __tablename__ = "employee"
    __table_args__ = (
        Index("ix_employee_name", "last_name", "first_name"),  # list screen ordering
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    first_name: Mapped[str] = mapped_column(String, nullable=False)
    last_name: Mapped[str] = mapped_column(String, nullable=False)
    work_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    bank_accounts = relationship(
        "BankAccount",
        back_populates="employee",
        cascade="all, delete-orphan",
        order_by="BankAccount.created_at",
    )
    terms = relationship(
        "EmploymentTerm", back_populates="employee", cascade="all, delete-orphan"
    )
    payment_sheets = relationship(
        "PaymentSheet", back_populates="employee", cascade="all, delete-orphan"
    )
