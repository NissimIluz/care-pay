"""Create an extra employment term for one employee.

Seeded catalog rows still come from term_initializer. This service adds one more component
from the Screen 2 editor. The new row applies to future payment sheets only.
See docs/03-employment-terms.md and decision D28.
"""
from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from app.errors import ApiError
from app.models.employment_term import EmploymentTerm
from app.models.enums import (
    AmountType,
    ComponentCategory,
    ComponentFrequency,
    PayeeType,
    PaymentMethod,
)
from app.models.payment_method import TermPaymentMethod

_MONEY = Decimal("0.01")
_RATE = Decimal("0.0001")
_MAX_MONEY = Decimal("9999999999.99")
_SLUG = re.compile(r"[^a-z0-9]+")
# Catalog keys drive special sheet behavior (Shabbat selection, weekly demand children,
# National Insurance's base). A term added from the editor must not reuse them.
_RESERVED_KEYS = frozenset(
    {
        "base_salary",
        "shabbat",
        "pocket_money",
        "food",
        "national_insurance",
        "health_insurance",
        "severance",
    }
)


def create_employee_term(employee, body: dict, session) -> EmploymentTerm:
    """Validate ``body`` and insert one active term. The caller commits."""
    if not isinstance(body, dict):
        raise ApiError("validation_error", "A JSON object body is required.", 400)

    name = _name(body.get("name"))
    category = _enum(ComponentCategory, body.get("category"), "category")
    frequency = _enum(ComponentFrequency, body.get("frequency"), "frequency")
    amount_type = _enum(AmountType, body.get("amount_type"), "amount_type")
    payee = _enum(PayeeType, body.get("payee"), "payee")
    _reject_reserved_shapes(frequency, amount_type)

    amount = _money(body.get("amount"), "amount")
    base_key = _base_key(employee, amount_type, body.get("base_component_key"))
    share = _share(body.get("employee_share_rate"))
    methods, default = _methods(body.get("methods"), body.get("default_method"))

    taken = {term.component_key for term in employee.terms}
    sort_order = max((term.sort_order for term in employee.terms), default=-1) + 1
    term = EmploymentTerm(
        employee_id=employee.id,
        component_key=_component_key(name, taken),
        name=name,
        category=category,
        frequency=frequency,
        amount_type=amount_type,
        amount=amount,
        base_component_key=base_key,
        payee=payee,
        employee_share_rate=share,
        is_advance=False,
        min_units=None,
        is_active=True,
        sort_order=sort_order,
    )
    term.payment_methods = [
        TermPaymentMethod(method=method, is_default=(method == default)) for method in methods
    ]
    session.add(term)
    return term


def _name(value) -> str:
    name = (value or "").strip() if isinstance(value, str) else ""
    if not name:
        raise ApiError("validation_error", "name is required.", 400)
    if len(name) > 120:
        raise ApiError("validation_error", "name must be 120 characters or fewer.", 400)
    return name


def _enum(enum_cls, value, field: str):
    try:
        return enum_cls(value)
    except ValueError:
        raise ApiError("validation_error", f"Unknown {field}.", 400)


def _reject_reserved_shapes(frequency: ComponentFrequency, amount_type: AmountType) -> None:
    if frequency is ComponentFrequency.per_unit or amount_type is AmountType.per_unit:
        raise ApiError(
            "validation_error",
            "per_unit is reserved for Shabbat pay and cannot be added here.",
            400,
        )
    if frequency is ComponentFrequency.weekly and amount_type is not AmountType.fixed_ils:
        raise ApiError(
            "validation_error",
            "A weekly term must use a fixed ILS amount.",
            400,
        )
    if amount_type is AmountType.percent and frequency is not ComponentFrequency.monthly:
        raise ApiError(
            "validation_error",
            "A percent term must be monthly.",
            400,
        )


def _money(value, field: str) -> Decimal:
    try:
        amount = Decimal(str(value)).quantize(_MONEY, rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError):
        raise ApiError("validation_error", f"{field} must be a number.", 400)
    if amount < 0 or amount > _MAX_MONEY:
        raise ApiError("validation_error", f"{field} must be between 0 and {_MAX_MONEY}.", 400)
    return amount


def _base_key(employee, amount_type: AmountType, value) -> str | None:
    if amount_type is not AmountType.percent:
        if value not in (None, ""):
            raise ApiError(
                "validation_error",
                "base_component_key is only valid for percent components.",
                400,
            )
        return None
    key = (value or "").strip() if isinstance(value, str) else ""
    if not key:
        raise ApiError("validation_error", "A percent term needs base_component_key.", 400)
    match = next((term for term in employee.terms if term.component_key == key), None)
    if match is None or not match.is_active:
        raise ApiError(
            "validation_error",
            "base_component_key must refer to an active component on this employee.",
            400,
        )
    return key


def _share(value) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        rate = Decimal(str(value)).quantize(_RATE, rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError):
        raise ApiError("validation_error", "employee_share_rate must be a number.", 400)
    if rate < 0 or rate > 1:
        raise ApiError(
            "validation_error",
            "employee_share_rate must be between 0 and 1.",
            400,
        )
    return None if rate == 0 else rate


def _methods(raw_methods, default_method) -> tuple[list[PaymentMethod], PaymentMethod]:
    if not isinstance(raw_methods, list) or not raw_methods:
        raise ApiError("validation_error", "At least one payment method is required.", 400)
    methods: list[PaymentMethod] = []
    for raw in raw_methods:
        try:
            method = PaymentMethod(raw)
        except ValueError:
            raise ApiError("validation_error", "Unknown payment method.", 400)
        if method not in methods:
            methods.append(method)
    if default_method in (None, ""):
        return methods, methods[0]
    try:
        default = PaymentMethod(default_method)
    except ValueError:
        raise ApiError("validation_error", "Unknown default payment method.", 400)
    if default not in methods:
        raise ApiError("validation_error", "The default method must be in the list.", 400)
    return methods, default


def _component_key(name: str, taken: set[str]) -> str:
    slug = _SLUG.sub("_", name.strip().lower()).strip("_")
    if not slug or slug[0].isdigit():
        slug = f"custom_{slug}".strip("_") if slug else "custom"
    candidate = slug
    suffix = 2
    while candidate in taken or candidate in _RESERVED_KEYS:
        candidate = f"{slug}_{suffix}"
        suffix += 1
    return candidate
