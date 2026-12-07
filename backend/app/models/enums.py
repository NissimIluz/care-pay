"""Enumerations used across the data model. See docs/02-data-model.md."""
from __future__ import annotations

import enum


class ComponentCategory(enum.Enum):
    earning = "earning"
    deduction = "deduction"
    employer_cost = "employer_cost"
    provision = "provision"


class ComponentFrequency(enum.Enum):
    monthly = "monthly"
    weekly = "weekly"
    per_unit = "per_unit"  # e.g. per Shabbat


class AmountType(enum.Enum):
    fixed_ils = "fixed_ils"
    percent = "percent"  # a percentage of base_component_key's resolved amount
    per_unit = "per_unit"


class PayeeType(enum.Enum):
    employee = "employee"
    national_insurance = "national_insurance"
    insurance_company = "insurance_company"
    severance_fund = "severance_fund"


class PaymentMethod(enum.Enum):
    bank_transfer = "bank_transfer"
    check = "check"
    cash = "cash"


class SheetStatus(enum.Enum):
    open = "open"
    pending_approval = "pending_approval"
    closed = "closed"


class LinePaymentStatus(enum.Enum):
    unpaid = "unpaid"
    paid = "paid"
