# Strategy builder and simulation

`GET /api/v1/strategies/templates` returns eleven editable synthetic presets including
long call, long put, covered call, cash-secured put, bull call spread, bear put
spread, bull put spread, bear call spread, iron condor, long straddle and long strangle.

The [bull put spread](https://www.optionseducation.org/strategies/all-strategies/bull-put-spread-credit-put-spread)
buys the lower strike and sells the higher strike. The
[bear call spread](https://www.optionseducation.org/strategies/all-strategies/bear-call-spread-credit-call-spread)
sells the lower strike and buys the higher strike. Both templates require a
positive entry credit smaller than the difference between strikes before fees.

`POST /api/v1/strategies/analyze` accepts a preset-shaped request with option
legs, entry premiums, contract quantities, stock holdings, cash, and entry fees.
It validates each strategy's option types, directions, strike ordering, and
balanced quantities. All legs share underlying, expiration, exercise style,
currency, and multiplier. Covered calls require enough shares; cash-secured puts
require the full strike collateral plus entry fees.

The engine calculates exact piecewise-linear expiration P&L over nonnegative
stock prices. It finds break-even roots and flat zero-profit intervals and tests
the tail slope for unlimited outcomes. A null maximum is accompanied by an
explicit unlimited flag; never interpret null as zero. Prices in the response
are total position amounts including all quantities and multipliers.

Net premium is positive for a debit and negative for a credit. Fees are charged
per contract once at entry, with an optional stock entry fee. Exit fees,
slippage, financing, stock dividends, and early assignment cash flows are excluded.
Capital is maximum loss for defined-risk option positions, gross stock entry
cost for covered calls, or gross strike cash collateral for secured puts, with
fees included. It is not a broker margin quote. Risk/reward is max profit divided
by max loss; null means an unlimited outcome or zero loss denominator.

## Scenario analysis

`POST /api/v1/strategies/simulate` wraps the strategy with spot, volatility, rate,
continuous dividend yield, initial time to expiry, and elapsed time. The remaining
horizon prices each option with its exercise-style model. A grid returns the
position's pre-expiry mark-to-model P&L. At zero remaining time it becomes exact
expiration P&L. The original premiums and entry fees stay fixed as scenarios change.

The scenario horizon is hypothetical and does not infer an exchange calendar.
American scenario prices use 50–500 tree steps (default 200); API point counts are
bounded to 11–101 before adding strikes and break-even points. Unsupported tree
parameters return 422. No stochastic exercise/assignment path is simulated.

Probability of profit integrates the positive expiration P&L intervals under a
risk-neutral lognormal distribution conditional on scenario spot and remaining
time. Drift is rate minus dividend yield. This is not a real-world forecast or
guarantee. At zero volatility/time it evaluates the deterministic terminal price.

## Validation

Hand-calculated cases cover all eleven presets. Additional tests check fees,
nonstandard multipliers, quantities, collateral, malformed spreads, unlimited
tails, zero-profit intervals, and analytical profit probabilities. Expiration
simulations must match the exact payoff at every plotted stock price.

Strategy definitions were checked against the Options Industry Council's
educational catalog: https://www.optionseducation.org/strategies/all-strategies-en
