# 09 — Open questions

Decisions to confirm before/while implementing. Each notes a sensible default already assumed
in the docs so work isn't blocked.

| # | Topic | Question | Assumed default |
|---|-------|----------|-----------------|
| 6 | `pending_approval` meaning | Is there a real approver, or is it just a stage the operator advances through before closing? (No auth/roles now.) | A single operator advances the stage; no separate approver identity. |
| 9 | Editing terms vs. existing sheets | Editing an employment term affects only future sheets (existing sheets are snapshots). Correct? | Yes — lines snapshot the component at creation. Shabbat explanation numbers are snapshotted too (decision D11). |
| 10 | AI model | Which OpenAI model (`gpt-4o`, etc.)? | `gpt-4o` placeholder in `.env`. |
| 11 | Currency/rounding | All ILS, rounded to 2 decimals (`NUMERIC(12,2)`). Rounding mode for percentages (e.g. 3.6% × 6,500 = 234.00 exactly, but other bases may not be round)? | Round half-up to 2 decimals. Confirm. |

> Shabbat minimum (D14), the 10th overdue threshold (D15), severance as a fund transfer only
> (D16), and the net employee total beside full employee lines (D17) are decided. The insurance
> employee share is chosen on the employment term (D33). The items above can be confirmed
> during implementation.
