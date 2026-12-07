# 08 — Delivery phases

The project is delivered in incremental phases. Each phase is shippable and builds on the
previous one. The current milestone is **Phase 0 only** (this documentation). Implementation
starts at Phase 1 after the design is approved.

Legend: 🔜 next · ⏳ planned · 💤 future / out of current scope.

---

## Phase 0 — Foundation & documentation ✅ (this milestone)

**Goal:** agree on the blueprint.

- Project vision, scope, glossary.
- Architecture (Flask + React + a local SQLite file), project structure.
- Data model, employment-term component system, percentage-base derivation.
- Screen specs, payment-sheet rules, lifecycle, validation, overdue warning.
- AI assistant design (pluggable LLM, OpenAI first).
- REST API catalog, `.env.example`, open questions.

**Exit criteria:** docs reviewed; open questions answered (see
[open questions](09-open-questions.md)).

---

## Phase 1 — Project skeleton & database 🔜

**Goal:** a running, empty app with the schema in place.

- Flask app factory, config from `.env`, extensions (SQLAlchemy, Alembic, CORS).
- Local SQLite file (`data/carepay.db`); dev scripts. Docker is not required (D39).
- SQLAlchemy models for all tables in [data model](02-data-model.md).
- Alembic initial migration; enums; constraints (incl. percent-base CHECK, unique sheet).
- Vite + React + TypeScript skeleton with routing and a typed API client stub.
- Health-check endpoint; CI lint/test scaffold.

**Exit criteria:** `alembic upgrade head` builds the schema; backend and frontend boot; a
smoke test passes.

---

## Phase 2 — Employee management (Screen 1) ⏳

**Goal:** create and list employees; auto-seed employment terms.

- `POST/GET /api/employees`, bank-account endpoints.
- `term_initializer` service: seed all components + payment methods from defaults; set
  `base_component_key` for National Insurance and `min_units` for Shabbat.
- React: employees list + add-employee form (with bank-account section).
- After create, navigate to the employee detail route.

**Exit criteria:** creating an employee persists the employee, bank account, and a full set of
employment-term rows; the list renders.

---

## Phase 3 — Employee detail (Screen 2) ⏳

**Goal:** view one employee fully; edit terms and bank account.

- `GET /api/employees/:id` aggregate (personal, bank, terms, history).
- Term editing endpoints; bank-account list and add (D26). Existing accounts are not edited or deleted on Screen 2.
- React: employee header, bank-account panel, terms table (National Insurance shows `3.6% of the total`)
  with an editor to add a term (D28), payment-history list with status badges.
- "Manage monthly payment" action (wires to Phase 4).

**Exit criteria:** all employee data is visible; editing a term persists and affects only
future sheets.

---

## Phase 4 — Payment sheet calculation engine ⏳

**Goal:** generate a monthly sheet with correct, immutable amounts.

- `services/calculation.py`: per-component formulas, percentage-of-base resolution, weekly
  demands from the start weekday (D10), obligated-days proration (D13), Shabbat billed units
  `selected count x rate`, with a note when the selection is under the prorated minimum (D27).
- Create sheet + lines once; snapshot component fields, `obligated_days`, and Shabbat
  `minimum_units` onto the sheet/lines. Reject a month that ends before `work_start_date`.
- Shabbat detail generation for eligible Saturdays; recompute the Shabbat line from the
  selection while `open`. Generate `weekly_demand` rows.
- Payee totals computation (including employee deduction for insurance).
- Endpoints: create/get sheet, update Shabbat selection, set `obligated_days` while `open`.
- Unit tests on both worked examples in [payment sheet](05-payment-sheet.md) §8, including the
  case where the selection is below the prorated Shabbat minimum.

**Exit criteria:** both worked examples reproduce exactly; amounts are not typed by the
operator; Shabbat selection and obligated days change the amount deterministically; the
explanation payload is present when the Shabbat bill exceeds the selection.

---

## Phase 5 — Payment sheet UI & payment recording (Screen 3) ⏳

**Goal:** the operator can record payments.

- React payment-sheet screen: lines table, per-line method dropdown, mark-paid, reference and
  cash-date inputs (conditional on method), Shabbat selector, the required Shabbat explanation
  sentence, obligated-days field, weekly-demand dates, payee totals panel.
- Line update + bulk-pay endpoints; bulk-pay returns per-line success/failure.
- Money/date formatting; optimistic updates via React Query.

**Exit criteria:** payments can be recorded individually and in bulk; cash shows date field;
bank/check shows reference field.

---

## Phase 6 — Lifecycle, validation & overdue warning ⏳

**Goal:** enforce the business rules around closing.

- `services/lifecycle.py`: `open → pending_approval → closed`; closed is final; amounts freeze
  after `open`. An open sheet can be deleted (D30); later statuses cannot.
- `services/validation.py`: close-gate (unpaid / missing reference / missing cash date);
  blockers listed in the API and UI banner.
- Overdue red-warning computation (rule table in [payment sheet](05-payment-sheet.md)) for
  `open` and `pending_approval` (D12); shown on Screen 2 history and Screen 3 banner. Closed
  sheets never warn.
- Submit/close endpoints with `409`/`422` semantics.

**Exit criteria:** a sheet cannot close with validation errors; closed sheets are immutable and
cannot reopen; overdue warning appears per the rule table.

---

## Phase 7 — AI assistant ⏳

**Goal:** grounded chat on the payment sheet.

- `services/ai/`: `LLMProvider` interface, `OpenAIProvider`, factory from config.
- Server-side sheet snapshot → system prompt; chat endpoint; bounded history.
- React `AiChat.tsx` docked at the bottom of the payment sheet.
- Graceful handling of provider errors / missing API key.

**Exit criteria:** asking "why is National Insurance 234?" returns a grounded answer derived
from the real sheet; the assistant cannot mutate data.

---

## Phase 8 — Hardening & polish 💤

**Goal:** production readiness (beyond the current scope).

- End-to-end tests, error states, logging/observability.
- Pagination/search on employees; exports.
- Accessibility and i18n pass. The operator UI, reports, and like-a-payslip summary already offer English,
  Hebrew, and Hindi (decision D39). Further languages are not in scope yet.

---

## Phase 9+ — Future (out of current scope) 💤

- **Authentication, authorization, multi-tenancy** (deliberately excluded now).
- Admin-managed, editable component catalog (move the catalog from config to DB).
- Bank/payment integrations; statutory rule updates.
