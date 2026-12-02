from dataclasses import replace
from math import exp

import pytest
from scipy.integrate import quad
from scipy.stats import norm

from options_platform.api.routes.pricing import EXAMPLE
from options_platform.domain.pricing import ModelInputs, PricingError, binomial_crr, black_scholes


def inputs(**changes):
    return replace(ModelInputs(100, 100, 1, 0.05, 0, 0.2, True), **changes)


@pytest.mark.parametrize("call,reference", [(True, 10.450583572185565), (False, 5.573526022256971)])
def test_black_scholes_reference(call, reference):
    assert black_scholes(inputs(is_call=call)) == pytest.approx(reference, abs=1e-10)


@pytest.mark.parametrize("call", [True, False])
def test_price_matches_independent_lognormal_quadrature(call):
    p = inputs(rate=-0.02, dividend=0.03, is_call=call)
    sign = 1 if call else -1

    def payoff(z):
        terminal = p.spot * exp(
            (p.rate - p.dividend - p.volatility**2 / 2) * p.time + p.volatility * p.time**0.5 * z
        )
        return max(sign * (terminal - p.strike), 0) * norm.pdf(z) * exp(-p.rate * p.time)

    reference = quad(payoff, -12, 12, epsabs=1e-9)[0]
    assert black_scholes(p) == pytest.approx(reference, abs=1e-7)


# QuantLib 1.44 FdBlackScholesVanillaEngine, 2000 time/space grid points,
# ACT/365F 2026-01-15 to 2027-01-15. See docs/pricing-api.md.
@pytest.mark.parametrize(
    "p,reference",
    [
        (inputs(), 10.45059916050552),
        (inputs(is_call=False), 6.090073638170936),
        (inputs(spot=36, strike=40, rate=0.06, is_call=False), 4.4864520568678135),
        (inputs(dividend=0.08), 6.541867239477901),
        (inputs(rate=-0.02, dividend=0.01, volatility=0.25, is_call=False), 11.577739153374331),
    ],
)
def test_american_against_independent_finite_difference(p, reference):
    assert binomial_crr(p) == pytest.approx(reference, abs=0.015)


def test_tree_converges_to_european_solution():
    p = inputs(dividend=0.02)
    exact = black_scholes(p)
    assert abs(binomial_crr(p, steps=2000, american=False) - exact) < 0.002
    assert abs(binomial_crr(p, steps=2000, american=False) - exact) < abs(
        binomial_crr(p, steps=50, american=False) - exact
    )


def test_american_early_exercise_and_put_call_parity():
    p = inputs(spot=50, is_call=False)
    assert binomial_crr(p) >= max(p.strike - p.spot, black_scholes(p))
    p = inputs(dividend=0.02)
    assert black_scholes(p) - black_scholes(replace(p, is_call=False)) == pytest.approx(
        p.spot * exp(-p.dividend * p.time) - p.strike * exp(-p.rate * p.time)
    )


@pytest.mark.parametrize("model", [black_scholes, binomial_crr])
def test_expiry_and_zero_volatility(model):
    assert model(inputs(time=0, spot=110)) == 10
    assert model(inputs(volatility=0)) == pytest.approx(100 - 100 * exp(-0.05))


def test_zero_vol_american_can_exercise_between_endpoints():
    p = inputs(spot=100, strike=100, time=20, rate=0.1, dividend=0.05, volatility=0)
    assert binomial_crr(p) == pytest.approx(25)
    assert binomial_crr(p) > black_scholes(p)


def test_invalid_tree_probability_is_not_silently_clamped():
    with pytest.raises(PricingError, match="probability"):
        binomial_crr(inputs(volatility=0.00001))


@pytest.mark.parametrize(
    "style,model", [("european", "black_scholes"), ("american", "binomial_crr")]
)
def test_pricing_endpoint_selects_model(client, style, model):
    payload = {**EXAMPLE, "contract": {**EXAMPLE["contract"], "exercise_style": style}}
    response = client.post("/api/v1/options/price", json=payload)
    assert response.status_code == 200
    assert response.json()["model"] == model
    assert response.json()["price"] == pytest.approx(10.45, abs=0.01)


@pytest.mark.parametrize(
    "changes",
    [
        {"spot": -1},
        {"time_to_expiry_years": 2},
        {"time_to_expiry_years": 31},
        {"tree_steps": 2001},
        {"volatility": 6},
        {"risk_free_rate": 2},
        {"valuation_at": "2026-01-15T21:00:00"},
    ],
)
def test_invalid_pricing_requests(client, changes):
    assert client.post("/api/v1/options/price", json={**EXAMPLE, **changes}).status_code == 422
