from dataclasses import replace

import pytest

from options_platform.api.routes.pricing import EXAMPLE
from options_platform.domain.greeks import american_greeks, european_greeks
from options_platform.domain.implied_volatility import solve_iv
from options_platform.domain.pricing import ModelInputs, PricingError, binomial_crr, black_scholes

P = ModelInputs(100, 100, 1, 0.05, 0, 0.2, True)


def test_european_greeks_reference_and_units():
    result = european_greeks(P)
    assert result == pytest.approx(
        dict(
            delta=0.6368306511756191,
            gamma=0.018762017345846895,
            theta=-0.01757267820941972,
            vega=0.3752403469169379,
            rho=0.5323248154537634,
        ),
        abs=1e-10,
    )


@pytest.mark.parametrize("call", [True, False])
def test_greeks_match_small_independent_price_bumps(call):
    p = replace(P, dividend=0.02, rate=-0.01, is_call=call)
    result = european_greeks(p)
    h = 1e-4
    assert result["delta"] == pytest.approx(
        (black_scholes(replace(p, spot=p.spot + h)) - black_scholes(replace(p, spot=p.spot - h)))
        / (2 * h),
        abs=1e-7,
    )
    assert result["theta"] == pytest.approx(
        (black_scholes(replace(p, time=p.time - h)) - black_scholes(replace(p, time=p.time + h)))
        / (2 * h * 365),
        abs=1e-7,
    )


def test_american_greeks_nondividend_call_approximate_analytic():
    actual, expected = american_greeks(P, 1000), european_greeks(P)
    for key in ("delta", "theta", "vega", "rho"):
        assert actual[key] == pytest.approx(expected[key], abs=0.005)
    assert actual["gamma"] == pytest.approx(expected["gamma"], abs=0.01)


@pytest.mark.parametrize("american", [True, False])
@pytest.mark.parametrize("volatility", [0.1, 0.2, 0.6])
def test_iv_round_trip(american, volatility):
    p = replace(P, volatility=volatility, is_call=False)
    target = binomial_crr(p) if american else black_scholes(p)
    actual, repriced = solve_iv(p, target, american=american, steps=1000)
    assert actual == pytest.approx(volatility, abs=1e-8)
    assert repriced == pytest.approx(target, abs=1e-7)


@pytest.mark.parametrize("target", [0, 101])
def test_unpriceable_market_values(target):
    with pytest.raises(PricingError):
        solve_iv(P, target, american=False, steps=1000)


def test_greeks_and_iv_expiry_behavior():
    p = replace(P, time=0)
    assert european_greeks(p) is None
    assert american_greeks(p, 1000) is None
    with pytest.raises(PricingError, match="expiration"):
        solve_iv(p, 0, american=False, steps=1000)


def test_iv_endpoint_and_greeks(client):
    price = client.post("/api/v1/options/price", json=EXAMPLE).json()
    assert price["greeks"]["delta"] == pytest.approx(0.6368306511756191)
    payload = {k: v for k, v in EXAMPLE.items() if k != "volatility"}
    response = client.post(
        "/api/v1/options/implied-volatility",
        json={
            **payload,
            "market_price": price["price"],
        },
    )
    assert response.status_code == 200
    assert response.json()["implied_volatility"] == pytest.approx(0.2)


def test_american_exercise_bound_is_not_unique_iv():
    p = replace(P, spot=50, is_call=False)
    with pytest.raises(PricingError, match="uniquely"):
        solve_iv(p, 50, american=True, steps=1000)
