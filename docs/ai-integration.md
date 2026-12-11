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

1. Create an account, sign in and open AI builder.
2. Enter a research prompt or fill the parameters manually. The extraction call
   returns a ticker, scenario price, outlook, horizon, loss cap, risk preference
   and objective. Missing values are not silently filled by the model.
3. Confirm or edit the inputs. A ticker, horizon, directional/volatility outlook,
   and USD loss cap are required. Defined risk is enforced for every candidate.
4. Fetch the nearest listed expiration and evaluate up to ten strikes of each
   option type nearest the spot price. The search supports long calls, long puts,
   bull call spreads, bear put spreads, iron condors, long straddles and strangles.
   Covered calls and cash-secured puts remain in the manual workspace because the
   AI builder does not assume stock holdings or cash collateral.
5. Buy at quoted ask and sell at quoted bid; exclude crossed/missing two-sided
   quotes, stale live quotes, nonstandard multipliers and non-USD contracts.
   Frozen synthetic quotes are allowed only for DEMO and are labeled. DEMO uses
   its December 1, 2026 reference date. The actual selected expiry is displayed.
6. Use the existing engine to enforce the loss cap, including supplied entry
   fees, for one contract per leg. Compare up to six eligible candidates, with
   diversity by strategy type then proximity of strikes. This is not a ranking by
   expected profit, and moderately bullish/bullish currently use the same search
   family. The objective is recorded but is not an optimization function.
7. Save the result automatically. Account > Saved research allows viewing and
   deleting up to the 50 most recent entries. AI explanations on saved candidates
   use the stored deterministic DNA, not a newly generated quote snapshot.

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
