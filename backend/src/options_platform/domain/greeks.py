from dataclasses import replace
from math import exp, isfinite, log, pi, sqrt

from scipy.special import ndtr

from options_platform.domain.pricing import ModelInputs, PricingError, binomial_crr


def european_greeks(p: ModelInputs) -> dict[str, float] | None:
    if p.time == 0 or p.volatility == 0:
        return None
    root_t = sqrt(p.time)
    d1 = (log(p.spot / p.strike) + (p.rate - p.dividend + p.volatility**2 / 2) * p.time) / (
        p.volatility * root_t
    )
    d2 = d1 - p.volatility * root_t
    density = exp(-d1 * d1 / 2) / sqrt(2 * pi)
    dq, dr = exp(-p.dividend * p.time), exp(-p.rate * p.time)
    sign = 1 if p.is_call else -1
    result = dict(
        delta=sign * dq * ndtr(sign * d1),
        gamma=dq * density / (p.spot * p.volatility * root_t),
        theta=(
            -p.spot * dq * density * p.volatility / (2 * root_t)
            - sign * p.rate * p.strike * dr * ndtr(sign * d2)
            + sign * p.dividend * p.spot * dq * ndtr(sign * d1)
        )
        / 365,
        vega=p.spot * dq * density * root_t / 100,
        rho=sign * p.strike * p.time * dr * ndtr(sign * d2) / 100,
    )
    return result if all(isfinite(v) for v in result.values()) else None


def american_greeks(p: ModelInputs, steps: int) -> dict[str, float] | None:
    if p.time == 0 or p.volatility == 0:
        return None

    def price(**kwargs):
        return binomial_crr(replace(p, **kwargs), steps=steps)

    # Wider spot bump smooths lattice strike-alignment noise; values remain approximations.
    ds, dv, dr, dt = p.spot * 0.01, min(0.001, p.volatility / 2), 0.0001, min(1 / 365, p.time / 2)
    try:
        up, down, base = price(spot=p.spot + ds), price(spot=p.spot - ds), price()
        result = dict(
            delta=(up - down) / (2 * ds),
            gamma=(up - 2 * base + down) / (ds * ds),
            vega=(price(volatility=p.volatility + dv) - price(volatility=p.volatility - dv))
            / (2 * dv * 100),
            rho=(price(rate=p.rate + dr) - price(rate=p.rate - dr)) / (2 * dr * 100),
            theta=(price(time=p.time - dt) - price(time=p.time + dt)) / (2 * dt * 365),
        )
        return result if all(isfinite(v) for v in result.values()) else None
    except (PricingError, ZeroDivisionError, OverflowError):
        return None
