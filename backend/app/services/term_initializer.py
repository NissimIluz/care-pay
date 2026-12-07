"""Seed an employee's dynamic employment-term components from the configured defaults.

Called once when an employee is created (Phase 2). See docs/03-employment-terms.md for the
catalog and docs/decisions.md D3/D4.

The catalog below is the single source of truth for which components a new employee gets and
their shape. National Insurance and severance are PERCENTAGES of base_salary
(base_component_key).
"""
from __future__ import annotations

from app.models.employment_term import EmploymentTerm
from app.models.enums import (
    AmountType,
    ComponentCategory,
    ComponentFrequency,
    PayeeType,
    PaymentMethod,
)
from app.models.payment_method import TermPaymentMethod

# Allowed payment-method sets, reused below.
_ALL = (PaymentMethod.bank_transfer, PaymentMethod.check, PaymentMethod.cash)
_TRANSFER_CHECK = (PaymentMethod.bank_transfer, PaymentMethod.check)
_TRANSFER_ONLY = (PaymentMethod.bank_transfer,)


def build_catalog(defaults):
    """Return the list of component specs for a new employee, given EmploymentDefaults.

    Each spec is a plain dict mapping to EmploymentTerm columns plus ``methods`` /
    ``default_method``. TODO Phase 2: turn these into EmploymentTerm + TermPaymentMethod rows.
    """
    return [
        {
            "component_key": "base_salary",
            "name": "Base salary",
            "category": ComponentCategory.earning,
            "frequency": ComponentFrequency.monthly,
            "amount_type": AmountType.fixed_ils,
            "amount": defaults.base_salary,
            "payee": PayeeType.employee,
            "methods": _TRANSFER_CHECK,
            "default_method": PaymentMethod.bank_transfer,
        },
        {
            "component_key": "shabbat",
            "name": "Shabbat pay",
            "category": ComponentCategory.earning,
            "frequency": ComponentFrequency.per_unit,
            "amount_type": AmountType.per_unit,
            "amount": defaults.shabbat_rate,
            "min_units": defaults.min_shabbatot,
            "payee": PayeeType.employee,
            "methods": _ALL,
            "default_method": PaymentMethod.bank_transfer,
        },
        {
            "component_key": "pocket_money",
            "name": "Pocket money",
            "category": ComponentCategory.earning,
            "frequency": ComponentFrequency.weekly,
            "amount_type": AmountType.fixed_ils,
            "amount": defaults.pocket_money_weekly,
            "payee": PayeeType.employee,
            "methods": _ALL,
            "default_method": PaymentMethod.bank_transfer,
        },
        {
            "component_key": "food",
            "name": "Food",
            "category": ComponentCategory.earning,
            "frequency": ComponentFrequency.weekly,
            "amount_type": AmountType.fixed_ils,
            "amount": defaults.food_weekly,
            "payee": PayeeType.employee,
            "methods": _ALL,
            "default_method": PaymentMethod.bank_transfer,
        },
        {
            "component_key": "national_insurance",
            "name": "National Insurance",
            "category": ComponentCategory.employer_cost,
            "frequency": ComponentFrequency.monthly,
            "amount_type": AmountType.percent,
            "amount": defaults.national_insurance_percent,  # e.g. 3.60 (%)
            "base_component_key": defaults.national_insurance_base,  # base_salary
            "payee": PayeeType.national_insurance,
            "methods": _TRANSFER_ONLY,
            "default_method": PaymentMethod.bank_transfer,
        },
        {
            "component_key": "health_insurance",
            "name": "Insurance",
            "category": ComponentCategory.employer_cost,
            "frequency": ComponentFrequency.monthly,
            "amount_type": AmountType.fixed_ils,
            "amount": defaults.health_insurance_monthly,
            "employee_share_rate": defaults.health_insurance_employee_share,  # 0.5
            "payee": PayeeType.insurance_company,
            "methods": _ALL,
            "default_method": PaymentMethod.bank_transfer,
        },
        {
            "component_key": "severance",
            "name": "Severance (pitzuim)",
            "category": ComponentCategory.provision,
            "frequency": ComponentFrequency.monthly,
            "amount_type": AmountType.percent,
            "amount": defaults.severance_percent,  # e.g. 8.33 (%)
            "base_component_key": defaults.severance_base,  # base_salary
            "payee": PayeeType.severance_fund,
            "methods": _TRANSFER_ONLY,
            "default_method": PaymentMethod.bank_transfer,
        },
    ]


def seed_employee_terms(employee_id, defaults, session):
    """Create EmploymentTerm + TermPaymentMethod rows for a new employee.

    Iterates build_catalog(defaults) in order, assigning sort_order by position. The caller
    commits. See docs/03-employment-terms.md. Returns the created EmploymentTerm rows.
    """
    terms: list[EmploymentTerm] = []
    for sort_order, spec in enumerate(build_catalog(defaults)):
        methods = spec["methods"]
        default_method = spec["default_method"]
        term = EmploymentTerm(
            employee_id=employee_id,
            component_key=spec["component_key"],
            name=spec["name"],
            category=spec["category"],
            frequency=spec["frequency"],
            amount_type=spec["amount_type"],
            amount=spec["amount"],
            base_component_key=spec.get("base_component_key"),
            payee=spec["payee"],
            employee_share_rate=spec.get("employee_share_rate"),
            min_units=spec.get("min_units"),
            is_advance=bool(spec.get("is_advance", False)),
            is_active=True,
            sort_order=sort_order,
        )
        term.payment_methods = [
            TermPaymentMethod(method=m, is_default=(m == default_method)) for m in methods
        ]
        session.add(term)
        terms.append(term)
    return terms
