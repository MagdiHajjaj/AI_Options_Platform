# Vanilla pricing API

`POST /api/v1/options/price` chooses Black–Scholes for European contracts and a
Cox–Ross–Rubinstein tree with early exercise for American contracts. Swagger
includes complete European-call and American-put examples.

Prices are per underlying unit. Multiply by contract multiplier and number of
contracts for gross position value. These are model values, not executable quotes.
Inputs use decimal volatility, continuously compounded rates, and continuous
dividend yield. Discrete cash dividends, fees, and slippage are not part of pricing.

`valuation_at` must have a timezone. `time_to_expiry_years` is an ACT/365F year
fraction to the caller-selected expiry instant. Adding this duration to valuation
time must produce the contract expiration date in UTC. There is no exchange
calendar: callers must supply the correct expiry time; the date is a consistency
check, not an inferred exercise cutoff. Zero time gives intrinsic value.

Supported numerical ranges: spot/strike 0.000001–1 billion, maturity 0–30 years,
rate -1–1, dividend yield 0–1, volatility 0–5. American trees accept 50–2000 steps,
default 1000. Invalid probabilities and overflowing nodes produce 422 rather than
silently changing the requested model. Zero volatility is evaluated deterministically,
including optimal American exercise. Finite-step tree convergence is not guaranteed.

## Numerical validation

European reference call/put: spot=strike=100, T=1, r=.05, q=0, sigma=.2;
prices 10.450583572185565 and 5.573526022256971, tolerance 1e-10. Independent
normal-density quadrature verifies dividend/negative-rate cases to 1e-7.

American references were generated with QuantLib 1.44's
`FdBlackScholesVanillaEngine(process, 2000, 2000)`, flat curves, ACT/365F,
January 15, 2026 to January 15, 2027. The test file records five values, including
dividend calls and negative rates, with an absolute 0.015 per-unit tolerance.
This is independent of the implemented CRR lattice. QuantLib is used to generate
references, not a runtime dependency. Its official example illustrates the model
construction: https://github.com/lballabio/QuantLib-SWIG/blob/master/Python/examples/american-option.py

Tests also cover tree convergence, put-call parity, early exercise, zero time,
zero volatility, invalid requests, and model selection.

## Greeks and implied volatility

Pricing responses include analytical European Greeks or approximate American
finite-difference Greeks. Delta is per unit spot change; gamma is delta change
per unit spot; theta is per calendar day; vega and rho are per one percentage
point of volatility/rate. Multiply each by quantity and multiplier for exposure.
American bumps: spot 1%, volatility min(.001, sigma/2), rate .0001, time
min(1/365, T/2). Gamma in particular is sensitive to lattice alignment. Greeks
are null with a warning at zero time/volatility or unsupported bump boundaries.

`POST /api/v1/options/implied-volatility` accepts the pricing fields with
`market_price` replacing `volatility`. Prices must be per underlying unit. Brent's
bracketed solver returns decimal IV, repriced value, and absolute price residual
(at most 1e-7). Expired contracts, prices outside model bounds, unbracketable
inputs, and non-unique American exercise-bound values return 422. The supported
volatility ceiling is 5 (500%), further bounded by lattice numerical range.
