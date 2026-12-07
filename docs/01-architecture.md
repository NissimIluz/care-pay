# 01 — Architecture

## High-level shape

```
┌──────────────────────────┐         ┌──────────────────────────────────────┐
│   React SPA (TypeScript)  │  HTTPS  │            Flask REST API              │
│                          │ ──────▶ │                                        │
│  - Employees screen       │  JSON   │  - Blueprints (employees, terms,       │
│  - Employee detail screen │ ◀────── │    payment sheets, ai)                 │
│  - Payment sheet screen   │         │  - Services (calculation, lifecycle,   │
│  - AI chat widget         │         │    validation, ai)                     │
└──────────────────────────┘         │  - SQLAlchemy models + Alembic         │
                                      └───────────────┬───────────────┬────────┘
                                                      │               │
                                              ┌───────▼──────┐  ┌──────▼───────┐
                                              │  SQLite file │  │  LLM provider │
                                              │              │  │ (OpenAI, via  │
                                              │              │  │  generic API) │
                                              └──────────────┘  └──────────────┘
```

Two deployables in one repo: the **Flask API** (`backend/`) and the **React SPA** (`web/`).
They communicate over JSON REST. No authentication layer in the current milestone.

```
care-pay/
  AGENTS.md
  README.md
  LICENSE                 # MIT license
  .env.example            # backend config + employment-term defaults
  start.py                # Windows and macOS launcher (API, UI, local database)
  start.bat               # double-click launcher on Windows
  start.command           # double-click launcher on macOS
  data/carepay.db         # local SQLite database (created on first run, not committed)
  docs/                   # the source of truth for behavior
  backend/                # Flask REST API (see "Backend" below)
  web/                    # React SPA (see "Frontend" below)
```

## Backend — Flask

- **Framework:** Flask with the application-factory pattern (`create_app()`), organized into
  **blueprints** per domain area.
- **ORM:** SQLAlchemy 2.x (declarative, typed). **Migrations:** Alembic.
- **Validation / serialization:** Pydantic v2 (or marshmallow) for request/response schemas.
- **Config:** 12-factor via environment variables, loaded from `.env` in development
  (`python-dotenv`). See [`.env.example`](../.env.example).
- **Money:** all monetary values use `Decimal` / `NUMERIC(12,2)` — never floats.

### Layering

```
backend/
  pyproject.toml           # project metadata + dependencies
  app/
    __init__.py            # create_app(), extension init
    config.py              # env-driven settings (incl. employment-term defaults)
    extensions.py          # db (SQLAlchemy), migrate (Alembic), cors
    errors.py              # error handling → JSON problem responses
    logging_config.py      # rotating JSON logs, request IDs, safe exception stacks
    models/                # SQLAlchemy models
      employee.py
      bank_account.py
      employment_term.py
      payment_method.py
      payment_sheet.py
      payment_sheet_line.py
      shabbat_detail.py
      weekly_demand.py
    schemas/               # Pydantic request/response models
    blueprints/            # HTTP layer (thin controllers)
      employees.py
      employment_terms.py
      payment_sheets.py
      ai.py
    services/              # business logic (no HTTP, no raw SQL in controllers)
      term_initializer.py  # seeds components from defaults on employee creation
      terms.py             # adds one extra component from the employee editor
      calculation.py       # computes payment-sheet line amounts (once, immutable)
      lifecycle.py         # state transitions open→pending_approval→closed
      payments.py          # record one payee/method group's unpaid demands atomically
      reports.py           # read-only employee/internal report projections from stored sheets
      validation.py        # close-gate validation + overdue warning
      ai/
        base.py            # LLMProvider interface
        openai_provider.py # OpenAI implementation
        factory.py         # picks provider from config
    templates/
      payment_report.html  # escaped standalone HTML with print / PDF styles
  migrations/              # Alembic
  tests/
```

**Rule:** blueprints are thin. All domain logic lives in `services/`. Amount calculations
live only in `services/calculation.py` so "calculate once" is enforced in one place.

## Frontend — React

- **Build:** Vite + React + TypeScript.
- **Data fetching:** a typed API client; TanStack Query (React Query) for server state.
- **Routing:** React Router. Employee detail and payment sheet are addressed by the
  employee **GUID** (e.g. `/employees/:employeeId`,
  `/employees/:employeeId/sheets/:sheetId`).
- **Forms:** React Hook Form for the add-employee and payment flows.
- **Money/dates:** format in ILS and local date; keep raw `Decimal`-as-string from the API.
- **Language:** English, Hebrew, and Hindi (`src/i18n`). A top-bar button sets the language,
  stored in the browser. Hebrew sets `dir="rtl"`. Report links pass `lang` for Hebrew and Hindi.
  The report page repeats the three language buttons and reloads itself with `lang`.

```
web/
  src/
    api/            # typed fetch client + endpoint wrappers
    pages/
      EmployeesPage.tsx
      EmployeeDetailPage.tsx
      PaymentSheetPage.tsx
    components/
      EmployeeForm.tsx
      BankAccountsSection.tsx
      ReportExportButtons.tsx
      TermsTable.tsx
      PaymentSheetTable.tsx
      PayeeTotalsPanel.tsx
      ShabbatSelector.tsx
      AiChat.tsx
    lib/            # money/date formatting, enums
    i18n/           # English, Hebrew, and Hindi catalogs
```

## Cross-cutting concerns

- **CORS:** enabled for the SPA origin (dev + deploy).
- **IDs:** employees (and most entities) use UUID/GUID primary keys generated in the
  application (`uuid4`).
- **Timestamps:** `created_at` / `updated_at` on all tables (UTC).
- **Error format:** consistent JSON error body `{ "error": { "code", "message", "details" } }`.
- **Immutability:** calculated amounts and closed sheets are never mutated — enforced in the
  service layer (and backed by status checks in the DB layer).
- **Logging:** each HTTP request reaching Flask emits `request_started` and
  `request_completed` JSON records to the console and `backend/logs/carepay.log`. Records
  include UTC time, a server-generated request ID, method, route template, response status
  and elapsed milliseconds. Responses expose that ID as `X-Request-ID`. HTTP 4xx results
  log at WARNING; 5xx results and unexpected exceptions log at ERROR. Exceptions include
  their types, stack locations and chained causes. Application startup and startup failures
  after logging initialization are recorded too. Existing `app.logger.exception()` calls,
  including recovered AI-provider errors, use the same destinations and request context.
  Bodies, headers, query strings, URL parameter values, exception messages, source lines
  and local variable values are omitted because they can contain payroll data or secrets.
  Unmatched routes use `<unmatched>`. Files rotate at 5 MiB and retain five backups;
  `LOG_FILE`, `LOG_MAX_BYTES` and `LOG_BACKUP_COUNT` override these defaults. Relative paths
  resolve from `backend/`. This covers application requests/errors, not browser crashes,
  OS/process termination, or errors before logging can initialize. A started request without
  a completion can help identify interrupted work. Production hosting should capture
  process/server stderr separately and use one rotating-file writer per file.

## Local development

`start.py` is the download-and-run entry point on Windows and macOS. It creates `.env`
from `.env.example` only when `.env` is absent, forces that new file onto the local SQLite
file `data/carepay.db`, applies migrations, then runs the API and `npm run dev`. An existing
`.env` is not rewritten. Optional features with an empty setting (the assistant, until
`OPENAI_API_KEY` is set) stay available as a notice rather than a failed startup. See
[AI assistant](06-ai-assistant.md) and the root README.

The downloadable app (`packaging/carepay_desktop.py`, decision D40) is a separate entry.
GitHub Actions builds it for Windows and Mac. It serves `web/dist` from Flask on localhost,
opens the browser, and keeps SQLite in the user data folder rather than in the repository.
