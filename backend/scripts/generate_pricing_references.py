"""Run: uv run --with QuantLib==1.44 python scripts/generate_pricing_references.py"""

import QuantLib as ql

start, end = ql.Date(15, 1, 2026), ql.Date(15, 1, 2027)
ql.Settings.instance().evaluationDate = start
day_count = ql.Actual365Fixed()
cases = [
    (100, 100, 0.05, 0, 0.2, ql.Option.Call),
    (100, 100, 0.05, 0, 0.2, ql.Option.Put),
    (36, 40, 0.06, 0, 0.2, ql.Option.Put),
    (100, 100, 0.05, 0.08, 0.2, ql.Option.Call),
    (100, 100, -0.02, 0.01, 0.25, ql.Option.Put),
]
for spot, strike, rate, dividend, volatility, kind in cases:
    process = ql.BlackScholesMertonProcess(
        ql.QuoteHandle(ql.SimpleQuote(spot)),
        ql.YieldTermStructureHandle(ql.FlatForward(start, dividend, day_count)),
        ql.YieldTermStructureHandle(ql.FlatForward(start, rate, day_count)),
        ql.BlackVolTermStructureHandle(
            ql.BlackConstantVol(start, ql.NullCalendar(), volatility, day_count)
        ),
    )
    option = ql.VanillaOption(ql.PlainVanillaPayoff(kind, strike), ql.AmericanExercise(start, end))
    option.setPricingEngine(ql.FdBlackScholesVanillaEngine(process, 2000, 2000))
    print((spot, strike, rate, dividend, volatility, kind), option.NPV())
