"""Payment-sheet calculation engine.

The ONLY place amounts are computed. Amounts are calculated once and are immutable
(docs/decisions.md D5), except while the sheet is open: Shabbat selection and obligated_days
recompute deterministically (D11, D13). See docs/05-payment-sheet.md.

Formulas (summary):
    factor             : obligated_days / days_in_month
    base_salary        : round2(amount * factor)
    shabbat            : selected eligible Shabbatot * rate
                         (a shortfall under the prorated minimum is a note, not a charge)
    pocket_money/food  : weekly_amount * count(anchor weekdays on or after work_start_date)
    national_insurance : round2(rate% * sum of every other resolved component)
                         (an advance on salary is left out; it is already part of the wage)
    health_insurance   : round2(amount * factor) to payee;
                         deduction = round2(that * employee_share_rate)
    severance          : round2(rate% * resolved(base_salary))

Weekly demands are NOT multiplied by factor (D10).
"""

from __future__ import annotations

import calendar
import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.errors import ApiError
from app.models.enums import AmountType, ComponentFrequency, LinePaymentStatus
from app.models.payment_sheet import PaymentSheet
from app.models.payment_sheet_line import PaymentSheetLine
from app.models.shabbat_detail import ShabbatDetail
from app.models.weekly_demand import WeeklyDemand

_CENTS = Decimal("0.01")
_SATURDAY = 5  # date.weekday(): Monday=0 ... Saturday=5


def round2(value: Decimal) -> Decimal:
    """Round half-up to 2 decimals (docs/09-open-questions.md #11)."""
    return Decimal(value).quantize(_CENTS, rounding=ROUND_HALF_UP)


def days_in_month(year: int, month: int) -> int:
    """Calendar length of the month (28-31)."""
    return calendar.monthrange(year, month)[1]


def default_obligated_days(year: int, month: int, work_start: date) -> Decimal:
    """Calendar days in the month on or after work_start, counting both ends.

    0 when the month ends before work_start. A later full month is the month length.
    See docs decision D13.
    """
    length = days_in_month(year, month)
    first = date(year, month, 1)
    last = date(year, month, length)
    if work_start <= first:
        return Decimal(length)
    if work_start > last:
        return Decimal(0)
    # Days from work_start to end of month, inclusive of both ends.
    return Decimal((last - work_start).days + 1)


def weekly_demand_dates(year: int, month: int, work_start: date) -> list[date]:
    """Dates in the month, on or after work_start, on work_start's weekday (D10)."""
    length = days_in_month(year, month)
    anchor_weekday = work_start.weekday()
    out: list[date] = []
    for day in range(1, length + 1):
        d = date(year, month, day)
        if d >= work_start and d.weekday() == anchor_weekday:
            out.append(d)
    return out


def shabbatot_in_period(year: int, month: int, work_start: date) -> list[date]:
    """Saturdays in the month on or after work_start (seeds shabbat_detail rows)."""
    length = days_in_month(year, month)
    out: list[date] = []
    for day in range(1, length + 1):
        d = date(year, month, day)
        if d >= work_start and d.weekday() == _SATURDAY:
            out.append(d)
    return out


def _factor(obligated_days: Decimal, dim: int) -> Decimal:
    return Decimal(obligated_days) / Decimal(dim)


def _active_terms_by_key(employee) -> dict:
    return {t.component_key: t for t in employee.terms if t.is_active}


# --------------------------------------------------------------------------- #
# Sheet creation
# --------------------------------------------------------------------------- #
def build_sheet(employee, period_year: int, period_month: int, config) -> PaymentSheet:
    """Create an unsaved PaymentSheet with lines, weekly demands and Shabbat details.

    Amounts are computed once from the employee's active terms and the period. The caller adds
    the returned object graph to a session. Raises ValueError if the month ends before
    work_start_date (the blueprint maps this to 409). See docs/05-payment-sheet.md section 1.
    """
    dim = days_in_month(period_year, period_month)
    if date(period_year, period_month, dim) < employee.work_start_date:
        raise ValueError("The period ends before the employee's work start date.")

    obligated_days = default_obligated_days(period_year, period_month, employee.work_start_date)
    sheet = PaymentSheet(
        employee_id=employee.id,
        period_year=period_year,
        period_month=period_month,
        obligated_days=round2(obligated_days),
    )

    demand_dates = weekly_demand_dates(period_year, period_month, employee.work_start_date)
    sheet.weekly_demands = [WeeklyDemand(demand_date=d) for d in demand_dates]
    weekly_count = len(demand_dates)

    shabbat_dates = shabbatot_in_period(period_year, period_month, employee.work_start_date)
    factor = _factor(sheet.obligated_days, dim)

    resolved: dict[str, Decimal] = {}
    lines: list[PaymentSheetLine] = []
    active = sorted((t for t in employee.terms if t.is_active), key=lambda t: t.sort_order)
    advance_keys = _advance_keys(active)
    ordered = _national_insurance_last(
        active, lambda t: t.component_key, lambda t: t.base_component_key
    )
    for term in ordered:
        line = _build_line(term, factor, weekly_count, shabbat_dates, resolved, advance_keys)
        resolved[term.component_key] = line.calculated_amount
        lines.append(line)
    sheet.lines = lines
    for line in lines:
        if line.is_summary:
            sync_payment_demands(line)
    return sheet


def _build_line(term, factor, weekly_count, shabbat_dates, resolved, advance_keys) -> PaymentSheetLine:
    line = PaymentSheetLine(
        id=uuid.uuid4(),
        component_key=term.component_key,
        name=term.name,
        payee=term.payee,
        payment_method=_default_method(term),
        is_summary=term.component_key in {"shabbat", "pocket_money", "food"},
        is_advance=term.component_key in _ADVANCE_COMPONENTS and bool(term.is_advance),
        unit_rate=term.amount,
    )

    if term.frequency is ComponentFrequency.per_unit:
        # Shabbat: all eligible Saturdays start selected (operator can deselect while open).
        rate = term.amount
        line.shabbat_details = [
            ShabbatDetail(shabbat_date=d, is_selected=True, rate=rate) for d in shabbat_dates
        ]
        line.minimum_units = round2(Decimal(term.min_units or 0) * factor)
        selected = len(shabbat_dates)
        line.units = Decimal(selected)
        line.calculated_amount = round2(Decimal(selected) * rate)
    elif term.frequency is ComponentFrequency.weekly:
        line.units = Decimal(weekly_count)
        line.calculated_amount = round2(term.amount * Decimal(weekly_count))
    elif term.amount_type is AmountType.percent:
        line.calculated_amount = round2(
            term.amount / Decimal(100) * _percent_base(term, resolved, advance_keys)
        )
    else:  # monthly fixed_ils
        line.calculated_amount = round2(term.amount * factor)

    if term.employee_share_rate:
        line.employee_deduction = round2(line.calculated_amount * term.employee_share_rate)
    return line


def _default_method(term):
    for m in term.payment_methods:
        if m.is_default:
            return m.method
    return term.payment_methods[0].method if term.payment_methods else None


# --------------------------------------------------------------------------- #
# Recomputation while the sheet is open
# --------------------------------------------------------------------------- #
def recompute_shabbat_line(line) -> None:
    """Charge one unit per selected Shabbat. The snapshotted minimum is not billed (D27).

    Only while the sheet is open.
    """
    rate = line.unit_rate or (line.shabbat_details[0].rate if line.shabbat_details else Decimal(0))
    selected = sum(1 for detail in line.shabbat_details if detail.is_selected)
    line.units = Decimal(selected)
    line.calculated_amount = round2(Decimal(selected) * rate)
    if line.is_summary:
        sync_payment_demands(line)


def recompute_prorated_lines(sheet) -> None:
    """Recompute monthly amounts and the Shabbat minimum after obligated_days changes (D13).

    Weekly demands are left as generated (D10). Only while the sheet is open.
    """
    dim = days_in_month(sheet.period_year, sheet.period_month)
    factor = _factor(sheet.obligated_days, dim)
    terms = _active_terms_by_key(sheet.employee)
    resolved: dict[str, Decimal] = {}

    roots = sorted(
        (line for line in sheet.lines if line.parent_line_id is None),
        key=lambda line_: _line_sort(line_, terms),
    )
    advance_keys = {line.component_key for line in roots if line.is_advance}
    for line in _national_insurance_last(
        roots,
        lambda line_: line_.component_key,
        lambda line_: terms.get(line_.component_key).base_component_key
        if terms.get(line_.component_key) is not None
        else None,
    ):
        previous_values = (line.calculated_amount, line.units, line.minimum_units,
                           line.employee_deduction)
        term = terms.get(line.component_key)
        if term is None:
            resolved[line.component_key] = line.calculated_amount
            continue

        if term.frequency is ComponentFrequency.per_unit:
            line.minimum_units = round2(Decimal(term.min_units or 0) * factor)
            recompute_shabbat_line(line)
        elif term.frequency is ComponentFrequency.weekly:
            pass  # not prorated (D10)
        elif term.amount_type is AmountType.percent:
            line.calculated_amount = round2(
                term.amount / Decimal(100) * _percent_base(term, resolved, advance_keys)
            )
        else:
            line.calculated_amount = round2(term.amount * factor)

        if term.employee_share_rate:
            line.employee_deduction = round2(line.calculated_amount * term.employee_share_rate)
        current_values = (line.calculated_amount, line.units, line.minimum_units,
                          line.employee_deduction)
        if (not line.is_summary and line.payment_status is LinePaymentStatus.paid
                and current_values != previous_values):
            raise ApiError(
                "paid_amount_locked", "Undo the affected payment before changing days.", 409
            )

        resolved[line.component_key] = line.calculated_amount


def payment_demands(line) -> list[PaymentSheetLine]:
    """Return a summary's dated/adjustment children, in display order (D20)."""
    return sorted(
        (child for child in line.sheet.lines if child.parent_line_id == line.id),
        key=lambda child: (child.demand_date is None, child.demand_date or date.max),
    )


def sync_payment_demands(line) -> None:
    """Allocate a calculated component to independently payable units without losing payments.

    Called only on new/open sheets. Stable keys preserve IDs and payment metadata. Paid
    demands cannot change amount or disappear; the surrounding request rolls back on failure.
    """
    expected = []
    rate = line.unit_rate or Decimal(0)
    if line.component_key in {"pocket_money", "food"}:
        expected = [
            ("weekly", d.demand_date, Decimal(1), round2(rate))
            for d in sorted(line.sheet.weekly_demands, key=lambda d: d.demand_date)
        ]
    elif line.component_key == "shabbat":
        expected = [
            ("shabbat", detail.shabbat_date, Decimal(1), round2(detail.rate))
            for detail in sorted(line.shabbat_details, key=lambda item: item.shabbat_date)
            if detail.is_selected
        ]

    existing = {(d.demand_kind, d.demand_date): d for d in payment_demands(line)}
    desired = {(kind, day): (units, amount) for kind, day, units, amount in expected}
    for key, child in existing.items():
        if child.payment_status is LinePaymentStatus.paid and (
            key not in desired or (child.units, child.calculated_amount) != desired[key]
        ):
            raise ApiError(
                "paid_amount_locked",
                "Undo the affected payment before changing its amount or Shabbat selection.",
                409,
            )
    for key, child in existing.items():
        if key not in desired:
            line.sheet.lines.remove(child)
    for kind, day, units, amount in expected:
        child = existing.get((kind, day))
        if child is None:
            child = PaymentSheetLine(
                id=uuid.uuid4(),
                parent_line_id=line.id,
                is_summary=False,
                component_key=line.component_key,
                name=line.name,
                payee=line.payee,
                demand_kind=kind,
                demand_date=day,
                unit_rate=rate,
                payment_method=line.payment_method,
                payment_status=LinePaymentStatus.unpaid,
                employee_deduction=Decimal("0.00"),
                is_advance=bool(line.is_advance),
            )
            line.sheet.lines.append(child)
        child.is_advance = bool(line.is_advance)
        if child.payment_status is not LinePaymentStatus.paid:
            child.units = units
            child.calculated_amount = amount


_ADVANCE_COMPONENTS = frozenset({"pocket_money", "food"})


def _advance_keys(terms) -> set[str]:
    return {
        term.component_key
        for term in terms
        if term.component_key in _ADVANCE_COMPONENTS and bool(term.is_advance)
    }


def _percent_base(term, resolved, advance_keys) -> Decimal:
    """National Insurance is 3.6% of every other resolved amount (D32).

    The stored ``base_component_key`` is not used for that component, so existing rows do not
    need a database update. An advance on salary is omitted: that money is already inside the
    wage, not added to it (D35). Every other percent component still uses its stored base.
    """
    if term.component_key == "national_insurance":
        return sum(
            (amount for key, amount in resolved.items() if key not in advance_keys),
            Decimal(0),
        )
    return resolved.get(term.base_component_key, Decimal(0))


def _national_insurance_last(items, component_key, base_key):
    """Calculate National Insurance after the amounts it totals, then anything based on it."""
    rest, national, after = [], [], []
    for item in items:
        if component_key(item) == "national_insurance":
            national.append(item)
        elif base_key(item) == "national_insurance":
            after.append(item)
        else:
            rest.append(item)
    return rest + national + after


def _line_sort(line, terms) -> int:
    term = terms.get(line.component_key)
    return term.sort_order if term else 999


# --------------------------------------------------------------------------- #
# Derived read models
# --------------------------------------------------------------------------- #
def payee_totals(sheet) -> list[dict]:
    """Group line amounts by payee into to_pay / paid / remaining (docs/05 section 3).

    The employee total is net of the whole sheet's employee deductions (D17); other payees are
    gross. 'paid' sums payable demands currently marked paid. Method subtotals use the
    selected method of each payable demand, with a separate net-pay adjustment (D21).
    """
    from app.models.enums import LinePaymentStatus, PayeeType, PaymentMethod

    order = [
        PayeeType.employee,
        PayeeType.national_insurance,
        PayeeType.insurance_company,
        PayeeType.severance_fund,
    ]
    gross: dict = {p: Decimal(0) for p in order}
    paid: dict = {p: Decimal(0) for p in order}
    methods: dict = {p: {} for p in order}
    advance_paid: dict = {p: Decimal(0) for p in order}
    advance_outside_bank: dict = {p: Decimal(0) for p in order}
    total_deduction = Decimal(0)

    for line in sheet.lines:
        if line.parent_line_id is not None:
            continue  # component amounts are counted once, using the summary
        # An advance is not extra pay. Only a week marked paid reduces what remains (D35).
        if not line.is_advance:
            gross[line.payee] = gross.get(line.payee, Decimal(0)) + line.calculated_amount
        for demand in payment_demands(line) if line.is_summary else [line]:
            paid_now = demand.payment_status is LinePaymentStatus.paid
            if line.is_advance and not paid_now:
                continue
            group = methods[line.payee].setdefault(
                demand.payment_method, {"to_pay": Decimal(0), "paid": Decimal(0)}
            )
            group["to_pay"] += demand.calculated_amount
            if paid_now:
                paid[line.payee] = paid.get(line.payee, Decimal(0)) + demand.calculated_amount
                group["paid"] += demand.calculated_amount
                if line.is_advance:
                    advance_paid[line.payee] += demand.calculated_amount
                    if demand.payment_method is not PaymentMethod.bank_transfer:
                        advance_outside_bank[line.payee] += demand.calculated_amount
        total_deduction += line.employee_deduction or Decimal(0)

    totals = []
    for payee in order:
        if payee not in gross:
            continue
        to_pay = gross[payee]
        paid_amt = paid[payee]
        adjustment = -total_deduction if payee is PayeeType.employee else Decimal(0)
        to_pay += adjustment
        by_method = []
        for method in [PaymentMethod.bank_transfer, PaymentMethod.check, PaymentMethod.cash, None]:
            group = methods[payee].get(method)
            if group is not None:
                by_method.append(
                    {
                        "payment_method": method.value if method is not None else None,
                        "to_pay": str(round2(group["to_pay"])),
                        "paid": str(round2(group["paid"])),
                        "remaining": str(round2(group["to_pay"] - group["paid"])),
                    }
                )
        totals.append(
            {
                "payee": payee.value,
                "to_pay": str(round2(to_pay)),
                "paid": str(round2(paid_amt)),
                "remaining": str(round2(to_pay - paid_amt)),
                "deduction_adjustment": str(round2(adjustment)),
                "advance_adjustment": str(round2(-advance_paid[payee])),
                "advances_paid_outside_bank": str(round2(advance_outside_bank[payee])),
                "by_method": by_method,
            }
        )
    return totals


def shabbat_line(sheet):
    """Return the sheet's Shabbat line, or None."""
    for line in sheet.lines:
        if line.parent_line_id is None and (
            line.shabbat_details or line.component_key == "shabbat"
        ):
            return line
    return None


def _has_minimum_charge(line) -> bool:
    """Closed legacy sheets may still carry a paid-era minimum adjustment row."""
    sheet = line.sheet
    if sheet is None:
        return False
    return any(
        child.parent_line_id == line.id and child.demand_kind == "minimum" for child in sheet.lines
    )


def shabbat_billing(sheet, contract_minimum: int | None) -> dict | None:
    """Note when the selection is under the prorated minimum. The shortfall is not billed (D27)."""
    line = shabbat_line(sheet)
    if line is None:
        return None
    selected = sum(1 for detail in line.shabbat_details if detail.is_selected)
    billed = line.units or Decimal(0)
    required = line.minimum_units or Decimal(0)
    needs = Decimal(selected) < required and not _has_minimum_charge(line)
    payload = {
        "selected_count": selected,
        "contract_minimum": contract_minimum,
        "required_units": str(round2(required)),
        "billed_units": str(round2(billed)),
        "needs_explanation": needs,
    }
    if needs:
        payload["explanation"] = shabbat_explanation(
            selected=selected,
            contract_minimum=contract_minimum,
            required=required,
            obligated_days=sheet.obligated_days,
            dim=days_in_month(sheet.period_year, sheet.period_month),
        )
    return payload


def shabbat_explanation(
    selected: int,
    contract_minimum: int | None,
    required: Decimal,
    obligated_days: Decimal,
    dim: int,
) -> str:
    """Plain-language note when the selection is below the prorated minimum (D27).

    ASCII punctuation only (AGENTS.md UI-copy rule).
    """
    noun = "Shabbat" if selected == 1 else "Shabbatot"
    verb = "was" if selected == 1 else "were"
    return (
        f"{selected} {noun} {verb} selected. "
        f"The contract minimum is {contract_minimum}, prorated to {round2(required)} "
        f"because this period covers {round2(obligated_days)} of {dim} days. "
        f"The shortfall is not charged."
    )
