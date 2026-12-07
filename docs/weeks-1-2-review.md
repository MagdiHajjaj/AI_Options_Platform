# Weeks 1–2 local MVP review

This is the fresh-project revision: data and analysis run on fixtures because
there was no base platform or licensed provider account. This milestone is for
local review before publication.

## Implemented

Week 1: project structure, configuration, sample chains, provider interface,
quote quality, European/American pricing, five Greeks, implied volatility,
typed APIs, independent numerical references, and edge-case tests.

Week 2: nine strategies, validated legs/holdings/collateral, exact expiration
P&L, entry fees, break-evens, maximum outcomes/unlimited flags, capital estimates,
risk/reward, scenario simulation, model-based probability of profit, responsive
dashboard, and four comparison snapshots with independent saved assumptions.

## Manual review

1. Start both servers using the root README. Open the dashboard on port 5173.
2. The default is Long Call: unlimited profit potential, $500 max loss, $105 break-even.
   Select Iron Condor for the following comparison demo: $200 max profit, $300 max loss,
   $93/$107 break-evens.
3. Change the first premium from 1 to 1.5 and analyze: profit becomes $150,
   loss $350. Save it, switch strategy, and save a second comparison.
4. The What-if view starts at expiration with no sliders. Enter a test stock price
   or hover/touch the chart to inspect profit/loss. With the default Long Call,
   a $110 test price gives $500 profit. Focus the chart and use arrow keys for
   keyboard exploration; Escape dismisses the tooltip. Choose Before expiration
   to reveal days remaining and volatility; rates and dividends are under Advanced
   assumptions. Set days remaining to zero to return to the expiration payoff.
   Before-expiration hover values interpolate the displayed model curve and are
   labeled approximate. Hovering does not submit calculations or change inputs.
5. Covered Call requires 100 shares per standard short contract. Cash Secured
   Put must reject cash below full strike collateral plus entry fees.
6. Pricing lab default European call: about $10.45058 per share, delta .63683,
   vega .37524 per volatility percentage point. IV at price 10.4505835722 is 20%.
   An American put with the same remaining inputs costs about $6.09.
7. Market data: DEMO returns 12 quotes; 2027-01-15 returns six. Inspect sample,
   missing-field, stale, and crossed-market flags. UNKNOWN returns an error.
8. Narrow the browser: forms and tables remain usable; the chart adapts its
   dimensions and tick count to preserve readable labels.

## Validation and remaining dependencies

100 backend tests cover numerical references/properties, schema validation, and
API behavior. Six browser tests cover all strategies, comparisons, pricing/IV,
filtering, invalid inputs, responsive layout, and API recovery. Frontend production
and backend package builds are checked. No test claims live provider verification.

Update, December 2: an optional Alpaca indicative adapter is connected and verified
with local paper-account credentials. It includes bounded caching and rate controls.
See [Alpaca setup](alpaca-setup.md). Full real-time OPRA and public display licensing
remain open against the original live-data requirement. No subscription has been
purchased; no credentials are needed to review the fixture-based MVP.

Provider selection must account for analytics usage rights. Tradier, for example,
states that its feed is for trading through Tradier, rather than standalone
research/analytics applications: https://docs.tradier.com/brokerage-api/market-data

Known limits: continuous dividends only; approximate American lattice/Greeks;
no exchange calendar, early-assignment paths, exit costs, broker margin, or
real-world probability estimate. Accounts, persistence, AI, orders, and deployment
remain later milestones.
