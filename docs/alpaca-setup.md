# Alpaca indicative data

The Market Data panel supports both deterministic DEMO fixtures and Alpaca's
free indicative feed. The strategy presets remain synthetic and editable; loading
a chain does not silently replace their premiums.

## Credentials and startup

Put paper-account keys in `backend/.env` (already ignored by Git):

```dotenv
ALPACA_API_KEY=your_key_id
ALPACA_SECRET_KEY=your_secret_key
```

Restart the backend after saving credentials. They are loaded as masked secret
settings and never returned to the browser. No keys belong in frontend files.

```powershell
cd backend
uv sync --locked
uv run uvicorn options_platform.main:app --reload
```

Start the frontend in another terminal with `cd frontend` then `npm run dev`.
Open http://127.0.0.1:5173 and enter a stock or ETF symbol, then click **Find options**.
The app discovers available expirations and automatically loads the nearest one.
Use the expiration dropdown to switch dates; no date entry is required.
Typing a ticker or company name displays up to eight symbol suggestions.
Click one, or use the arrow keys and Enter, to load its options. Escape dismisses
the list. Direct ticker entry still works when suggestions are unavailable.
The backend caches Alpaca's active equity asset directory for one hour; searches
match ticker or name. A directory match does not guarantee currently supported
contracts, which are verified separately when the chain loads.
Use the Call/Put toggle to browse one contract type at a time. Strikes start in
descending order; the strike header reverses the sort. Red bid and green ask
buttons open contract details and timestamps, without submitting orders.
The stock-price divider marks where the displayed price falls between strikes.
BE uses the ask premium for a long option at expiration, excluding fees; % to BE
is the signed percentage change from the displayed stock price. IV, Delta and
Gamma come from the provider snapshot when available; missing values show a dash.
The chain header shows the latest IEX stock trade and its source timestamp, fetched
when the chain loads (not streamed). Green ITM and red OTM labels compare each
contract's strike with that displayed stock price; equal prices show neutral ATM.
These labels describe intrinsic value, not position profit. Stock prices older than
the configured stale threshold are marked "Older price"; their classifications
remain relative to that historical price. If stock data is unavailable, the chain
still loads with neutral N/A labels. DEMO uses a labeled synthetic $100 reference.
The stock endpoint caches prices for 30 seconds across up to 16 symbols and uses
the same provider request spacing, timeout and rate-limit controls.
**Explore sample chain** loads deterministic DEMO data without Alpaca credentials.

Discovery requests active, verified standard contracts from today through 2099-12-31,
explicitly overriding Alpaca's upcoming-weekend default. It paginates with the same
20-page and 20-second bounds, and caches up to 16 symbols for 30 seconds.
The legacy chain API without an expiration still uses its 45-day scope; the UI
always requests one discovered expiration.

API example:

```text
GET /api/v1/options/expirations/AAPL?provider=alpaca
GET /api/v1/options/chains/AAPL?provider=alpaca&expiration=2026-12-02
GET /api/v1/options/chains/DEMO?provider=fixture
```

The default provider remains `fixture` for compatibility and reproducible tests.
Add `expiration=YYYY-MM-DD` to request one listed expiration from either source.

## What the adapter does

- Makes only authenticated GET requests to two fixed official hosts: paper
  contract metadata at `paper-api.alpaca.markets` and market snapshots at
  `data.alpaca.markets`. There are no account/order mutations or trading calls.
- Explicitly requests `feed=indicative`; it never falls back to paid OPRA.
- Paginates both resources and joins contracts by their provider symbol.
- Supports verified standard USD equity/ETF contracts delivering 100 shares.
  Adjusted or unverified deliverables are excluded with a count in warnings.
- Keeps bid/ask quote timestamps separate from last-trade time, volume bar time,
  and open-interest observation date. Missing quotes remain null. Missing quote
  timestamps are flagged and treated as not fresh; trade time is never substituted.
- Uses source `alpaca_indicative`, feed `indicative`, and `is_sample=false`.
  Indicative means derived/modified quotes and delayed trades, not live OPRA BBO.
- Caches up to 16 symbol/expiry snapshots for 30 seconds per app process.
  Source timestamps never change on a cache hit; staleness is reevaluated.
- Spaces outbound requests by at least .35 seconds. A 429 triggers a 60-second
  cooldown. These controls are per process, not a distributed production limiter.
- Caps pagination at 20 pages per resource, 10,000 records, and a 20-second
  request budget with per-call timeouts. It fails explicitly rather than returning
  an unlabeled partial chain. Select a specific expiration if the limit is hit.

`as_of` is the latest available quote timestamp (null if absent), `retrieved_at`
is the fetch time, and `evaluated_at` is the quality-check time. Individual quote
ages can differ. Overnight/weekend quotes may correctly appear stale.

## Errors and testing

Missing credentials, rejected credentials, denied entitlement, rate limits, and
upstream failures return safe 503 messages. Empty contract windows return 404.
No raw upstream body, credentials, or request headers are exposed in responses.

Unit tests use HTTP mocks and test-only credentials. Browser tests mock the Alpaca
response, so CI does not spend live requests. The actual local keys were separately
verified on December 2, 2026: the adapter returned HTTP 200 for AAPL, 1,452 contracts
across 12 expirations, plus 94 contracts when filtered to the nearest expiry.
Counts change as market contracts and data change.

Official references:
- [Latest IEX stock trade](https://docs.alpaca.markets/us/reference/stocklatesttradesingle-1)
- [Asset directory and option attributes](https://docs.alpaca.markets/us/reference/get-v2-assets-1)
- [Option snapshots and indicative feed](https://docs.alpaca.markets/us/reference/optionchain)
- [Paper-account contract metadata](https://docs.alpaca.markets/us/reference/get-options-contracts)
- [Feed limitations](https://docs.alpaca.markets/us/docs/historical-option-data)

Public redistribution/display rights still need review before publishing an app.
