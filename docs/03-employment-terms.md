# 03 — Employment terms (dynamic components)

Employment terms are modeled as **dynamic rows per employee**, not hard-coded fields. When an
employee is created, the system seeds one `employment_term` row per component from the `.env`
defaults (the `term_initializer` service). Each component also gets its allowed
`term_payment_method` rows. Everything is editable per employee afterward.

This design lets us add/remove components later without schema changes, and lets each employee
have individualized terms.

## The default component catalog

Values come from [`.env.example`](../.env.example). Amounts in ILS unless noted.

| `component_key`      | Display name          | category       | frequency | amount_type | default amount | base      | payee                | employee share | allowed methods                     | default method |
|----------------------|-----------------------|----------------|-----------|-------------|----------------|-----------|----------------------|----------------|-------------------------------------|----------------|
| `base_salary`        | Base salary           | earning        | monthly   | fixed_ils   | 6,500          | —         | employee             | —              | bank_transfer, check                | bank_transfer  |
| `shabbat`            | Shabbat pay           | earning        | per_unit  | per_unit    | 440 / Shabbat  | —         | employee             | —              | bank_transfer, check, cash          | bank_transfer  |
| `pocket_money`       | Pocket money          | earning        | weekly    | fixed_ils   | 100 / week     | —         | employee             | —              | bank_transfer, check, cash          | bank_transfer  |
| `food`               | Food                  | earning        | weekly    | fixed_ils   | 200 / week     | —         | employee             | —              | bank_transfer, check, cash          | bank_transfer  |
| `national_insurance` | National Insurance    | employer_cost  | monthly   | **percent** | **3.60 %**     | every other component (D32) | national_insurance | —           | bank_transfer                       | bank_transfer  |
| `health_insurance`   | Insurance             | employer_cost  | monthly   | fixed_ils   | 280            | —         | insurance_company    | **0.5**        | bank_transfer, check, cash          | bank_transfer  |
| `severance`          | Severance (pitzuim)   | provision      | monthly   | **percent** | **8.33 %**     | `base_salary` | severance_fund   | —              | bank_transfer                       | bank_transfer  |

Additional contractual setting:

- **Minimum Shabbatot** (`min_units` on the `shabbat` component) — the contractual minimum
  number of Shabbatot for the employee. Default is **3** (decision D14), then prorated by the
  sheet's obligated-days factor. If the selection is below that prorated figure, the sheet
  shows a note and does not charge the shortfall (decision D27).
- **Severance** is **8.33% of the base salary** (decision D29) and only a transfer to the fund
  (`bank_transfer` to `severance_fund`, decision D16).

## Field-by-field meaning

Each `employment_term` row answers the questions the spec listed:

- **Component name** → `name` (+ stable `component_key`).
- **Type** → `category` (earning / deduction / employer_cost / provision).
- **Monthly / weekly / by number of days** → `frequency` (`monthly`, `weekly`, `per_unit`).
  Weekly and per-unit components multiply by a count derived from the period.
- **Who is paid** → `payee` (employee / national_insurance / insurance_company /
  severance_fund).
- **How it can be paid** → the `term_payment_method` rows (one of which is the default).
- **Amount to deduct / amount type (percent or ILS)** → `amount_type` + `amount`.
- **Where the percentage is derived from** → `base_component_key` (only for `percent`).
- **Amount per operation / per unit** → for `per_unit` (Shabbat), `amount` is the per-unit rate.
- **Employee's share (deduction)** → `employee_share_rate` (e.g. 0.5 for insurance). Insurance
  can be edited on the employee screen (decision D33). Empty or 0 means no deduction.

## How each component is computed (preview)

Full calculation rules live in [Payment sheet](05-payment-sheet.md). Summary:

- `base_salary` (monthly, fixed): `amount`. → to employee.
- `shabbat` (per_unit): `selected eligible Shabbatot × rate`. `factor` is the sheet's
  obligated-days proration (decision D13) and is applied to `min_units` for the note only.
  The operator selects which eligible Shabbatot are billable. When the selection is below
  `round2(min_units × factor)`, the sheet shows a note and does not add a charge (decision D27).
  → to employee.
- `pocket_money` / `food` (weekly, fixed): `weekly_amount × count(anchor weekdays on or after
  work_start_date)` (decision D10). Not multiplied by `factor`. → to employee. The operator
  chooses whether each one is an addition to salary or an advance on salary (decision D35).
  The default is an addition. An advance is not extra pay: only a week marked paid reduces
  the salary still owed.
- `national_insurance` (percent of the total): `rate% × sum of every other resolved component`
  (decision D32). Full month: `3.6% × 10,281.45 = 370.13`. The stored `base_component_key`
  is not read for this component. An advance on salary is left out of that sum (D35).
  → to National Insurance.
- `health_insurance` (monthly, fixed): `round2(amount × factor)` → to insurance company; of
  which `round2(that × employee_share_rate)` is recorded as a **deduction from the employee**.
  Full month: 280, deduction 140.
- `severance` (percent of base): `round2(rate% × resolved(base_salary))`, where the base is
  already prorated and rounded. Full month: `8.33% × 6,500 = 541.45`. → to the severance
  fund, by bank transfer only (D16).

## Percentage components — the base derivation

National Insurance is **3.6% of the total** of every other component (decision D32). The row
still stores the rate. Its `base_component_key` may still say `base_salary` on existing rows;
the calculation does not use that field for this component, so no database update is required.

```
component_key      = national_insurance
amount_type        = percent
amount             = 3.60        # the rate, not ILS
payee              = national_insurance
```

Severance still stores the component it is derived from:

```
component_key      = severance
amount_type        = percent
amount             = 8.33        # the rate, not ILS
base_component_key = base_salary
payee              = severance_fund
```

For severance, and for any other percent component, the calculation engine resolves
`base_component_key` to that component's resolved amount and applies the rate. National
Insurance does not use the stored base: its rate applies to the sum of the other resolved
amounts (D32). Editing the base salary changes severance directly and changes National
Insurance because the base salary is part of that total.

## Seeding behavior (`term_initializer`)

On employee creation:

1. Read defaults from config (`.env`).
2. Insert one `employment_term` per catalog entry for the new `employee_id`.
3. Insert the `term_payment_method` rows (marking the default method).
4. For `severance`, set `base_component_key = base_salary`. A `national_insurance` row may
   still store that key; calculation ignores it (D32).
5. For `shabbat`, set `min_units` from config.

The catalog itself is defined in config/code (not a DB table) in the current milestone; a
future phase may move it to an editable admin-managed table.

## Adding a term (decision D28)

The employee screen has an editor that inserts one more `employment_term` for that employee
(`POST /api/employees/:id/terms`). Seeded rows are left as they are. The new row is active,
sorted after the existing terms, and included only on payment sheets created afterward.

The editor sets the display name, category, payee, allowed payment methods (one default),
an optional employee share, and one calculation:

| Editor choice | Stored shape | Future-sheet amount |
|---------------|--------------|---------------------|
| Monthly fixed amount | `frequency = monthly`, `amount_type = fixed_ils` | `round2(amount × factor)`, one payable line |
| Weekly fixed amount | `frequency = weekly`, `amount_type = fixed_ils` | `round2(amount × weekly demand count)`, one payable line |
| Percent of another component | `frequency = monthly`, `amount_type = percent`, `base_component_key` set | `round2(rate% × resolved(base))`, one payable line |

`per_unit` stays reserved for the seeded Shabbat component and cannot be added here. A weekly
term added this way is one payable line for the month. It does not split into dated demands;
pocket money and food remain the components that do.

`component_key` is derived from the name, kept unique for that employee, and never reuses a
catalog key (`base_salary`, `shabbat`, `pocket_money`, `food`, `national_insurance`,
`health_insurance`, `severance`). A percent term's base must be another active component on
the same employee. Because the new row sorts last, that base is already resolved when the
rate is applied.
