# 02 — Data model

The local database is a SQLite file, `data/carepay.db` (decision D39). A PostgreSQL
`DATABASE_URL` still works. All money is `NUMERIC(12,2)`. All primary keys are UUID,
generated in the application (`uuid4`), except small reference tables. Every table has
`created_at` and `updated_at` (UTC).

## Entity relationship (overview)

```
employee (GUID) 1───* bank_account
    │
    │ 1───* employment_term ───* term_payment_method  (allowed methods per component)
    │                        └── base_component  (self-FK, for percentage components)
    │
    └─ 1───* payment_sheet (one per month) 1───* payment_sheet_line
                                              ├── payment_sheet 1───* weekly_demand
                                              └── payment_sheet_line 1───* shabbat_detail
```

---

## 1. `employee`

The caregiving worker. Unique GUID is the external identifier used in URLs.

| Column            | Type           | Notes                                  |
|-------------------|----------------|----------------------------------------|
| `id`              | UUID PK        | `gen_random_uuid()`. The public GUID.  |
| `first_name`      | TEXT NOT NULL  |                                        |
| `last_name`       | TEXT NOT NULL  |                                        |
| `work_start_date` | DATE NOT NULL  | Employment start date.                 |
| `is_active`       | BOOLEAN        | Default `true`. Soft-stop flag.        |
| `created_at`      | TIMESTAMPTZ    |                                        |
| `updated_at`      | TIMESTAMPTZ    |                                        |

## 2. `bank_account`

Separate table, as required. An employee may have several accounts (decision D26). Rows are
added; the employee-detail screen does not update or delete them.

| Column                | Type          | Notes                               |
|-----------------------|---------------|-------------------------------------|
| `id`                  | UUID PK       |                                     |
| `employee_id`         | UUID FK → employee | Indexed. One employee, many accounts. |
| `bank_name`           | TEXT          |                                     |
| `bank_code`           | TEXT          | Israeli bank code (optional).       |
| `branch_number`       | TEXT          |                                     |
| `account_number`      | TEXT          |                                     |
| `account_holder_name` | TEXT          | May differ from the employee name.  |
| `created_at` / `updated_at` | TIMESTAMPTZ |                                |

---

## 3. `employment_term`  (the dynamic component rows)

The heart of the model: one row **per salary component per employee**, created
automatically from defaults when the employee is registered (see
[Employment terms](03-employment-terms.md)). Fully editable per employee afterwards.

| Column                | Type                     | Notes |
|-----------------------|--------------------------|-------|
| `id`                  | UUID PK                  | |
| `employee_id`         | UUID FK → employee       | |
| `component_key`       | TEXT NOT NULL            | Stable machine key. Seeded keys: `base_salary`, `shabbat`, `pocket_money`, `food`, `national_insurance`, `health_insurance`, `severance`. A term added later gets a unique key derived from its name and does not reuse those keys (D28). |
| `name`                | TEXT NOT NULL            | Human label (display). |
| `category`            | `component_category`     | `earning` / `deduction` / `employer_cost` / `provision`. |
| `frequency`           | `component_frequency`    | `monthly` / `weekly` / `per_unit`. `per_unit` = per Shabbat. |
| `amount_type`         | `amount_type`            | `fixed_ils` / `percent` / `per_unit`. |
| `amount`              | NUMERIC(12,2) NOT NULL   | For `fixed_ils`/`per_unit`: the ILS value. For `percent`: the **rate** (e.g. `3.60` = 3.6%). |
| `base_component_key`  | TEXT NULL                | **Only for `percent`.** The component the percentage is applied to (e.g. `base_salary`). See note below. |
| `payee`               | `payee_type`             | `employee` / `national_insurance` / `insurance_company` / `severance_fund`. |
| `employee_share_rate` | NUMERIC(5,4) NULL        | Fraction the employee pays via deduction (e.g. `0.5` for insurance). `NULL`/`0` = none. |
| `is_advance`          | BOOLEAN NOT NULL DEFAULT false | Pocket money and food only (D35). `true` means the weekly amount is an advance on salary. Other components stay `false`. |
| `min_units`           | INTEGER NULL             | Contractual minimum billable units (e.g. minimum Shabbatot). |
| `is_active`           | BOOLEAN                  | Inactive components are skipped on new sheets. |
| `sort_order`          | INTEGER                  | Display order. |
| `created_at` / `updated_at` | TIMESTAMPTZ        | |

> **Where the percentage is derived from (`base_component_key`)**
> A percentage component is a percentage *of another component's resolved amount*, not of a
> fixed literal. Example — **National Insurance**:
> `amount_type = percent`, `amount = 3.60`, `payee = national_insurance`.
> At calculation time National Insurance ignores `base_component_key` and uses
> `3.60% ×` the sum of every other resolved component (decision D32). Existing rows may still
> store `base_component_key = base_salary`; that value is not updated.
> Severance uses the base-component shape (`amount = 8.33`, `base_component_key = base_salary`):
> `8.33% × 6,500 = 541.45 ILS` on a full default month (decision D29).
> This makes both amounts track any change to the base salary automatically.
> `base_component_key` references another `employment_term` row **of the same employee**
> (resolved by `(employee_id, component_key)`). It must be `NULL` unless `amount_type = percent`.

### Enumerations

```
component_category : earning | deduction | employer_cost | provision
component_frequency: monthly | weekly  | per_unit
amount_type        : fixed_ils | percent | per_unit
payee_type         : employee | national_insurance | insurance_company | severance_fund
payment_method     : bank_transfer | check | cash
sheet_status       : open | pending_approval | closed
line_payment_status: unpaid | paid
```

## 4. `term_payment_method`  (allowed methods per component)

Which payment methods are permitted for a given component. Modeled as its own table (as the
spec suggested) so each component can allow a different set.

| Column            | Type                 | Notes                              |
|-------------------|----------------------|------------------------------------|
| `id`              | UUID PK              |                                    |
| `employment_term_id` | UUID FK → employment_term |                            |
| `method`          | `payment_method`     | `bank_transfer` / `check` / `cash` |
| `is_default`      | BOOLEAN              | The pre-selected method on a sheet. Exactly one per component. |

Unique: `(employment_term_id, method)`.

> Defaults per component are listed in [Employment terms](03-employment-terms.md). Example:
> base salary allows `bank_transfer, check`; Shabbat/pocket/food/insurance allow all three;
> National Insurance and severance are paid only one way. Severance is a transfer to the fund
> only (decision D16).

---

## 5. `payment_sheet`  (monthly, per employee)

| Column          | Type              | Notes                                            |
|-----------------|-------------------|--------------------------------------------------|
| `id`            | UUID PK           |                                                  |
| `employee_id`   | UUID FK → employee|                                                  |
| `period_year`   | INTEGER NOT NULL  | e.g. 2026.                                       |
| `period_month`  | INTEGER NOT NULL  | 1–12. The month the sheet covers.                |
| `status`        | `sheet_status`    | `open` → `pending_approval` → `closed`.          |
| `obligated_days`| NUMERIC(5,2) NOT NULL | Days the employee is obligated to work in this month. Fractional values are valid. Default is the calendar overlap with `work_start_date`. See decision D13. |
| `closed_at`     | TIMESTAMPTZ NULL  | Set when closed. Never cleared.                  |
| `created_at` / `updated_at` | TIMESTAMPTZ |                                           |

`0 ≤ obligated_days ≤ days_in_month` (the month length is derived from `period_year` / `period_month`; the upper bound is enforced in the service). Check: `obligated_days >= 0`.

Unique: `(employee_id, period_year, period_month)` — one sheet per employee per month.

## 5b. `weekly_demand`  (one row per weekly payment demand)

Pocket money and food share these rows (decision D10). One row per anchor weekday in the
month on or after `work_start_date`. The operator does not select them; generation is
deterministic. Both weekly lines set `units` to the row count.

| Column             | Type                         | Notes                                      |
|--------------------|------------------------------|--------------------------------------------|
| `id`               | UUID PK                      |                                            |
| `payment_sheet_id` | UUID FK → payment_sheet      |                                            |
| `demand_date`      | DATE NOT NULL                | A date in the period on the anchor weekday.|
| `created_at` / `updated_at` | TIMESTAMPTZ         |                                            |

Unique: `(payment_sheet_id, demand_date)`.

## 6. `payment_sheet_line` (component rows and independently payable demand children)

The calculated, immutable amount for each component, plus the payment tracking.

| Column              | Type                   | Notes |
|---------------------|------------------------|-------|
| `id`                | UUID PK                | |
| `payment_sheet_id`  | UUID FK → payment_sheet| |
| `component_key`     | TEXT NOT NULL          | Snapshot of the component key. |
| `name`              | TEXT NOT NULL          | Snapshot of the display name. |
| `payee`             | `payee_type`           | Snapshot (for totals grouping). |
| `is_summary`        | BOOLEAN NOT NULL DEFAULT false | Shabbat, pocket-money and food component summaries are not payable (D20). |
| `is_advance`        | BOOLEAN NOT NULL DEFAULT false | Snapshot of the employment term's advance flag when the sheet is created (D35). Not edited on the sheet. |
| `parent_line_id`    | UUID FK → payment_sheet_line NULL | Summary owning this payable child; null for component roots. Indexed. |
| `demand_date`       | DATE NULL | Weekly anchor or selected Saturday; null for component roots and for a legacy minimum adjustment. |
| `demand_kind`       | TEXT NULL | `weekly`, `shabbat`, `minimum`; null for component roots. `minimum` is retained only on older closed sheets. |
| `unit_rate`         | NUMERIC(12,2) NULL | Snapshotted unit rate, including for Shabbat periods with no eligible Saturday. |
| `units`             | NUMERIC(8,2) NULL      | Quantity billed. Shabbat units are the selected count. Weekly lines equal the `weekly_demand` count. |
| `minimum_units`     | NUMERIC(8,2) NULL      | Shabbat only: the prorated required floor (`round2(min_units × factor)`). Snapshotted for the shortfall note (D27). It is not added to the charge. |
| `calculated_amount` | NUMERIC(12,2) NOT NULL | **Computed once, immutable.** |
| `employee_deduction`| NUMERIC(12,2)          | Amount deducted from the employee for this line (e.g. half of insurance). |
| `payment_method`    | `payment_method` NULL  | Chosen method (defaults from component). |
| `payment_status`    | `line_payment_status`  | `unpaid` / `paid`. |
| `reference`         | TEXT NULL              | Asmachta; **required** when method is `bank_transfer` or `check` and status is `paid`. |
| `cash_payment_date` | DATE NULL              | **Only for `cash`.** Date the cash was handed over. |
| `cash_reference`    | TEXT NULL              | Optional free-text reference for cash. |
| `paid_at`           | TIMESTAMPTZ NULL       | When marked paid. |
| `created_at` / `updated_at` | TIMESTAMPTZ    | |

> **Snapshots:** `component_key`, `name`, `payee`, `calculated_amount`, and (for Shabbat)
> `minimum_units` are copied onto the line at creation so a later change to `employment_term`
> never alters a historical sheet. `obligated_days` is snapshotted on the sheet for the same
> reason.

Demand children share their parent's sheet, component key, name and payee. Their amounts sum
to the summary amount; their employee deduction is zero (the component root holds any
deduction). Summary payment fields are retained for legacy audit/backward migration but are
not editable; their API status is derived from children. Only payable rows participate in
payment validation. Closed legacy sheets retain their original non-summary component rows.

## 7. `shabbat_detail`  (Shabbat selection within a sheet)

The operator picks which specific Shabbatot in the month are billable. One row per Saturday
in the period **on or after** `work_start_date`. `is_selected` is the selection; billed
`units` are the selected count (decision D27). `minimum_units` remains the prorated floor
used only for the note.

| Column               | Type          | Notes                                  |
|----------------------|---------------|----------------------------------------|
| `id`                 | UUID PK       |                                        |
| `payment_sheet_line_id` | UUID FK → payment_sheet_line (the Shabbat line) |             |
| `shabbat_date`       | DATE NOT NULL | A Saturday in the period on or after `work_start_date`. |
| `is_selected`        | BOOLEAN       | Whether this Shabbat is billed.        |
| `rate`               | NUMERIC(12,2) | Snapshot of the Shabbat rate (e.g. 440).|

While the sheet is `open`, `calculated_amount` is recomputed from the selected Saturdays
(see [Payment sheet](05-payment-sheet.md)). It freezes once the sheet leaves
`open`.

---

## Integrity & rules enforced at the data layer

- `base_component_key IS NULL` unless `amount_type = 'percent'` (CHECK constraint).
- `obligated_days >= 0` on `payment_sheet`. The upper bound (`≤ days_in_month`) is enforced in the service.
- Unique sheet per `(employee_id, period_year, period_month)`.
- Unique `(payment_sheet_id, demand_date)` on `weekly_demand`.
- Exactly one `is_default = true` per `employment_term` in `term_payment_method`.
- Closed sheets: lines are immutable (enforced in the service + guarded by `status`).
- `cash_payment_date` / `cash_reference` only meaningful when `payment_method = 'cash'`;
  `reference` required for `bank_transfer`/`check` when `paid` (enforced in validation service,
  see [Payment sheet](05-payment-sheet.md)).

## Indices

- `employee (last_name, first_name)` for the list screen.
- `payment_sheet (employee_id, period_year, period_month)` unique.
- `weekly_demand (payment_sheet_id, demand_date)` unique.
- `payment_sheet_line (payment_sheet_id)`.
- `payment_sheet (status)` for finding open/overdue sheets.
- `bank_account (employee_id)` for listing an employee's accounts.
