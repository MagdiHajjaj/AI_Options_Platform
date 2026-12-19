from copy import deepcopy
from math import log, sqrt

import pytest
from scipy.special import ndtr

from options_platform.domain.strategies import (
    PayoffLeg,
    Position,
    expiry_pnl,
    payoff_metrics,
    probability_of_profit,
)
from options_platform.schemas.strategies import SimulationRequest, StrategyRequest
from options_platform.services.strategies import analyze_strategy, position_from, simulate_strategy
from options_platform.services.templates import strategy_templates

TEMPLATES = {item["request"]["kind"]: item["request"] for item in strategy_templates()}


@pytest.mark.parametrize(
    "kind,profit,loss,breaks",
    [
        ("long_call", None, 500, [105]),
        ("long_put", 9600, 400, [96]),
        ("covered_call", 800, 9700, [97]),
        ("cash_secured_put", 200, 9300, [93]),
        ("bull_call_spread", 700, 300, [103]),
        ("bear_put_spread", 300, 700, [103]),
        ("bull_put_spread", 200, 300, [98]),
        ("bear_call_spread", 200, 300, [102]),
        ("iron_condor", 200, 300, [93, 107]),
        ("straddle", None, 900, [91, 109]),
        ("strangle", None, 500, [90, 110]),
    ],
)
def test_hand_calculated_reference_strategies(kind, profit, loss, breaks):
    result = analyze_strategy(StrategyRequest(**TEMPLATES[kind]))
    assert result.max_profit == profit
    assert result.max_loss == loss
    assert result.unlimited_profit is (profit is None)
    assert result.unlimited_loss is False
    assert result.break_even_points == pytest.approx(breaks)
    position = position_from(StrategyRequest(**TEMPLATES[kind]))
    for root in breaks:
        assert expiry_pnl(position, root) == pytest.approx(0)


@pytest.mark.parametrize("kind", ["bull_put_spread", "bear_call_spread"])
def test_credit_spread_rejects_debit_or_excess_credit(kind):
    data = deepcopy(TEMPLATES[kind])
    short = next(leg for leg in data["legs"] if leg["side"] == "sell")
    for premium in (0, 12):
        short["premium"] = premium
        with pytest.raises(ValueError, match="Credit must be positive"):
            StrategyRequest(**data)


def test_quantities_multipliers_and_fees():
    data = deepcopy(TEMPLATES["bull_call_spread"])
    for leg in data["legs"]:
        leg["quantity"] = 3
        leg["contract"]["multiplier"] = 10
    data["fee_per_contract"] = 1
    result = analyze_strategy(StrategyRequest(**data))
    assert result.total_fees == 6
    assert result.net_premium == 90
    assert result.max_loss == 96
    assert result.max_profit == 204
    assert result.break_even_points == pytest.approx([103.2])


def test_covered_stock_and_cash_collateral():
    covered = analyze_strategy(StrategyRequest(**TEMPLATES["covered_call"]))
    secured = analyze_strategy(StrategyRequest(**TEMPLATES["cash_secured_put"]))
    assert covered.capital_required == 10000
    assert secured.collateral_required == 9500
    assert secured.capital_required == 9500


@pytest.mark.parametrize(
    "kind,change",
    [
        ("covered_call", {"stock_shares": 99}),
        ("cash_secured_put", {"cash_available": 9499}),
        ("long_call", {"stock_shares": 100}),
    ],
)
def test_invalid_holdings(client, kind, change):
    response = client.post("/api/v1/strategies/analyze", json={**TEMPLATES[kind], **change})
    assert response.status_code == 422


@pytest.mark.parametrize("mutation", ["side", "quantity", "expiration", "strike", "symbol"])
def test_malformed_spreads(client, mutation):
    data = deepcopy(TEMPLATES["bull_call_spread"])
    leg = data["legs"][1]
    if mutation == "side":
        leg["side"] = "buy"
    if mutation == "quantity":
        leg["quantity"] = 2
    if mutation == "expiration":
        leg["contract"]["expiration"] = "2027-02-19"
    if mutation == "strike":
        leg["contract"]["strike"] = 100
    if mutation == "symbol":
        leg["contract"]["underlying"] = "OTHER"
    assert client.post("/api/v1/strategies/analyze", json=data).status_code == 422


def test_unlimited_loss_and_flat_break_even_interval_in_generic_payoff_engine():
    naked = Position((PayoffLeg(100, True, -100, 5),))
    assert payoff_metrics(naked)["unlimited_loss"] is True
    assert payoff_metrics(naked)["max_loss"] is None
    free = Position((PayoffLeg(100, True, 100, 0),))
    assert payoff_metrics(free)["break_even_intervals"] == [dict(lower=0, upper=100)]


def test_probability_matches_analytic_call_threshold():
    position = position_from(StrategyRequest(**TEMPLATES["long_call"]))
    expected = 1 - ndtr((log(105 / 100) - (0.05 - 0.2**2 / 2)) / 0.2)
    assert probability_of_profit(position, 100, 1, 0.05, 0, 0.2) == pytest.approx(expected)


def test_condor_probability_is_between_both_break_even_points():
    position = position_from(StrategyRequest(**TEMPLATES["iron_condor"]))

    def cdf(s):
        return ndtr((log(s / 100) - (0.05 - 0.2**2 / 2) * 0.5) / (0.2 * sqrt(0.5)))

    assert probability_of_profit(position, 100, 0.5, 0.05, 0, 0.2) == pytest.approx(
        cdf(107) - cdf(93)
    )
    assert probability_of_profit(position, 100, 0, 0.05, 0, 0.2) == 1
    assert probability_of_profit(position, 80, 0, 0.05, 0, 0.2) == 0


def simulation(kind="bull_call_spread", **changes):
    return SimulationRequest(
        strategy=TEMPLATES[kind],
        spot=100,
        time_to_expiry_years=0.5,
        volatility=0.2,
        risk_free_rate=0.05,
        points=11,
        **changes,
    )


def test_expiration_scenario_matches_exact_payoff():
    request = simulation(elapsed_years=0.5)
    result = simulate_strategy(request)
    position = position_from(request.strategy)
    assert all(
        point.pnl == pytest.approx(expiry_pnl(position, point.stock_price))
        for point in result.scenario
    )


def test_preexpiry_has_time_value_and_probability_bounds():
    result = simulate_strategy(simulation("long_call"))
    assert result.scenario_pnl > -500
    assert 0 <= result.probability_of_profit <= 1
    assert result.remaining_years == 0.5


def test_strategy_endpoints(client):
    response = client.get("/api/v1/strategies/templates")
    assert len(response.json()) == 11
    for request in TEMPLATES.values():
        assert client.post("/api/v1/strategies/analyze", json=request).status_code == 200
    response = client.post("/api/v1/strategies/simulate", json=simulation().model_dump(mode="json"))
    assert response.status_code == 200
    assert response.json()["probability_measure"] == "risk_neutral_lognormal"


def test_invalid_simulation_horizon(client):
    data = simulation().model_dump(mode="json")
    data["elapsed_years"] = 1
    assert client.post("/api/v1/strategies/simulate", json=data).status_code == 422
