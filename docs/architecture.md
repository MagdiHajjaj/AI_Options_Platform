# Project architecture

This repository contains a new platform, with separate backend and frontend apps.

| Path | Responsibility |
| --- | --- |
| `backend/src/options_platform/api/` | HTTP routes, request/response handling |
| `backend/src/options_platform/core/` | Environment configuration and shared infrastructure |
| `backend/src/options_platform/schemas/` | Validated contracts, quotes, and pricing payloads |
| `backend/src/options_platform/providers/` | Fixture and read-only Alpaca indicative adapters |
| `backend/src/options_platform/services/` | Chain quality, pricing orchestration, strategy analysis |
| `backend/src/options_platform/domain/` | Pure pricing, Greeks, IV, payoff, and probability |
| `backend/tests/` | Numerical references, validation, API tests |
| `frontend/` | TypeScript dashboard, charts, generated types, browser tests |
| `docs/` | Architecture and API conventions |

Routes call services, which coordinate providers and pure domain calculations.
Domain calculations must not depend on FastAPI, databases, or network calls.
Future persistence and migrations belong in the backend once storage is needed.
Authentication, portfolio storage, AI tooling, and deployment remain later work.
The frontend renders backend calculations. Comparison snapshots are held in
browser memory for the current session; Vite proxies API requests locally.

## Schema conventions

- Contracts require explicit exercise style, currency, and positive integer multiplier.
  European contracts use Black–Scholes; American contracts use a CRR tree.
- Quotes use timezone-aware timestamps and explicit sample/stale indicators.
  Missing prices and counts remain null; crossed bid/ask markets receive a quality flag.
  The chain service evaluates staleness against the request time and configured threshold.
- Prices and Greeks are per underlying unit. Multiply by contract multiplier and
  position quantity for position totals.
- Rates, dividend yields, and volatility use decimals: `0.20` means 20%.
  Rates are continuously compounded model inputs. Negative rates are permitted.
- Theta is per calendar day; vega and rho are per one percentage point change.
- Pricing requests carry an ACT/365F year fraction and valuation timestamp. The
  implied UTC expiry date must match the contract. No exchange calendar is inferred.
  Strategy simulations use explicitly hypothetical horizons.
- Zero time and volatility have explicit pricing limits. Boundary Greeks may be
  unavailable with warnings. NaN and infinity are rejected.
- Unknown schema fields are rejected to catch caller mistakes.

Health, chains, pricing, IV, strategy templates, analysis, and simulation endpoints
are implemented. OpenAPI is exported for frontend type generation. Strategy maxima
and break-evens come from exact piecewise-linear payoffs, not chart sampling.
Unlimited outcomes use explicit flags and null maxima. Probability of profit
uses risk-neutral lognormal assumptions and is not a real-world forecast.

Alpaca's adapter joins paper-account contract metadata with indicative snapshots,
using bounded per-process caching and request controls. The fixture adapter makes
no external calls. Keys stay in backend secret settings. Public data-display rights
and full real-time entitlements remain separate deployment requirements.
AI integrations should call deterministic services.
