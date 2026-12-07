# 05 — Payment sheet: calculation, lifecycle, validation

The payment sheet is the monthly payroll document for one employee. This doc defines exactly
how amounts are calculated, how the sheet moves through its lifecycle, what blocks closing,
and when the overdue warning appears.

---

## 1. Creation & "calculate once"

When the operator opens the **monthly payment** for a period (via "Manage monthly payment"):

1. If a sheet already exists for `(employee, year, month)`, open it.
2. Otherwise create a `payment_sheet` (`status = open`) and generate one
   `payment_sheet_line` per **active** employment-term component.
3. Each line's `calculated_amount` is computed **once** from the employment terms and the
   period, and is **not editable by the operator** — there is no field to type an amount.

> **"Calculate once, immutable" vs. Shabbat selection.**
> Most lines are fully fixed at creation. Two operator inputs can still change amounts while
> the sheet is `open`, and the system does the arithmetic:
>
> - **Obligated days** (decision D13). Default is the calendar overlap with employment. The
>   operator may replace it with a non-negative number up to the length of the month, including
>   a fraction. Monthly amounts and the snapshotted Shabbat minimum are recomputed from it.
> - **Shabbat selection.** The operator marks which eligible Shabbatot are billable. The Shabbat
>   line is recomputed from that selection only. A shortfall under the prorated minimum is a
>   note, not an extra charge (decision D27). The operator never types the amount.
>
> Once the sheet leaves `open`, obligated days, the Shabbat selection, weekly demands, and all
> amounts freeze.

A month that ends before `work_start_date` is not a valid sheet (`409`).

### Period helpers

- `days_in_month` — calendar length of the sheet month (28–31).
- `obligated_days` — days the employee is obligated to work in this sheet. `NUMERIC`, so a
  fraction is valid (`12.50`). Default: the number of calendar days in the month **on or after**
  `work_start_date`, counting both ends (20–31 Jan = 12). A later full month defaults to
  `days_in_month`. Stored on the sheet. While `open`, an edit must satisfy
  `0 ≤ obligated_days ≤ days_in_month`.
- `factor` — `obligated_days / days_in_month`. Full-month employment is exactly 1.
- `weekly_demand_dates` — every date in the month that is **on or after** `work_start_date`
  and falls on the **weekday of `work_start_date`**. Each date is one demand (decision D10).
  20 Jan 2026 is a Tuesday, so January demands are 20 Jan and 27 Jan (2), and a later month
  counts every Tuesday in that month (often 4, sometimes 5). Not scaled by `factor`.
- `shabbatot_in_period` — the Saturdays in the month **on or after** `work_start_date`. Only
  these rows are seeded on `shabbat_detail`.

Money and the Shabbat required-units figure use **round half-up to 2 decimals**.

## 2. Per-component calculation rules

Let `resolved(key)` be the resolved ILS amount of another component for the same employee.

Let `factor = obligated_days / days_in_month`. Let `round2` be round half-up to 2 decimals.

| Component            | Formula                                                        | Payee              |
|----------------------|----------------------------------------------------------------|--------------------|
| `base_salary`        | `round2(amount × factor)`                                      | employee           |
| `shabbat`            | `selected eligible Shabbatot × rate`. `required = round2(min_units × factor)` is snapshotted and, when `selected < required`, shown as a note. It is not billed (D27). | employee |
| `pocket_money`       | `weekly_amount × count(weekly_demand_dates)`                   | employee           |
| `food`               | `weekly_amount × count(weekly_demand_dates)`                   | employee           |
| `national_insurance` | `round2(rate% × sum of every other resolved component)` (D32). The stored `base_component_key` is not used. | national_insurance |
| `health_insurance`   | `round2(amount × factor)` to the payee; `round2(that × employee_share_rate)` recorded as the employee deduction | insurance_company |
| `severance`          | `round2(rate% × resolved(base_salary))` — percent of the **already rounded** prorated base | severance_fund |

Notes:

- **National Insurance** is **3.6% of the total** of every other component's already-rounded
  amount for the period (decision D32): base salary, Shabbat, pocket money, food, insurance,
  severance, and any other term. It is not a percent of base salary alone, and it does not
  include itself. Pocket money or food marked as an advance on salary is left out, because
  that money is already part of the wage (D35). It is paid by the
  employer directly to National Insurance — it is **not** deducted from the employee.
- **Insurance** full prorated amount is owed to the insurance company; the employee's share of
  **that prorated amount** is an **internal deduction** (it reduces the net paid to the
  employee, it does not create a separate payment). The share is the term's
  `employee_share_rate`, which the operator can edit (D33).
- **Severance** is **8.33% of the base salary** (`base_component_key`, decision D29). On a
  partial month that base is the prorated, rounded base salary. It is only a transfer to the
  fund: `bank_transfer` to `severance_fund` (D16). It is not deducted from the employee.
- **Weekly demands** are date rows, not a second proration. Pocket money and food share one
  demand list. `units` on each of those lines equals the number of rows.
- **Terms added from the employee editor** (decision D28) use the same generic rules: a
  monthly fixed amount is `round2(amount × factor)`, a weekly fixed amount is
  `round2(amount × weekly demand count)` as one payable line, and a percent is
  `round2(rate% × resolved(base_component_key))`. They are not Shabbat lines and they are
  not split into dated demands. An employee share, when set, is
  `round2(calculated_amount × employee_share_rate)`.
- **Shabbat is charged per selected Saturday.** The default minimum is 3 (D14), so on a
  partial month `3 × 12/31` rounds to `1.16` and is stored on `minimum_units`. `units` on the
  line is the selected count. When that count is below `minimum_units`, the sheet shows a
  note and does not add a payment for the shortfall (D27).

### Shabbat minimum note

When the number of selected Shabbatot is below the snapshotted `minimum_units`, the sheet
payload and Screen 3 show a plain-language note (decision D27). The sentence states the
selected count, the contractual minimum, the obligated days, the days in the month, and the
prorated required units, and says the shortfall is not charged. Example (ASCII punctuation,
as the UI will show it):

```
1 Shabbat was selected. The contract minimum is 3, prorated to 1.16 because this period covers 12.00 of 31 days. The shortfall is not charged.
```

When the selection already meets the required units, no note is required. The obligated-days
figure is still shown on the sheet so the prorated salary is readable. A closed sheet that
still has a historical minimum-adjustment row keeps that charge and does not show this note.

## 3. Payee totals

The totals panel groups line amounts by `payee`:

- **Employee** = sum of employee-payee lines − sum of employee deductions
  (e.g. base + shabbat + pocket + food − insurance_employee_share). Pocket money or food
  marked as an advance is left out of this sum. A week of that advance counts as paid only
  after it is marked paid, and only then reduces what remains (D35). An unpaid advance week
  does not block closing.
- **National Insurance** = national_insurance lines (e.g. 234).
- **Insurance company** = insurance lines (e.g. 280). The full amount, including the part
  deducted from the employee.
- **Severance account** = severance lines (e.g. 541.45), paid only by transfer to the fund (D16, D29).

Each payee shows **to pay / paid / remaining** based on the lines' `payment_status`. A final
**Total** row sums those payee rows. Method subrows and the deduction adjustment are already
inside the employee row, so they are not added again.

The employee lines themselves keep their full `calculated_amount` and are marked paid at that
full amount. The deduction reduces only the employee total (decision D17). In the full-month
example the four employee lines sum to 9,460 and the employee total is 9,320. Both numbers are
shown as-is.

### Payment-method breakdown (D21)

Under each payee, group payable rows by the method actually selected on them. Each subrow
shows gross **to pay / paid / remaining** for that method. Split-component summaries do not
count as payments; their dated/adjustment demands count separately. Only methods present
on payable rows are listed, including a `Not selected` group for a null method. Ordinary and
closed legacy component rows participate directly. This works for every payee, even when
there is just one selected method.

For example, two pocket-money demands of 100, one paid in cash and one unpaid by bank
transfer, contribute `100 / 100 / 0` to cash and `100 / 0 / 100` to bank transfer. Other
components with the same payee and selected method join that same method subtotal. Changing
a method, marking paid or undoing payment recomputes the breakdown from current payment data.

To preserve D17, employee deductions are not distributed across payment methods. Display a
separate **Employee deductions** adjustment row, with the negative deduction in `to pay` and
`remaining` and zero in `paid`. Method subtotals plus that adjustment reconcile to the parent
employee total. Other payees have no deduction adjustment. No new payment or stored amount
is created; all breakdown amounts are derived with Decimal arithmetic.

## 4. Payment recording (per line)

### Independently payable units (D20)

Pocket money and food each retain a component summary, with one payable child line per stored
weekly anchor date. For two anchors there are two pocket-money payments and two food payments,
each at its snapshotted weekly rate. Shabbat retains its calculation/selector summary and has
one payable child per selected Saturday at the stored rate. A shortfall under the prorated
minimum does not add a payment row (D27). For example, one selected Saturday at 440 produces
only a 440.00 dated demand, even when the prorated minimum is 1.07. Zero selected Saturdays
produces no Shabbat payment. Closed sheets may still contain an older `minimum` adjustment.

Each payable demand has its own method, paid flag, reference, cash date/reference and timestamp,
and participates individually in bulk pay and close validation. Summary rows have no payment
controls and do not block closing. Amounts owed and employee deductions use root component
rows once; paid totals use the children of summaries (ordinary monthly lines remain payable).
Thus paying one week changes only that week's status and paid amount. The summary status is
derived from its children. A zero-amount summary with no demands requires no payment.

Shabbat/obligated-day recalculation preserves the IDs and payment metadata of unchanged
demands. Removing or resizing a paid demand is rejected with `409 paid_amount_locked`; the
operator must undo the payment first. Resizing a paid ordinary monthly line is rejected too.
Weekly amounts and dates never change when obligated days or current weekly terms change.
No operator can type a demand amount. Calculations freeze on submission as before.

The schema migration splits existing open and pending-approval components from their stored
amounts, selections and weekly dates, without using current employment terms or changing
totals. Previously paid aggregate payments pass their payment evidence to every child because
they covered the full component. Closed legacy sheets keep the original aggregate tracking.
Downgrade refuses to discard independently recorded payment details that cannot be combined.

- **Payment method** defaults to the component default; the operator may switch to any
  allowed method.
- **Mark as paid** sets `payment_status = paid` and `paid_at`, and stores the reference or
  cash date/reference typed on that row in the same action. The sheet does not save that
  evidence on its own.
- Reference rules:
  - `bank_transfer` or `check` → **`reference` (asmachta) is required** to mark paid.
  - `cash` → **`cash_payment_date` is required**, `cash_reference` is **optional**.
- **Bulk close:** the operator may select several lines and mark them paid in one action.
  Lines that fail their reference/date requirement are rejected individually and reported;
  the rest succeed.

### Group payment recording (D22)

The totals panel's **Pay now** action targets exactly one `(payee, selected payment method)`
group in this monthly sheet. Its inline row requests a shared reference, and a date only
for cash. On confirmation the server marks all matching unpaid payable demands paid in one
transaction. Transfer/check demands receive the reference; cash demands receive the cash
reference and date. No amounts, methods, selections or lifecycle status change. Summary
rows and employee deductions are not payment targets.

Already-paid demands retain every payment field and timestamp, including when another
payment completed after the screen loaded. Other payees and methods are excluded even if
they share a component or the same bank-transfer method. Missing/invalid scope or evidence
changes nothing. Cash requires a date for this group payment. Retrying after success updates
zero demands. All sheet mutations hold the sheet row lock until commit, preserving preceding
individual payments and closed-sheet immutability. Original bulk-pay selections also leave
already-paid timestamps unchanged. No database schema change is needed.

### Report snapshots (D23)

Two printable projections are available for any sheet status, with the browser print dialog
used to save PDF. The employee projection includes salary/demand payment statuses, paid
references, National Insurance, insurance and deductions, but excludes severance rows/payees
and their totals. The internal projection includes all components, payment evidence and
calculation/validation details. Below the payee totals, both projections show how the employee is paid (D42). Cash and
check each show the amount required, the amount paid, and the remainder when it is not zero.
Each bank transfer already marked paid is listed with its reference and amount. The last line
is what is still left to pay the employee by bank transfer, after the deduction, and not less
than zero. A transfer already made is not added again. The internal projection also lists
what is still left to pay each other payee by bank transfer. Cash and check stay in the totals table. Summary totals do not add to their child demand amounts;
partially paid components display that status. Reports use stored sheet amounts and never
mutate payments or rerun salary calculation. See [Screens](04-screens.md#printable-reports-d23)
and [API](07-api.md#printable-payment-reports).

## 5. Lifecycle

```
        submit for approval            close
 open ───────────────────────▶ pending_approval ───────────────▶ closed
   ▲                                                                 │
   └──────────────── (no path back — closed is final) ◀─────────────┘
```

| State              | Meaning                                              | Editable? |
|--------------------|------------------------------------------------------|-----------|
| `open`             | Being worked on. Shabbat selection & payment entry.  | Yes        |
| `pending_approval` | Submitted; awaiting final approval to close.         | Limited (payment entry/fixes; amounts frozen) |
| `closed`           | Final, immutable record.                             | No         |

Rules:

- A sheet **cannot be closed** while it has **validation errors** (see §6).
- A **closed sheet can never be reopened** — this is final and enforced in the service layer.
- Amounts freeze when leaving `open`; only payment-tracking fields may change in
  `pending_approval` (and nothing changes once `closed`).
- An **open sheet can be deleted** (decision D30). Deletion removes the sheet, its lines,
  Shabbat rows, and weekly demands. Recorded payments on that open sheet are removed with
  it. The employee and employment terms stay, and the same month can be created again.
  `pending_approval` and `closed` sheets cannot be deleted (`409`).

## 6. Close-gate validation

Closing is blocked (and the validation banner lists each problem) if **any** line is invalid:

For split components, "line" here means each payable child demand, not its summary.

- A line is **not marked paid**.
- A `bank_transfer` / `check` line is paid but has **no `reference`**.
- A `cash` line is paid but has **no `cash_payment_date`**.

> This is the "validation problem" the spec mentions: *no asmachta, or not marked as paid*.
> The sheet stays in `pending_approval` until all lines pass, then it can be closed.

## 7. Overdue red warning

A **red warning** flags payment sheets in `open` or `pending_approval` that are past their
expected window (decision D12). Closed sheets never warn. Let `period` be the month the sheet
covers and `today` be the current date.

**No warning when** the `open` or `pending_approval` sheet's `period` is:

- the **current month**, or
- the **next month**, or
- the **previous month** and today is **before the 10th** of the current month.

**Red warning when** the `open` or `pending_approval` sheet's `period` is:

- the **previous month** and today is **on or after the 10th**, or
- **older than the previous month** (two or more months behind).

| Sheet period vs. today | Before the 10th | On or after the 10th |
|------------------------|:---------------:|:--------------------:|
| Current month or next  | OK              | OK                   |
| Previous month         | OK              | 🔴 Overdue           |
| Two+ months old        | 🔴 Overdue      | 🔴 Overdue           |

Worked date (decision D15): a December 2026 sheet does not warn on 1–9 Jan 2027. It warns on
10 Jan 2027 and every later day. A November 2026 sheet already warns on 9 Jan 2027, because it
is two months behind.

The warning appears both on the employee's payment history (Screen 2) and as a banner on the
payment sheet (Screen 3). Closed sheets never warn.

> Decision D15 locks the 10th as inclusive: the warning starts on the 10th of the following
> month. Decision D12 applies the same table to `pending_approval`.

## 8. Worked examples (defaults)

### 8a. Full month

Employment covers every day of the month, the month has 4 anchor weekdays and 4 Shabbatot, and
all 4 Shabbatot are selected. `factor = 1`, so the required minimum is 3 (D14). Four selected
Shabbatot meet it, so there is no note and the bill is `4 × 440`.

| Component          | Calc                     | Amount | Payee              |
|--------------------|--------------------------|-------:|--------------------|
| Base salary        | 6,500 × 1                |  6,500 | employee           |
| Shabbat            | 4 × 440                  |  1,760 | employee           |
| Pocket money       | 4 demands × 100          |    400 | employee           |
| Food               | 4 demands × 200          |    800 | employee           |
| National Insurance | 3.6% × (6,500 + 1,760 + 400 + 800 + 280 + 541.45) | 370.13 | national_insurance |
| Insurance          | 280 (−140 from employee) |    280 | insurance_company  |
| Severance          | 8.33% × 6,500            | 541.45 | severance_fund     |

**Payee totals:**

- Employee: `6,500 + 1,760 + 400 + 800 − 140 = 9,320`
- National Insurance: `370.13`
- Insurance company: `280`
- Severance account: `541.45`

### 8b. Partial first month (start Tuesday 20 Jan 2026)

January 2026 has 31 days. The worker starts on 20 Jan, so the default `obligated_days` is 12
and `factor = 12/31`. Anchor weekday is Tuesday: demands on 20 Jan and 27 Jan (2). Eligible
Shabbatot are 24 Jan and 31 Jan (2); both selected, so the prorated minimum (`1.16`) is met.
No Shabbat note.

| Component          | Calc                                      | Amount | Payee              |
|--------------------|-------------------------------------------|-------:|--------------------|
| Base salary        | round2(6,500 × 12/31)                     | 2,516.13 | employee         |
| Shabbat            | 2 × 440                               | 880.00 | employee           |
| Pocket money       | 2 × 100                                   | 200.00 | employee           |
| Food               | 2 × 200                                   | 400.00 | employee           |
| National Insurance | round2(3.6% × (2,516.13 + 880 + 200 + 400 + 108.39 + 209.59)) | 155.31 | national_insurance |
| Insurance          | round2(280 × 12/31) = 108.39; deduction round2(108.39 × 0.5) = 54.20 | 108.39 | insurance_company |
| Severance          | round2(8.33% × 2,516.13)                  | 209.59 | severance_fund     |

**Payee totals:**

- Employee: `2,516.13 + 880.00 + 200.00 + 400.00 − 54.20 = 3,941.93`
- National Insurance: `155.31`
- Insurance company: `108.39`
- Severance account: `209.59`

If only 1 of those Shabbatot is selected, the charge is `1 × 440 = 440.00` (880.00 becomes
440.00) and the minimum note from the Shabbat section is required. The employee total is then
`2,516.13 + 440.00 + 200.00 + 400.00 − 54.20 = 3,501.93`.
