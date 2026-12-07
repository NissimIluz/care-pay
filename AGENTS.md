# AGENTS.md

Guidance for AI agents (and humans) working in the **CarePay** repository. Read this before
doing anything else.

> **Golden rule:** never `commit`, `push`, or open a PR unless the user explicitly asks or
> approves it — and never to the default branch directly; use a branch + PR when you do. See
> [Hard rules](#hard-rules-non-negotiable).

## Project

CarePay is a SaaS tool for **salary calculation of foreign caregiving workers** in Israel. It
manages employees and their employment terms and produces monthly **payment sheets** that
calculate each salary component once (immutably), track how each amount is paid, and split the
totals across payees (employee, National Insurance, insurance company, severance account). An
embedded AI assistant answers questions about the current sheet. **No authentication** at this
stage.

Two deployables in one repo:

| Path         | What it is                                                                 |
|--------------|----------------------------------------------------------------------------|
| `backend/`   | Python **Flask** REST API — SQLAlchemy models, Alembic migrations, services |
| `web/`       | **React** (TypeScript, Vite) single-page app — the operator UI             |
| `docs/`      | Product & architecture documentation — **the source of truth for behavior** |

The app, schema, and tests are in the repo. Product behavior still lives in `docs/`. Leave
unimplemented seams as `# TODO` / `// TODO` comments that cite the doc they implement.

Tech stack: Flask + SQLAlchemy 2.x + Alembic, SQLite locally (PostgreSQL if `DATABASE_URL` says so), React + Vite + TypeScript, OpenAI
SDK behind a generic LLM interface.

## Read the relevant docs before you change code

The code here is deliberately thin — the **intent lives in the docs**. `docs/*.md` define
behavior (data model, calculation rules, lifecycle, screens). **Before touching code, read the
`.md` files relevant to what you're changing.** Skipping them means guessing at a rule that is
already written down.

Use this map to decide what to read:

| If you change… | Read first | Why |
|----------------|-----------|-----|
| Anything at all | [README.md](README.md), [docs/00-overview.md](docs/00-overview.md), [docs/decisions.md](docs/decisions.md) | Scope, glossary, and the decision log — so you don't silently contradict an agreed choice |
| Project structure / where logic lives | [docs/01-architecture.md](docs/01-architecture.md) | Layering (blueprints → services → models) and module boundaries |
| Database / SQLAlchemy models / migrations | [docs/02-data-model.md](docs/02-data-model.md) | Tables, columns, enums, constraints |
| Employment-term components / defaults / percentage base | [docs/03-employment-terms.md](docs/03-employment-terms.md) | The dynamic component system and the `.env` defaults |
| Screens / UI / navigation | [docs/04-screens.md](docs/04-screens.md) | On-screen behavior for the three screens |
| Payment-sheet calculation, lifecycle, validation, warnings | [docs/05-payment-sheet.md](docs/05-payment-sheet.md) | Per-component formulas, `open→pending_approval→closed`, close-gate rules, overdue warning |
| AI assistant / LLM provider | [docs/06-ai-assistant.md](docs/06-ai-assistant.md) | The pluggable `LLMProvider` interface and grounding |
| REST endpoints / request & response shapes | [docs/07-api.md](docs/07-api.md) | The API contract shared by `backend` and `web` |
| Roadmap / what belongs in which phase | [docs/08-phases.md](docs/08-phases.md) | The phased delivery plan |
| Defaults, rates, conventions | [.env.example](.env.example), [docs/03-employment-terms.md](docs/03-employment-terms.md) | The canonical default values |

### Update the docs at the end

If your change alters behavior that a doc describes, **update that doc in the same change**. If
the change embodies a real product or technical decision, add an entry to
[docs/decisions.md](docs/decisions.md). Unresolved questions go in
[docs/09-open-questions.md](docs/09-open-questions.md). Docs and code must not drift apart.

## Hard rules (non-negotiable)

### 1. Never commit, push, or open a PR without being asked

Do **not** run `git commit` or `git push`, and do **not** open a pull request, unless the user
**explicitly asks** or **approves** it. Default behavior: make the change in the working tree,
then **stop and report what is ready** — let the user decide when to commit. Approval for one
commit/PR is not approval for the next; ask again each time.

### 2. Never commit or push to the default branch

Even once you have been asked to commit, do **not** `git commit` or `git push` against the
default branch (`main`/`master`). Use the branch + PR flow below.

### 3. When you are asked to commit: feature branch, then PR

1. Create a branch off the latest default branch, named for the work (one topic per branch):
   - `feature/<short-kebab-description>` — new functionality
   - `fix/<short-kebab-description>` — bug fixes
   - `docs/<short-kebab-description>` — documentation-only changes
   - `chore/<short-kebab-description>` — tooling / infra / deps
2. Commit your work to that branch.
3. Open a Pull Request targeting the default branch; let the change land only through the merge.

> **Note:** these rules apply from the first commit. Do not commit or push unless the user
> explicitly asks. The initial import may land on `main`; after that, use a feature branch
> and a pull request.

## Running & verifying the app

Prerequisites: Python 3.12+, Node 20+. The local database is a SQLite file. Docker is not required.

- **Both processes:** from the repository root, `python start.py` on Windows or `python3 start.py` on macOS (`start.bat` / `start.command` do the same). This creates `.env` from `.env.example` when missing, uses the local SQLite file for that new file, and starts the API and the UI. It does not overwrite an existing `.env`.
- **Database:** `DATABASE_URL=sqlite:///data/carepay.db` in `.env`. `flask db upgrade` creates the file. A PostgreSQL URL in `.env` is still honored.
- **Desktop download:** `packaging/build_desktop.py` after `npm run build` in `web/`. GitHub Actions workflow `desktop-release.yml` publishes `CarePay-Windows.exe` and `CarePay-macOS.zip`. That app keeps its own SQLite file in the user data folder.
- **Backend (from `backend/`):**
  - Check Python: `python --version` (3.12 or later; Python 3.13 is supported). Use `python`
    rather than requiring the exact `py -3.12` launcher entry.
  - Create a virtual environment (first time): `python -m venv .venv`.
  - Install (PowerShell): `.\.venv\Scripts\python.exe -m pip install -e ".[dev]"`.
  - Migrations: from `backend/`, `.\.venv\Scripts\python.exe -m flask --app app db upgrade`.
  - Run (PowerShell): `.\.venv\Scripts\python.exe -m flask --app app run --debug`
    → <http://localhost:5000> (health: `/api/health`, which does not check the database).
  - Full setup and troubleshooting: [backend/README.md](backend/README.md).
- **Frontend (from `web/`):**
  - Install: `npm install`.
  - Run: `npm run dev` → <http://localhost:5173> (this is the operator UI; it calls the API).
- **Verify changes** with `pytest` (backend) and `npm run typecheck` / `npm test` (frontend)
  before reporting done. Run the live stack only when needed or asked; **never invent or commit
  secrets**, and confirm before hitting a real database or a live LLM/OpenAI endpoint (it costs
  money and sends data to a third party).

## Conventions

- **English** for all docs, comments, and identifiers.
- **Money is `Decimal` / `NUMERIC(12,2)` — never floats.** Format as ILS in the UI only.
- **No "AI" giveaway characters in user-facing UI text.** In anything a user sees (screen copy,
  labels, button text, i18n strings), do not use em dashes (`—`), en dashes (`–`), curly quotes
  (`" " ' '`), the ellipsis character (`…`), or non-breaking spaces. Use plain ASCII: a hyphen
  (`-`), straight quotes (`" '`), and three dots (`...`). (This rule is about user-facing copy;
  prose in these `.md` docs may still use `—`.)
- **Business logic lives in `backend/app/services/`**, not in blueprints. Amount calculation
  lives only in `services/calculation.py` so "calculate once" is enforced in one place.
- **The API contract** in [docs/07-api.md](docs/07-api.md) is shared by both sides — change it
  in the doc first, then both `backend` and `web`, never silently in one.
- Keep unimplemented seams as `# TODO` / `// TODO` comments that cite the doc they implement.
