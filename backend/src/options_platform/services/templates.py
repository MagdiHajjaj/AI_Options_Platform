from options_platform.schemas.strategies import StrategyRequest


def strategy_templates() -> list[dict]:
    specs = {
        "long_call": [("call", 100, "buy", 5)],
        "long_put": [("put", 100, "buy", 4)],
        "covered_call": [("call", 105, "sell", 3)],
        "cash_secured_put": [("put", 95, "sell", 2)],
        "bull_call_spread": [("call", 100, "buy", 5), ("call", 110, "sell", 2)],
        "bear_put_spread": [("put", 100, "sell", 5), ("put", 110, "buy", 12)],
        "bull_put_spread": [("put", 95, "buy", 2), ("put", 100, "sell", 4)],
        "bear_call_spread": [("call", 100, "sell", 5), ("call", 105, "buy", 3)],
        "iron_condor": [
            ("put", 90, "buy", 1),
            ("put", 95, "sell", 2),
            ("call", 105, "sell", 2),
            ("call", 110, "buy", 1),
        ],
        "straddle": [("call", 100, "buy", 5), ("put", 100, "buy", 4)],
        "strangle": [("put", 95, "buy", 2), ("call", 105, "buy", 3)],
    }
    result = []
    for kind, legs in specs.items():
        request = StrategyRequest(
            kind=kind,
            legs=[
                dict(
                    contract=dict(
                        underlying="DEMO",
                        expiration="2027-01-15",
                        strike=strike,
                        option_type=option_type,
                        exercise_style="american",
                        currency="USD",
                        multiplier=100,
                    ),
                    side=side,
                    quantity=1,
                    premium=premium,
                )
                for option_type, strike, side, premium in legs
            ],
            stock_shares=100 if kind == "covered_call" else 0,
            stock_entry_price=100 if kind == "covered_call" else 0,
            cash_available=10000 if kind == "cash_secured_put" else 0,
        )
        result.append(
            dict(name=kind.replace("_", " ").title(), request=request.model_dump(mode="json"))
        )
    return result
