"""SQLAlchemy models. Importing this package registers every model with the metadata
(so Flask-Migrate / Alembic can see them). See docs/02-data-model.md.
"""
from __future__ import annotations

from app.models.bank_account import BankAccount
from app.models.employee import Employee
from app.models.employment_term import EmploymentTerm
from app.models.payment_method import TermPaymentMethod
from app.models.payment_sheet import PaymentSheet
from app.models.payment_sheet_line import PaymentSheetLine
from app.models.shabbat_detail import ShabbatDetail
from app.models.weekly_demand import WeeklyDemand

__all__ = [
    "BankAccount",
    "Employee",
    "EmploymentTerm",
    "TermPaymentMethod",
    "PaymentSheet",
    "PaymentSheetLine",
    "ShabbatDetail",
    "WeeklyDemand",
]
