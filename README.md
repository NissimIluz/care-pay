# CarePay

CarePay calculates the monthly salary of a foreign caregiving worker in Israel. An operator
registers the worker once, and the app sets up employment terms from configurable defaults.
Each month it builds a payment sheet that calculates every component once, records how that
amount is paid, and splits the totals across the people and institutions who are paid.

There is no login in this version. One operator works with one local database.

CarePay does not issue payments. It calculates amounts and records what you mark as paid.
It does not transfer money, and it does not pay the worker, National Insurance, the insurer,
or the severance account. You must review the figures, the bank details, and the reports
yourself before anyone is paid.

CarePay is open source under the [MIT license](LICENSE). The software is provided as is,
without warranty. Use is at your own risk. The authors and copyright holders are not liable
for any claim or damage arising from using it, or from relying on its figures. The license
file is the legal wording.

## Download

Open CarePay without installing Python or Node. The download starts the app and opens it in
the browser. The database is a SQLite file on that computer.

| Computer | Download |
|----------|----------|
| Windows | [CarePay-Windows.exe](https://github.com/NissimIluz/care-pay/releases/latest/download/CarePay-Windows.exe) |
| Mac | [CarePay-macOS.zip](https://github.com/NissimIluz/care-pay/releases/latest/download/CarePay-macOS.zip) |

On Windows, double-click the file. If SmartScreen appears, choose More info, then Run anyway.

On a Mac, unzip the file and double-click `Start CarePay.command`. The file is an Intel
build. An Apple silicon Mac runs it with Rosetta, and macOS offers to install Rosetta if
it is missing. If macOS blocks the file, Control-click it and choose Open.

Close the CarePay window to stop. Records are kept in a CarePay folder under the user
account (`%LOCALAPPDATA%\CarePay` on Windows, `~/Library/Application Support/CarePay` on a
Mac). To turn on the assistant, put `OPENAI_API_KEY` in a `.env` file in that folder and
start again.

These files are built by [.github/workflows/desktop-release.yml](.github/workflows/desktop-release.yml).

## Run

Install Python 3.12 or later (3.13 is fine) and Node.js 20 or later. The local database is
a SQLite file, so Docker is not required.

Download or clone this repository, then start the API and the operator UI together:

| System | Start |
|--------|--------|
| Windows | Double-click `start.bat`, or run `python start.py` from this folder. |
| Mac | Double-click `start.command`, or run `python3 start.py` from this folder. |

On a Mac, if the double-click does nothing, run `chmod +x start.command` once.

The first run installs dependencies, creates `data/carepay.db`, applies migrations, and opens
<http://localhost:5173>. The API listens at <http://localhost:5000>. Press Ctrl+C in the
launcher window to stop both.

`GET /api/health` returns `{"status":"ok"}` when the API process is up. It does not check
the database.

## Run each part yourself

Use this when you want a terminal for the API and a terminal for the UI. You still need
Python 3.12 or later and Node.js 20 or later. Commands below start from the repository
root. Leave each server running in its own window.

### 1. Configuration

Windows (PowerShell):

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

macOS or Linux:

```bash
test -f .env || cp .env.example .env
```

This creates `.env` only when it is missing. `DATABASE_URL=sqlite:///data/carepay.db` is
the local file. The migration in the next step creates that file. No separate database
server is started.

### 2. API

Windows (PowerShell), first time:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m flask --app app db upgrade
.\.venv\Scripts\python.exe -m flask --app app run --debug
```

macOS or Linux, first time:

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m flask --app app db upgrade
.venv/bin/python -m flask --app app run --debug
```

The API listens at <http://localhost:5000>. On the next run, skip the virtual environment
and `pip install` unless dependencies changed, then run `db upgrade` and `flask` again
from `backend/`. More detail is in [backend/README.md](backend/README.md#run-local-dev).

### 3. Operator UI

In a second terminal, from `web/`:

```bash
npm install
npm run dev
```

Open <http://localhost:5173>. The dev server proxies `/api` to <http://localhost:5000>, so
the API from step 2 must already be running. On the next run, `npm install` is needed only
after dependencies change; `npm ci` installs the exact versions in `package-lock.json`.
Stop the UI with Ctrl+C. See [web/README.md](web/README.md#run).

## Configuration

Settings live in `.env` at the repository root. See [`.env.example`](.env.example) for every
value, including the default salary amounts.

- If `.env` is missing, `start.py` creates it from `.env.example` and points it at the local
  SQLite file `data/carepay.db`. Payroll runs with those defaults.
- If you add your own `.env` before the first run, the launcher leaves it unchanged. Use that
  when `DATABASE_URL` should point somewhere else.
- The assistant stays off until `OPENAI_API_KEY` is set. The screen says so. Fill in the key,
  save `.env`, and start again. The key never goes to the browser.

Do not commit `.env`.

## What the operator can do

- Add a worker, identified by a GUID, with one or more bank accounts.
- Review employment terms that were seeded from `.env`, and add a term for that worker.
  Changes apply to later sheets.
- Open a monthly payment sheet. Amounts are calculated once and are not typed in.
- Choose how each amount is paid, record a reference or a cash date, and mark payments done.
- See totals for the worker, National Insurance, the insurance company, and the severance
  account.
- Export a printable report and save it as PDF from the browser.
- Move a sheet from `open` to `pending_approval` to `closed`. A closed sheet stays closed.
- Ask the assistant about the open sheet, once an API key is configured. It cannot change data.
- Switch the screen, reports, and assistant among English, Hebrew, and Hindi. The choice stays
  in this browser. Hebrew is right to left. An open report has the same three buttons and
  reloads in the language you pick. Those buttons are hidden when printing.

Product rules, formulas, and screen behavior are in `docs/`. The code follows those documents.

## Layout

| Path | What it is |
|------|------------|
| `backend/` | Flask API, SQLAlchemy models, Alembic migrations, calculation services |
| `web/` | React + TypeScript operator UI (Vite) |
| `docs/` | Product and architecture documents |
| `start.py` | Local launcher used by `start.bat` and `start.command` |
| `data/carepay.db` | Local SQLite database, created on first run and not committed |
| `.env.example` | Configuration template and employment-term defaults |

| Layer | Technology |
|-------|------------|
| API | Python, Flask |
| UI | React, TypeScript, Vite |
| Database | SQLite file locally. PostgreSQL if `DATABASE_URL` points at one |
| Models and migrations | SQLAlchemy 2, Alembic |
| Assistant | OpenAI behind a replaceable provider interface |

## Documentation

Read in this order:

1. [Overview](docs/00-overview.md) covers vision, scope, and glossary.
2. [Architecture](docs/01-architecture.md) covers structure and module boundaries.
3. [Data model](docs/02-data-model.md) covers tables and constraints.
4. [Employment terms](docs/03-employment-terms.md) covers components and defaults.
5. [Screens](docs/04-screens.md) covers the three operator screens.
6. [Payment sheet](docs/05-payment-sheet.md) covers calculation, lifecycle, and warnings.
7. [AI assistant](docs/06-ai-assistant.md) covers the chat and a missing API key.
8. [API](docs/07-api.md) covers the REST contract.
9. [Phases](docs/08-phases.md) covers how delivery was sequenced.
10. [Open questions](docs/09-open-questions.md) covers what is still undecided.
11. [Decisions](docs/decisions.md) covers choices that are already locked.

## Checks

From `backend/`, with the virtual environment's Python:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

From `web/`:

```bash
npm test
npm run typecheck
```

## License

[MIT](LICENSE). Copyright (c) 2026 Nissim Iluz. Provided as is, without warranty, and without
liability for damage arising from use. The notice at the top of this file says the same
thing in plain language.
