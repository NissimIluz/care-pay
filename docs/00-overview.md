# 00 — Overview

## Vision

CarePay is a SaaS tool that helps a household employer (or an agency) manage the salary of a
**foreign caregiving worker** in Israel. It replaces error-prone spreadsheets with a
structured, auditable flow:

1. Register the worker once, with personal details and a bank account.
2. The system automatically sets up the worker's **employment terms** from configurable
   defaults.
3. Every month, generate a **payment sheet** that computes each salary component exactly
   once, records how each amount is paid, and splits the totals across the correct payees.
4. The payment sheet moves through an **approval lifecycle** and becomes an immutable record
   once closed.
5. An embedded **AI assistant** answers questions about the current sheet.

## Scope

### In scope (now)

- Employee management (list + create) with a unique **GUID** per employee.
- Bank account details stored in a separate table. An employee can have more than one account.
- Dynamic, per-employee **employment term components**, auto-initialized from `.env` defaults.
  The operator can add further terms for that employee; they apply to future sheets.
- Employee detail screen: details, employment terms, payment history.
- Monthly **payment sheet**: per-component auto-calculation (immutable), payment method
  selection, "mark as paid" (single and bulk), references, cash dates.
- Per-payee totals (employee / National Insurance / insurance company / severance account).
- Printable monthly reports with browser Save as PDF: employee report (everything except
  severance) and internal report (all components and payment details).
- Payment sheet lifecycle: `open → pending_approval → closed`, with validation gates and an
  overdue red warning.
- AI assistant chat at the bottom of the payment sheet screen (pluggable LLM, OpenAI first).

### Explicitly out of scope (now)

- **Authentication / authorization / multi-tenancy.** No login at this stage. All data is
  single-tenant and open. (Noted as a future phase.)
- Statutory/legal validation of Israeli labor law beyond the configured components.
- Payroll filing or bank integrations — payments are recorded manually, not executed.
- Reporting/exports beyond what a screen shows (future).

## Personas

- **Operator** — the person running payroll (employer or agency clerk). The only user type in
  the current milestone. Creates employees, manages monthly payment sheets, marks payments.

## Domain glossary

| Term | Meaning |
|------|---------|
| **Employee / worker** | The foreign caregiving worker being paid. Identified by a GUID. |
| **Employment term component** | One salary element (base salary, Shabbat pay, pocket money, food, National Insurance, insurance, severance). Stored as a dynamic row per employee. |
| **Payee** | Who receives a given amount: the employee, National Insurance, the insurance company, or a severance account. |
| **Payment sheet** | The monthly document (one per employee per month) that calculates and tracks all payments. |
| **Shabbat pay** | Extra pay per Shabbat worked. The operator selects which Shabbatot are billable in the month. |
| **Reference (asmachta)** | A confirmation string required for bank transfers and checks. |
| **Severance (pitzuim)** | A monthly provision of **8.33% of the base salary**, transferred to the severance fund. |
| **National Insurance (Bituach Leumi)** | A statutory contribution, **3.6% of the total of every other component**, paid directly to the National Insurance Institute (D32). |

## Key business facts

- Base salary default: **6,500 ILS/month**.
- Shabbat rate default: **440 ILS per Shabbat**, with a contractual minimum of **3
  Shabbatot** (decision D14), prorated when the month is partial. A shortfall is a note, not
  an extra charge (decision D27).
- Pocket money: **100 ILS/week**. Food: **200 ILS/week**. Each week is one occurrence of the
  weekday employment started on, on or after the start date (decision D10).
- A month that starts after `work_start_date` is prorated by obligated days, which may be a
  fraction (decision D13). The Shabbat minimum is prorated the same way. If fewer Shabbatot
  are selected than that prorated minimum, the screen shows a note and does not charge the
  difference (decision D27).
- National Insurance: **3.6% of the total of every other component** (decision D32).
- Insurance: **280 ILS/month**, of which **half may be deducted from the employee**; the full
  amount is paid to the insurance company.
- Severance: **8.33% of base salary**, transferred only to the severance fund (decisions D16
  and D29). On the default base of 6,500 that is **541.45 ILS** for a full month.

> **Percentage components:** some components are a percentage *of another component*, not a
> fixed amount. Severance is **8.33% of the base salary**. National Insurance is **3.6% of
> the total of every other component** (decision D32); its stored base is not used. The data
> model therefore records, for percentage components, both the rate and the **base component**
> the rate is applied to, except for that National Insurance rule. See
> [Employment terms](03-employment-terms.md) and [Data model](02-data-model.md).
