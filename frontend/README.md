# Options Lab dashboard

Vite + TypeScript dashboard. All financial calculations run in the backend.

## Run locally

Use Node.js 22.12+ or a supported newer version. Start the backend on port 8000,
then run `npm ci` and `npm run dev` in this directory. Open http://127.0.0.1:5173.
Vite proxies `/api` to the backend; no CORS changes or provider keys are needed.

## Structure

`src/main.ts` owns the strategy workspace and comparison snapshots; `features/`
contains the pricing and market panels. `api.ts` handles requests and failures;
`chart.ts` renders SVG curves. `generated/api.ts` contains OpenAPI-generated types.

## Checks

```powershell
npm run build
npm run format:check
npx playwright install chromium
npm run test:e2e
```

Tests start and stop their own backend on 8765 and frontend on 5174. To use
installed Chrome instead of downloading Chromium, set
`$env:E2E_BROWSER_CHANNEL = 'chrome'` before running the tests.
Screenshots/traces stay in ignored `test-results/`.

After API changes, run `uv run python scripts/export_openapi.py` from `backend/`,
then `npm run types:api` and `npx prettier --write src/generated/api.ts` here.

Production output goes to `dist/`. Its hosting server must route `/api` to the
backend. No deployment is configured. Comparison snapshots last only for the
current browser session. No browser code contains market-provider credentials.
