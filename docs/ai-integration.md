# Accounts and AI research integration

## Architecture

- TypeScript dashboard: two additional tabs, AI builder and Account; Strategy DNA
  also appears in the existing manual strategy workspace.
- FastAPI: structured intent extraction, deterministic strategy search, risk
  explanations and per-account research history.
- SQLite: users, sessions, research and AI usage. Passwords use salted scrypt;
  sessions use random opaque tokens stored as SHA-256 hashes. Browser cookies are
  HttpOnly, SameSite=Strict, with seven-day expiration and Secure in staging or
  production. Research queries are scoped to the authenticated user.
- OpenAI Responses API: optional, server-side, strict JSON Schema for extraction
  and explanations. The model does not select contracts, calculate Greeks or
  calculate losses. The API key is never returned to the browser.
- Existing providers and mathematical engine: retrieve contracts, build validated
  StrategyRequest objects, analyze expiration P&L and calculate model Greeks.

## Research workflow

1. Sign in and open AI builder. Describe your outlook or enter the parameters
   manually. The optional extraction call maps the objective to a ranking preset.
   Review the ticker, starting price, outlook, timing, scenario and budgets.
   Changing the notes alone does not change the ranking.
2. Confirm a ticker, horizon, outlook and maximum modeled USD loss. Available
   capital is an optional second limit. Portfolio value only estimates concentration.
   All candidates have defined risk. Conservative and aggressive preferences
   adjust ranking weights within the same limits.
3. Choose **Within** for a deadline or **Around** for approximate timing. Search
   up to three future expirations nearest the horizon, earlier first on ties.
   Within never searches past the deadline. Market data calls share a 45-second
   budget. Partial results identify skipped dates. DEMO uses December 1, 2026
   and frozen synthetic quotes. The starting price comes from the confirmed
   assumption, the DEMO reference of $100 or the provider.
4. Review family winners and the top six overall. Open any position for quotes,
   score contributions, risk, break-even prices and maximum modeled size.
   The app saves the comparison to the signed-in account. Opening it again
   reads the stored results and restores the confirmed parameters. Rebuilding
   creates a new snapshot. Older, unranked research remains viewable.

## Scenario and eligibility

The builder uses one common price target at each candidate's expiration.
An explicit target price or signed percentage move overrides the automatic
scenario. The reference move is `assumed annual volatility × √(horizon days / 365)`.
Moderate direction uses half the reference move, full direction uses one
reference move, neutral holds price constant and volatile tests both directions
at 1.5 times the reference move. These are editable hypotheses.

Bullish searches compare long calls, bull call spreads and bull put spreads.
Bearish searches compare long puts, bear put spreads and bear call spreads.
Neutral searches compare iron condors. Volatile searches compare long
straddles and strangles. Covered calls and cash-secured puts stay in the
manual workspace because holdings and collateral are unverified.

Each date uses up to 40 strikes per option type, alternating nearest strikes
around spot, targets and both ends of the reference move. Condors use at
most 12 eligible strikes on each side of spot. The search is limited.
Standard USD contracts must have a multiplier of 100, a positive ask and
uncrossed two-sided quotes. Sales require positive bids. Outside DEMO,
synthetic, missing-time and future-dated quotes are excluded.

For real tickers, **Market data → Automatic** (the default `quote_mode` of
`auto`) checks [Alpaca's US market clock](https://docs.alpaca.markets/us/reference/legacyclock)
on each build. It selects fresh quotes while open and the latest historical
snapshot while closed. If the clock fails, only fresh quotes are eligible.
Stale quotes during an open session trigger a warning or an error with a
manual snapshot option. Choose `fresh` or `snapshot` to override the clock.
DEMO always uses its frozen fixture.

The response records `requested_quote_mode` separately from the effective
`quote_mode` and the observed `market_open` flag. Saved results show the original
mode and Eastern timestamps. Rebuilding in Automatic checks the clock again.
Snapshot mode uses indicative prices from the latest available data,
up to four days old, within 30 minutes of the newest stock or option timestamp.
An explicit starting price replaces the stock observation. The app preserves
quoted times and stale flags and labels historical results. It evaluates
future expirations from the research date. This is not a historical backtest.

The engine buys at ask and sells at bid. Each position uses one contract
per leg. It counts exclusions by first failed check, starting with invalid
structures, then the entry-fee-inclusive loss limit, capital limit and
positive scenario profit. Both volatile outcomes must be profitable and the
lower profit drives ranking. For these option-only positions, modeled capital
equals maximum loss. The engine rechecks the largest whole size within both
budgets, capped at 1,000 units. This illustration excludes execution costs
beyond entry fees and any assignment funding requirements.

## Ranking version 1

Each metric receives a percentile from 0 to 100 among eligible positions.
Ties use their midpoint and a single eligible position receives 50 for each
metric. Lower maximum loss, a smaller worst-leg relative bid/ask spread and
a smaller absolute horizon difference score higher. Scenario return on risk
is scenario profit divided by maximum loss. Probability integrates profitable
expiration intervals under the risk-neutral lognormal model using actual days,
assumed volatility, a 5% rate and zero dividend yield.

| Priority | Scenario profit | Return on risk | Probability | Lower loss | Liquidity | Timing |
|---|---:|---:|---:|---:|---:|---:|
| Balanced | 25 | 20 | 20 | 20 | 10 | 5 |
| Lower loss | 10 | 10 | 20 | 45 | 10 | 5 |
| Higher scenario profit | 50 | 25 | 5 | 5 | 10 | 5 |
| Higher modeled probability | 10 | 10 | 55 | 10 | 10 | 5 |

Conservative shifts five percentage points each from profit and return on
risk to lower loss. Aggressive shifts up to ten points from lower loss to
profit. Weighted percentile scores measure relative fit within this search.
They do not estimate success rates. Equal scores favor lower loss, narrower
spreads, earlier expiry, then strategy name and ordered strikes.

### API compatibility

The intent accepts `available_capital`, `target_price`, `expected_move_pct`
(in percentage points), `priority` and `horizon_mode`. Use one target override
at a time. Legacy requests default to balanced ranking and approximate timing.
Legacy risk values `defined_risk` and `unspecified` use balanced weights.
The build response stores version, inputs, targets, dates, exclusions, weights
and candidates in the existing research JSON. Candidate rank is global.
The list contains the top six plus any additional family winners in rank order.
Use the zero-based array index for saved explanations. Each position carries
its own date and quotes. The top-level expiration and days describe the leading
result, falling back to the first searched date or null.

## Strategy DNA

The risk cards explain position-level delta, gamma, theta and vega, computed
using the existing European or American pricing functions. They include
bid/ask spread (when quote data is present), early assignment exposure, capital
estimate and concentration proxy (when portfolio value is supplied). Event risk
is explicitly unknown because no event calendar is connected. The manual
workspace has no quote snapshot, so its liquidity exposure is unknown. All
Greeks use the stated common volatility and model assumptions; they are not
forecasts. AI explanations are optional and may be inaccurate; the underlying
risk cards are authoritative within model limitations.

## API routes (prefix `/api/v1`)

| Method | Path | Purpose | Account required |
|---|---|---|---|
| POST | `/auth/register` | Create account/session | No |
| POST | `/auth/login` | Sign in | No |
| GET | `/auth/me` | Current session | Yes |
| POST | `/auth/logout` | Revoke current session | No |
| POST | `/ai/parse` | Extract structured intent | Yes |
| POST | `/ai/build` | Fetch, calculate, compare, save | Yes |
| POST | `/strategies/dna` | Deterministic manual risk profile | No |
| POST | `/ai/explain` | Explain manual risk profile | Yes |
| POST | `/research/{id}/explain/{candidate_index}` | Explain saved candidate | Yes |
| GET | `/research` | Saved history | Yes |
| POST | `/research/{id}/delete` | Delete owned record | Yes |

## Testing

From backend: `uv run pytest` (includes account isolation, password storage,
login/logout, synthetic risk caps, saved history and mocked OpenAI extraction).
From frontend: `npm ci && npm run build`, then `npm run test:e2e` with Playwright
browser dependencies installed. Live OpenAI/Alpaca integration requires your own
credentials; mocked and synthetic tests do not prove live service availability.

## Before public deployment

This is a local MVP, not a production authentication system or an investment
advisory service. Add managed authentication or verified email/password recovery,
MFA, account deletion, abuse controls on authentication and account registration,
monitoring, privacy disclosures, backups and HTTPS. Add a global API spending
limit; current AI research endpoints share a basic per-user 30/hour limit.
For multi-instance deployments, migrate SQLite to a managed relational database.
Use a same-origin frontend/API deployment, keep secrets server-side, and review
market data licensing, applicable financial regulations and security. The risk
cap is an expiration-model constraint, not a real-world guarantee: slippage,
exit costs, assignment and liquidity can cause additional costs. No orders are
placed. Earnings and dividend event calendars and actual portfolio holdings are
not integrated. Input and risk profile data are sent to OpenAI only when users
explicitly request the corresponding AI action (API requests use store=false).
