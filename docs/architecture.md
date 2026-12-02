# Project architecture

This repository contains a new platform, with separate backend and frontend apps.

| Path | Responsibility |
| --- | --- |
| `backend/src/options_platform/api/` | HTTP routes, request/response handling |
| `backend/src/options_platform/core/` | Environment configuration and shared infrastructure |
| `backend/src/options_platform/schemas/` | Validated contracts, quotes, and pricing payloads |
| `backend/src/options_platform/providers/` | Provider protocol, fixture adapter, packaged synthetic data |
| `backend/src/options_platform/services/` | Chain filtering and data-quality evaluation |
| `backend/src/options_platform/domain/` | Future pure pricing, Greeks, and strategy calculations |
| `backend/tests/` | API and validation tests; later numerical reference tests |
| `frontend/` | Future dashboard application |
| `docs/` | Architecture and API conventions |

Routes call services, which coordinate providers and, later, pure domain calculations.
Domain calculations must not depend on FastAPI, databases, or network calls.
Future persistence and migrations belong in the backend once storage is needed.
Authentication, portfolio storage, AI tooling, deployment, and the frontend are
not implemented in this foundation.

## Schema conventions

- Contracts require explicit exercise style, currency, and positive integer multiplier.
  Representing an American contract does not imply the pricing engine supports it.
- Quotes use timezone-aware timestamps and explicit sample/stale indicators.
  Missing prices and counts remain null; crossed bid/ask markets receive a quality flag.
  The chain service evaluates staleness against the request time and configured threshold.
- Prices and Greeks are per underlying unit. Multiply by contract multiplier and
  position quantity for position totals.
- Rates, dividend yields, and volatility use decimals: `0.20` means 20%.
  Rates are continuously compounded model inputs. Negative rates are permitted.
- Theta is per calendar day; vega and rho are per one percentage point change.
- Pricing requests carry an explicit year fraction and valuation timestamp.
  The future service must validate that the year fraction matches the contract's
  market-specific expiry instant and chosen day-count convention. A calendar date
  alone does not define an expiry instant. No calendar calculation exists yet.
- Zero time and zero volatility are accepted schema inputs; the future engine must
  implement their limiting cases. NaN and infinity are rejected.
- Unknown schema fields are rejected to catch caller mistakes.

Health and sample options chain endpoints are implemented. Pricing schemas are Python contracts
until pricing routes are added; they are not yet exposed as OpenAPI endpoints.
