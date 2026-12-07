# 07 — REST API

Flask REST API. JSON in/out. No authentication in the current milestone. Base path `/api`.
All IDs are UUIDs; money is returned as decimal strings.

Conventions:

- `200` OK, `201` Created, `204` No Content, `400` validation error, `404` not found,
  `409` conflict (e.g. illegal state transition), `422` close-gate validation failure.
- Error body: `{ "error": { "code", "message", "details" } }`.
- Every response includes a server-generated `X-Request-ID` header for correlating requests
  with backend logs. Request/response bodies are unchanged.

---

## Employees

| Method & path                 | Purpose                                            |
|-------------------------------|----------------------------------------------------|
| `GET /api/employees`          | List employees (for Screen 1).                     |
| `POST /api/employees`         | Create employee + bank account; **auto-seeds employment terms**. Returns the new GUID. |
| `GET /api/employees/:id`      | Employee detail: personal, bank accounts, terms, history (Screen 2). |
| `PATCH /api/employees/:id`    | Update personal details / active flag.             |
| `GET /api/employees/:id/bank-account` | List bank accounts. `bank_accounts` is every row, oldest first. `bank_account` is the oldest row, or null. |
| `POST /api/employees/:id/bank-accounts` | Add one bank account. Does not update or delete existing rows. `400` when every field is blank. |
| `PUT /api/employees/:id/bank-account` | Create the first account, or replace the oldest one. Not used by Screen 2. |

`POST /api/employees` body:

```json
{
  "first_name": "…",
  "last_name": "…",
  "work_start_date": "2026-01-01",
  "bank_account": {
    "bank_name": "…", "bank_code": "…", "branch_number": "…",
    "account_number": "…", "account_holder_name": "…"
  }
}
```

`GET /api/employees/:id` includes `bank_accounts` (every row, oldest first) and `bank_account`
(the oldest row, or null). `POST /api/employees` still accepts one optional `bank_account`
and inserts it when any field is set.

`POST /api/employees/:id/bank-accounts` body is the same five fields. `201` returns
`{ "bank_account": { "id", "bank_name", "bank_code", "branch_number", "account_number", "account_holder_name" } }`.
Blank strings are stored as null. A body with no non-blank field is `400`.

## Employment terms

| Method & path                                   | Purpose                               |
|-------------------------------------------------|---------------------------------------|
| `GET /api/employees/:id/terms`                  | List the employee's components.       |
| `POST /api/employees/:id/terms`                 | Add one component for this employee (affects future sheets). `201` returns the term. |
| `PATCH /api/employees/:id/terms/:termId`        | Edit a component (affects future sheets). |
| `GET /api/employees/:id/terms/:termId/methods`  | Allowed payment methods for a component. |
| `PUT /api/employees/:id/terms/:termId/methods`  | Update allowed methods / default.     |

Catalog terms are auto-created on employee creation. `POST` adds one more (decision D28).
`400` when the body is incomplete, the shape is `per_unit`, a percent term has no active
base on this employee, or no payment method is selected.

`POST /api/employees/:id/terms` body:

```json
{
  "name": "Travel",
  "category": "earning",
  "frequency": "monthly",
  "amount_type": "fixed_ils",
  "amount": "310.00",
  "payee": "employee",
  "employee_share_rate": "0.25",
  "methods": ["bank_transfer", "cash"],
  "default_method": "cash"
}
```

`frequency` is `monthly` or `weekly`. `amount_type` is `fixed_ils` or `percent`. A percent
term is monthly and includes `base_component_key`. A weekly term is `fixed_ils` and is one
payable line (`amount × weekly demand count`), not a dated demand split. `employee_share_rate`
is an optional fraction from 0 to 1. The server assigns `component_key` and `sort_order`.

`PATCH` accepts `employee_share_rate` as that same fraction. `null`, `""`, or `0` clears it.
A value outside 0 to 1 is `400`. The employee screen edits this field for insurance
(decision D33). The new rate applies to sheets created afterward.

`PATCH` accepts `min_units` for the `shabbat` term only: a whole number of 0 or more. Any
other component, a fraction, or a negative number is `400`. The new minimum applies to sheets
created afterward.

`PATCH` also accepts `is_advance` (`true` or `false`) for `pocket_money` and `food` only.
Any other component returns `400`. The choice is an addition to salary or an advance on
salary (decision D35). It is edited on the employment term, not on a payment sheet. A sheet
copies the value onto its lines when it is created.

## Payment sheets

| Method & path                                                  | Purpose                                  |
|----------------------------------------------------------------|------------------------------------------|
| `GET /api/employees/:id/sheets`                                | List the employee's sheets (history).    |
| `POST /api/employees/:id/sheets`                               | Create (or return existing) sheet for `{year, month}`; computes lines once. |
| `GET /api/employees/:id/sheets/:sheetId`                       | Full sheet: lines, Shabbat details, weekly demands, obligated days, payee totals, validation, overdue flag. |
| `GET /api/employees/:id/sheets/:sheetId/reports/:audience`     | Printable HTML report for `employee`, `internal` or `payslip`, suitable for browser Print / Save as PDF. Read-only, using current stored payment statuses. |
| `PATCH /api/employees/:id/sheets/:sheetId`                     | Set `obligated_days` while `open`. Recomputes prorated monthly amounts and the Shabbat minimum. `409` if the sheet is not `open`. `400` if the value is outside `0 .. days_in_month`. |
| `PATCH /api/employees/:id/sheets/:sheetId/lines/:lineId`       | Set payment method / mark paid / reference / cash date for a line. |
| `POST /api/employees/:id/sheets/:sheetId/lines:bulk-pay`       | Mark several lines paid at once. Returns per-line success/failure. |
| `POST /api/employees/:id/sheets/:sheetId/lines:pay-group`      | Mark unpaid demands in one payee + selected-method group paid with a shared reference. Previously paid demands and other groups are untouched. |
| `PUT  /api/employees/:id/sheets/:sheetId/shabbat`              | Update Shabbat selection; recomputes the Shabbat line (only while `open`). |
| `POST /api/employees/:id/sheets/:sheetId/submit`              | `open → pending_approval`.               |
| `POST /api/employees/:id/sheets/:sheetId/close`               | `pending_approval → closed`. `422` with the list of blockers if validation fails. |
| `DELETE /api/employees/:id/sheets/:sheetId`                   | Delete the sheet, its lines, Shabbat rows, and weekly demands. Only while `open`. `204` with an empty body. `409` `invalid_transition` when the sheet is `pending_approval` or `closed`. The employee stays, and the same month can be created again. |

`POST /api/employees/:id/sheets` body:

```json
{ "year": 2026, "month": 12 }
```

`GET …/sheets/:sheetId` response (shape):

`lines` contains component summaries and payable rows. Each line adds `is_summary`
(boolean), `parent_line_id` (UUID or null), `demand_date` (ISO date or null),
`demand_kind` (`weekly`, `shabbat`, `minimum`, or null), and `unit_rate` (decimal or null).
Pocket money, food and Shabbat have a non-payable summary followed by independently payable
children, one per weekly anchor date or selected Saturday. A Shabbat selection below the
prorated minimum does not add a payment; `shabbat_billing.explanation` is the note (D27).
Child amounts sum exactly to the summary. Closed sheets may still contain an older
`minimum` adjustment row.
Other components remain single payable rows. Closed legacy sheets retain their original rows.
The existing line PATCH and bulk-pay endpoints target payable child IDs as well as ordinary
line IDs; summary IDs return `409` / per-item `summary_not_payable`. Validation blockers refer
to payable IDs. Payee totals count summaries once for amounts owed and children for payments.
Changing a selection or obligated days returns `409` (`paid_amount_locked`) if it would
remove or alter a paid demand; undo that payment first. Unchanged demand IDs and payment
metadata survive recalculation. Summary payment fields are read-only; its displayed status
is derived from its children (paid only when all demands are paid).

Paid payable rows are locked (D24). A PATCH to a paid row accepts only the exact Undo body
`{ "payment_status": "unpaid" }`; any other body, including Undo mixed with other fields,
returns `409 paid_line_locked` without changing data or `paid_at`. Undo keeps the existing
method/reference/cash fields, changes status to unpaid and clears `paid_at`. Further edits
require a separate PATCH after Undo. Closed sheets still reject Undo with `409`.

Each `payee_totals` item (in sheet detail, sheet lists and employee payment history) also
contains `by_method` and `deduction_adjustment`:

```json
{
  "payee": "employee", "to_pay": "200.00", "paid": "100.00", "remaining": "100.00",
  "deduction_adjustment": "0.00",
  "by_method": [
    { "payment_method": "bank_transfer", "to_pay": "100.00", "paid": "0.00", "remaining": "100.00" },
    { "payment_method": "cash", "to_pay": "100.00", "paid": "100.00", "remaining": "0.00" }
  ]
}
```

Only methods selected on payable rows appear, in order `bank_transfer`, `check`, `cash`, then
null (`Not selected`). Summary rows are excluded; dated demands count individually. Each
method reports gross `to_pay`, `paid`, and `remaining = to_pay - paid`, as decimal strings.
`deduction_adjustment` is the negative employee deduction for the employee payee and `0.00`
for other payees. Existing parent totals keep their D17 meaning: sum method `to_pay` plus
the adjustment equals parent `to_pay`; sum method `paid` equals parent `paid`; sum method
`remaining` plus the adjustment equals parent `remaining`. The adjustment is not a payment.
Empty payees have `by_method: []`. This breakdown is derived without schema changes.

```json
{
  "id": "…", "period": {"year": 2026, "month": 1}, "status": "open",
  "obligated_days": "12.00", "days_in_month": 31,
  "overdue": false,
  "lines": [
    {
      "id": "…", "component_key": "national_insurance", "name": "National Insurance",
      "payee": "national_insurance", "calculated_amount": "155.31",
      "employee_deduction": "0.00", "payment_method": "bank_transfer",
      "payment_status": "unpaid", "reference": null,
      "cash_payment_date": null, "cash_reference": null
    }
  ],
  "shabbat": [
    { "date": "2026-01-24", "is_selected": true, "rate": "440.00" }
  ],
  "shabbat_billing": {
    "selected_count": 1,
    "contract_minimum": 3,
    "required_units": "1.16",
    "billed_units": "1.00",
    "needs_explanation": true,
    "explanation": "1 Shabbat was selected. The contract minimum is 3, prorated to 1.16 because this period covers 12.00 of 31 days. The shortfall is not charged."
  },
  "weekly_demands": [
    { "date": "2026-01-20" },
    { "date": "2026-01-27" }
  ],
  "payee_totals": [
    { "payee": "employee", "to_pay": "3501.93", "paid": "0.00", "remaining": "3501.93" },
    { "payee": "national_insurance", "to_pay": "155.31", "paid": "0.00", "remaining": "155.31" }
  ],
  "validation": { "can_close": false, "blockers": [
    { "line_id": "…", "reason": "unpaid" }
  ] }
}
```

`PATCH …/sheets/:sheetId` body:

```json
{ "obligated_days": "12.50" }
```

`PATCH …/lines/:lineId` body (any subset):

```json
{ "payment_method": "cash", "payment_status": "paid",
  "cash_payment_date": "2026-12-03", "cash_reference": "envelope #12" }
```

`POST …/lines:pay-group` body:

```json
{ "payee": "employee", "payment_method": "bank_transfer", "reference": "TRANSFER-123" }
```

`payee` and `payment_method` are required enum values; null/unselected methods are rejected.
`reference` must be a non-blank string (trimmed). For a cash group, also supply the required
ISO `cash_payment_date` for this payment. Dates are not accepted for transfer/check groups.
The supplied reference is applied to matching unpaid transfer/check demands' `reference`, or
matching unpaid cash demands' `cash_reference` together with the cash date. Payment methods
and amounts stay unchanged. All fields on previously paid demands, including references and
`paid_at`, remain unchanged. Other payees/methods, summaries and deductions are never targets.

The server selects matching unpaid demands at execution time. The operation is atomic:
missing cash dates return `422 validation_failed` with `details.blockers` (line ID/reason
`missing_cash_date`) and change nothing. Malformed scope/reference/date returns `400`.
Closed sheets return `409`.
All sheet mutations serialize on the sheet row so a payment completed separately before this
operation acquires the lock is preserved. Repeating the request after success changes nothing.

Success: `200 { "updated_count": 2, "updated_line_ids": ["…", "…"] }`.
If every demand in the group is already paid, return zero and an empty list. Existing bulk-pay requests
also skip already-paid IDs without replacing their payment timestamps.

## Printable payment reports

`GET .../reports/employee` returns the employee's monthly payment report, including salary,
individual weekly/Shabbat demands, National Insurance, health insurance and the employee
insurance deduction. Exclude `component_key = severance` and any `severance_fund` payee from
both rows and totals on the server. Show each row's amount, payee, method and status, and
the reference/cash date for paid demands. Below the payee totals, include every stored bank
account and how the employee is paid (D42). Cash and check each show the amount required,
the amount paid, and the remainder when it is not zero. Each bank transfer already marked
paid is its own line, with its reference and amount. The last line is what is still left to
pay by bank transfer. Unpaid draft
references are not employee receipts.
Component totals show `Paid`, `Partially paid`, `Unpaid`, or `No payment due` derived from
their demands, without counting component totals as additional payments.

`GET .../reports/internal` includes what is still left to pay National Insurance, the
insurance company and the severance account by bank transfer (D42), all components/payees (including
severance), all payment
statuses, references including unpaid drafts, cash dates/references, payment timestamps,
calculation snapshots, Shabbat selections/minimum explanation, weekly dates, validation,
sheet identifiers/timestamps and the current employee bank account. The report uses stored
sheet amounts; current employment-term amounts do not recalculate historical payments.

Both endpoints, and `GET .../reports/payslip`, return `text/html; charset=utf-8` with print CSS,
no external assets, a Print / Save as PDF button, and English / Hebrew / Hindi links that
reload the same document with `lang`. The toolbar is hidden when printing. Employee name and period identify the
document. Responses use `Cache-Control: no-store` and `Referrer-Policy: no-referrer`. Unknown
audience or a sheet not belonging to the route's employee returns JSON `404`. Export is
available in every sheet status, does not mutate data or call an LLM, and needs no migration.

Optional query `lang` is `en`, `he`, or `hi`. Omitted or unknown `lang` is English. Hebrew
responses set `dir="rtl"`. The same three languages cover the `payslip` audience. That
document is titled "Like a payslip" (Hebrew "כמו תלוש", Hindi "पेस्लिप जैसा") and states that
it is not a statutory Israeli pay slip (D41). The path segment stays `payslip`. Seeded component names
are translated. A custom component name stays as stored.

## AI assistant

| Method & path                                              | Purpose                        |
|------------------------------------------------------------|--------------------------------|
| `POST /api/employees/:id/sheets/:sheetId/ai/chat`          | Ask the assistant about this sheet. |

Body / response: see [AI assistant](06-ai-assistant.md).

## Reference data

| Method & path            | Purpose                                                     |
|--------------------------|-------------------------------------------------------------|
| `GET /api/meta/enums`    | Enum values (payment methods, statuses, payees) for the UI. |
| `GET /api/meta/defaults` | The configured employment-term defaults (read-only). Includes `severance_percent` (`8.33`) and `severance_base` (`base_salary`). |
| `GET /api/meta/setup`    | Notices for optional features that still need a value in `.env`. `{"notices":[{"feature":"assistant","message":"..."}]}` when `OPENAI_API_KEY` is empty, otherwise `{"notices":[]}`. No secrets are returned. |
