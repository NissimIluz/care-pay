# CarePay web (React operator UI)

React + TypeScript + Vite single-page app. Screens are specified in
[../docs/04-screens.md](../docs/04-screens.md); the API contract is
[../docs/07-api.md](../docs/07-api.md).

## Run

Use Node.js 20 or later. From `web/`:

```bash
npm install
npm run dev      # http://localhost:5173 (proxies /api -> http://localhost:5000)
```

Make sure the backend is running (see [../backend/README.md](../backend/README.md)).

## Dependencies and verification

`package-lock.json` records the resolved dependency versions. Use `npm ci` to reproduce
that installation on a clean checkout, and update both `package.json` and the lockfile
when changing dependencies.

The security update uses Vite 6.4.6+, the compatible React plugin 4.7+, Vitest 4.1.12+,
and React Router 7.18.7+ within their respective major versions. These versions replace
the vulnerable Vite 5, Vitest 2, and React Router 6 dependency trees while retaining React 18.

```bash
npm audit
npm run typecheck
npm run build
npm test
```

Review audit findings and upgrade compatible dependencies explicitly before running the
checks above. `npm audit fix --force` can select breaking upgrades. The skeleton currently
has no frontend test files, so `npm test` reports that no tests were found and exits with
code 1; that is not a passing test suite.

## Layout

```
src/
  main.tsx          app entry
  App.tsx           router (employees / employee detail / payment sheet)
  api/client.ts     typed fetch wrapper around the REST API
  pages/            one component per screen
  components/       employee form, terms table, payment-sheet table, totals, AI chat
  lib/              money/date formatting, shared enums
```

Routes:

- `/employees` - employees list + add (Screen 1)
- `/employees/:employeeId` - employee detail (Screen 2)
- `/employees/:employeeId/sheets/:sheetId` - payment sheet (Screen 3)
