# Options chain API

`GET /api/v1/options/chains/{symbol}?expiration=YYYY-MM-DD`

The default fixture provider supports `DEMO` (case insensitive), a fictitious
underlying. It returns synthetic American-style calls and puts at strikes 95,
100, and 105, expiring January 15 and February 19, 2027. No real provider or
credentials are used. The pricing endpoint supports these American-style contracts
through a CRR tree; no model price is computed by the chain endpoint itself.

## Response

- `symbol`, `source`, and `is_sample`: identity and provenance.
- `as_of`: frozen snapshot timestamp, December 1, 2026 at 15:00 UTC.
- `evaluated_at`: current request time in UTC used for quality checks.
- `stale_after_seconds`: configured age limit, default 900 seconds.
- `available_expirations`: all expirations in the provider snapshot, even when filtered.
- `quotes`: normalized contracts and quotes, sorted by expiration, strike, then type.
- `warnings`: sample-data notice and a notice if any quotes have quality flags.

Each quote has its own `quoted_at`, `source`, `is_sample`, `is_stale`, and
`quality_flags`. Missing prices/counts are null, never silently replaced by zero.
The fixture deliberately includes missing fields, an older quote, and a crossed
bid/ask pair so data-quality behavior can be inspected manually.

## Quality policy

A quote is stale when `evaluated_at - quoted_at` is **greater than**
`OPTIONS_QUOTE_STALE_AFTER_SECONDS`. Exactly at the threshold is not stale.
Stale quotes remain in the response with `is_stale: true` and `stale_quote`.
The fixed sample will naturally become stale over time; timestamps are never
rewritten to make sample data look current.

Future timestamps receive `future_timestamp` and are not called stale. Missing
bid, ask, last, volume, and open interest each receive a `missing_<field>` flag.
Bid greater than ask receives `crossed_market`. A quote can have multiple flags.
This is an age-based development policy, not an exchange-calendar-aware rule.

## Errors

| Status | Meaning |
| --- | --- |
| 404 | Unknown symbol or requested expiration not in the snapshot |
| 422 | Invalid symbol format or expiration date |
| 503 | Provider unavailable or packaged sample data invalid/unreadable |

## Future provider integration

An optional Alpaca adapter is now available with `provider=alpaca`. See
[setup and behavior](alpaca-setup.md) for credentials, scope, timestamps, caching,
rate controls, and the indicative-feed limitations. `provider=fixture` remains
the default; errors from Alpaca never silently fall back to synthetic data.

Implement `OptionsDataProvider.get_chain(symbol, expiration=None)` and return `ChainSnapshot`.
Raise `SymbolNotFoundError` for an unknown symbol and `ProviderUnavailableError`
for outages, timeouts, or invalid upstream data. Replace the `get_provider`
dependency to wire the adapter. Set provenance and sample indicators honestly.
The service copies quotes before adding quality flags, so shared snapshots are
not mutated. New providers must implement their own request limits and cache policy.
