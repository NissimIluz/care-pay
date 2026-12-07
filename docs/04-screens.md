# 04 — Screens

Three primary screens. All addressed by the employee **GUID**.

```
/employees                                  → Screen 1: Employees list + add
/employees/:employeeId                       → Screen 2: Employee detail
/employees/:employeeId/sheets/:sheetId        → Screen 3: Payment sheet
```

## Language

Every screen has three language buttons in the top bar: **English**, **עברית**, and **हिन्दी**.
The pressed button is the active language. The choice is saved in the browser. Hebrew lays the
screens out from right to left. Hindi and English stay left to right.

The same choice is sent on report links as `?lang=he` or `?lang=hi` (English omits it) and on
assistant questions as `locale`. Seeded component names (base salary, Shabbat, pocket money,
food, National Insurance, insurance, severance) are translated. A custom employment-term name
stays as the operator typed it. Dates stay in day.month.year form. Amounts stay in ILS.
Validation messages that come back from the API stay English.

The printable report and the like-a-payslip summary repeat those three buttons in the toolbar, beside
**Print / Save as PDF**. Choosing one reloads that document in the chosen language. The
toolbar, including the language buttons, is hidden when printing.

---

## Screen 1 — Employees management

**Route:** `/employees`

**Purpose:** list all employees and add a new one.

### Layout

- **Header:** title + "Add employee" button (opens the create form/modal).
- **Table:** one row per employee.
  - Columns: full name, work start date, (optional) status, link to detail.
  - Clicking a row navigates to `/employees/:employeeId`.
- **Empty state:** "No employees yet — add your first one."

### Add-employee form

Fields:

- First name *(required)*
- Last name *(required)*
- Work start date *(required, date picker)*
- **Bank account** (section, stored in a separate table):
  - Bank name
  - Bank code (optional)
  - Branch number
  - Account number
  - Account holder name

On submit:

1. `POST /api/employees` creates the employee (server generates the GUID).
2. The server **auto-initializes** all employment term components from defaults
   (see [Employment terms](03-employment-terms.md)).
3. The bank account is created with the employee.
4. UI navigates to the new employee's detail screen.

---

## Screen 2 — Employee detail

**Route:** `/employees/:employeeId`

**Purpose:** everything about one employee.

### Sections

1. **Employee header** — full name, GUID, work start date, active status.
2. **Bank account** — every stored bank account, oldest first. **Add bank account** is a
   button below the list. Clicking it opens the form (bank name, bank code, branch number,
   account number, account holder name). Clicking it again closes the form. Submit inserts a
   new row and does not change or remove existing accounts. This screen has no edit or delete
   action for bank accounts.
3. **Employment terms** — the dynamic components table (read + edit):
   - Columns: name, category, frequency, amount (National Insurance shows `3.6% of the total`;
     other percentage components show the component they use, such as `8.33% of base salary`),
     payee, allowed/default payment methods, and **Additional details**.
   - **Additional details** replaces the separate employee-share and counts-as columns. A row
     lists only the extra facts it has, each as a label and a value. Shabbat shows
     `Minimum Shabbatot`. Insurance shows `Employee share` when a share is set. Pocket money
     and food show `Counts as`. A row with none of these shows `-`.
   - Editing a component amount updates the `employment_term` row (affects future sheets only).
   - Shabbat has **Edit minimum**. The value is a whole number of 0 or more and is stored as
     `min_units`. It changes the note on future sheets only.
   - Insurance also has **Edit share**. The value is a percent from 0 to 100 (empty or 0
     clears it) and is stored as `employee_share_rate`. It changes the employee deduction on
     future sheets only (decision D33).
   - Pocket money and food have **Edit settlement**. The choice is **Addition to salary** or
     **Advance on salary** (decision D35). It is stored on the employment term. The payment
     sheet has no control for it. A sheet already opened keeps the choice it copied at
     creation.
   - **Add employment term** is a button under the table. Clicking it opens an accordion
     with the term editor (decision D28). Clicking it again closes the editor. The operator
     sets the name, category, payee, payment methods,
     optional employee share, and a monthly fixed amount, a weekly fixed amount, or a percent
     of another component. The new term is included on later payment sheets. Sheets that
     already exist stay unchanged. Shabbat stays the only per-unit component.
4. **Payment history** — list of payment sheets for this employee:
   - Columns: period (month/year), status badge (`open` / `pending_approval` / `closed`),
     totals, and an **overdue red warning** indicator on `open` and `pending_approval` sheets
     where the period rule applies (see [Payment sheet](05-payment-sheet.md)). Closed rows
     never show it.
   - Row click opens the payment sheet screen.
   - An **open** row has **Delete**. Confirming removes that sheet. Pending-approval and
     closed rows have no delete action (decision D30).
   - Each period has an expandable **Payment breakdown** section showing the same payee
     totals and selected-method subrows as Screen 3, including paid and remaining amounts.
   - Each period also has **Export employee report** and **Export internal report** buttons,
     available even for closed sheets. Each opens that month's fresh printable report in a
     separate tab, with **Print / Save as PDF** and the three language buttons. The language
     buttons reload that document and are hidden in the print dialog.
5. **Actions:**
   - **"Manage monthly payment"** button → creates (or opens) the payment sheet for a chosen
     month and navigates to Screen 3.
   - Additional info area (free for future: notes, documents).

---

## Screen 3 — Payment sheet (monthly payment management)

**Route:** `/employees/:employeeId/sheets/:sheetId`

**Purpose:** the monthly payroll workspace. This is the richest screen. Full behavior in
[Payment sheet](05-payment-sheet.md); the UI layout is below.

### Top bar

- Period (e.g. "December 2026"), employee name, **status badge**.
- **Overdue red warning banner** when the sheet is `open` or `pending_approval` and the period
  rule says it is overdue (decision D12).
- **Validation banner** listing what blocks closing (missing reference, unpaid lines, etc.).
- **Obligated days** for this period (decision D13): the stored number, which may be
  fractional, next to the days in the month (for example `12.00 of 31`). Editable while the
  sheet is `open`. Saving recomputes monthly amounts and the Shabbat minimum. Show the factor
  so a reduced salary is readable (`6,500 x 12/31`).

### Payee totals panel (always visible)

The same two report export buttons appear above this panel on the monthly sheet.

A summary of **how much goes to each payee**:

| Payee               | Total to pay | Paid | Remaining |
|---------------------|-------------:|-----:|----------:|
| Employee            |            … |    … |         … |
| National Insurance  |            … |    … |         … |
| Insurance company   |            … |    … |         … |
| Severance account   |            … |    … |         … |
| **Total**           |            … |    … |         … |

The last row sums the payee rows. Method subrows and the employee-deduction adjustment are
not added again. The "Employee" total is net of the employee's deduction share (e.g. half the
insurance). The component rows in the lines table stay at their full amounts (decision D17).
Severance is
shown as a transfer to the fund only (decision D16).

Every payee has indented subrows for its selected payment methods (bank transfer, check,
cash), each with **to pay / paid / remaining**. A method appears only if at least one payable
row uses it; null methods appear as **Not selected**. A single-method payee still shows that
method. For Employee, a separate **Employee deductions** adjustment row explains the net
total without assigning the deduction to a payment method (D17/D21).

Each selected-method subrow has a **Pay now** button while the sheet is open or pending
approval. Clicking expands a full-width payment row directly beneath it, with a required
reference and, for cash only, a required cash payment date. **Confirm payment** marks all
currently unpaid demands belonging to that payee and that method paid together, using the
same evidence. Other payees/methods and already-paid demands keep their data. **Cancel**
closes the draft row. Success updates the totals, line statuses and employee history, with
the number of demands paid. Methodless groups direct the operator to choose a method first.
Payee summary and deduction rows are totals/adjustments and have no payment action. Closed
sheets are read-only. The same controls are available in Screen 2's Payment breakdown.

### Lines table

One root row per component shows the **auto-calculated amount (immutable)**. Shabbat,
pocket money and food show a summary followed by indented, individually payable demands.
Only payable rows show payment controls:

| Component | Calculated amount | Payment method | Cash date / reference | Mark paid |
|-----------|------------------:|----------------|-----------------------|:---------:|
| Base salary | 6,500 x factor | dropdown (default bank_transfer) | reference input | Mark paid |
| Shabbat | selected count x 440 | … | … | Mark paid |
| Pocket money | demand count x 100 | … | … | Mark paid |
| Food | demand count x 200 | … | … | Mark paid |
| National Insurance | 3.6% of the total | bank_transfer | reference input | Mark paid |
| Insurance | 280 x factor (employee share of that) | … | … | Mark paid |
| Severance | 8.33% x prorated base | bank_transfer | reference input | Mark paid |

Per-line behavior:

- **Payment method** dropdown — limited to the component's allowed methods; defaults to the
  component default.
- **Cash date / reference**, then **Mark paid**. The operator types the date and reference
  on the row first. Those values are stored only when the line is marked paid. There is no
  separate save.
- If method is **bank_transfer or check** → the **reference (asmachta)** is required before
  **Mark paid** is available.
- If method is **cash** → the **cash payment date** comes first and is required. An
  **optional cash reference** follows it. **Mark paid** stays unavailable until the date is set.
- **Shabbat row** expands a **Shabbat selector**: the Saturdays in the month on or after the
  work start date, with checkboxes. Selecting or deselecting recomputes the Shabbat amount
  from the selected count times the rate. Editable only while the sheet is `open`.
- **Minimum note:** when the number selected is below the prorated contract minimum, show a
  plain sentence under the Shabbat row. It must include the selected count, the contract
  minimum, the obligated days, the days in the month, and the prorated required units, and
  it must say the shortfall is not charged. Example: `1 Shabbat was selected. The contract minimum is 3, prorated to 1.16 because this period covers 12.00 of 31 days. The shortfall is not charged.`
- **Weekly demands** (pocket money and food): list the generated anchor dates (read-only).
  Each date has a separate payment row under each component, with its weekly amount, method,
  mark-paid action and reference/cash fields. These dates are not scaled by obligated days.
- **Shabbat demands:** each selected Saturday has its own dated payment row. A shortfall under
  the minimum is only the note under the summary, not another payment row. A closed sheet
  may still show an older "Contract minimum adjustment" row. Summary rows have no mark-paid
  action.
- Validation and bulk-action errors name the component and demand date,
  so the operator can identify exactly which payment still needs attention. Bulk selection
  includes unpaid payable rows only. Closed sheets show no payment actions.

### Bulk actions

- **Select all**, in the header above the row checkboxes, checks every unpaid payable row.
  Clearing it clears that selection. When only some rows are checked, the control shows the
  mixed state.
- **Select multiple lines** (checkboxes) and **"Mark selected as paid"** — close several
  payments at once, storing each selected row's typed cash date and reference in that same
  action. Lines that fail validation are flagged and not closed.

### Lifecycle controls

- **Submit for approval** (`open → pending_approval`).
- **Delete sheet**, only while `open` (decision D30). Confirming removes the month and
  returns to the employee. The same month can be opened again afterwards. The button is
  absent once the sheet is pending approval or closed.
- **Close sheet** (`pending_approval → closed`) — disabled while validation fails. Once
  closed, the sheet is read-only forever.

### Printable reports (D23)

- **Employee report:** employee name, employment start, period, sheet status, obligated days,
  payee totals by method, component amounts, each weekly/Shabbat demand and its payment status.
  Paid demands show the correct transfer/check or cash reference and cash date. Insurance
  details and the employee deduction are included. Below the payee totals, both reports show
  how the employee is paid (D42). Cash and check each show the amount required, the amount
  paid, and the remainder when it is not zero. A method with nothing required and nothing
  paid is left out. Each bank transfer already marked paid is its own line, with its reference
  and amount. The last line is what is still left to pay by bank transfer. Every stored bank
  account is listed there. Severance components/payees are excluded
  server-side from both detail and totals; internal audit data and unpaid draft references
  are not employee receipts.
- **Internal report:** all the above plus what is still left to pay National Insurance,
  the insurance company and the severance account by bank transfer (D42), severance, all stored references
  (including drafts),
  payment timestamps, calculation units/rates/minimums, deductions, Shabbat selections,
  weekly dates, validation blockers, sheet record and every stored employee bank account.
- Split-component totals are visually distinguished from payable demands, and show partial
  payment where appropriate. Amounts are read from the sheet, never recalculated from edited
  employment terms. Each report contains its own print styles, repeats table headers across
  pages, hides print controls on paper/PDF and loads no third-party resources. The toolbar
  also has English, Hebrew, and Hindi buttons that reload that document (D40).
- **Like a payslip:** the same employee figures, grouped as earnings, deductions, and net pay.
  Hebrew titles it **כמו תלוש** and Hindi **पेस्लिप जैसा**. The page says it is not a statutory
  Israeli pay slip (D41). The export button uses that name. The API audience stays `payslip`.
- Export is read-only in all lifecycle states and does not mark payments paid or submit/close
  a sheet. The document uses current stored statuses when opened; an open PDF is a snapshot.

### AI assistant (bottom of screen)

A **chat widget** docked at the bottom. The operator can ask questions about the current sheet
("why is National Insurance 234?", "how much is left to pay the employee?"). See
[AI assistant](06-ai-assistant.md). The chat has read context of the current sheet; it does
not mutate data. When `OPENAI_API_KEY` is empty, every screen shows a note that the assistant
is off until `.env` is completed, and the chat input on this screen is disabled. Payroll
screens keep working.

---

## Shared UI conventions

- Money shown in ILS with thousands separators.
- Status badges: `open` (neutral), `pending_approval` (amber), `closed` (green/locked).
- Overdue → **red** banner + red badge on history rows for `open` and `pending_approval`.
- All destructive/irreversible actions (submit, close, delete) ask for confirmation.
