"""Vanilla option prices with constant rates, volatility, and continuous yield."""

from dataclasses import dataclass
from math import exp, expm1, isfinite, log, sqrt

import numpy as np
from scipy.special import ndtr


class PricingError(ValueError):
    """Inputs cannot be priced reliably within the supported model limits."""


@dataclass(frozen=True)
class ModelInputs:
    spot: float
    strike: float
    time: float
    rate: float
    dividend: float
    volatility: float
    is_call: bool

    def __post_init__(self):
        values = (self.spot, self.strike, self.time, self.rate, self.dividend, self.volatility)
        if not all(isfinite(v) for v in values):
            raise PricingError("Model inputs must be finite.")
        if not (1e-6 <= self.spot <= 1e9 and 1e-6 <= self.strike <= 1e9):
            raise PricingError("Spot and strike must be between 0.000001 and 1 billion.")
        if not (0 <= self.time <= 30 and -1 <= self.rate <= 1):
            raise PricingError("Supported maturity is 0–30 years and rate is -1 to 1.")
        if not (0 <= self.dividend <= 1 and 0 <= self.volatility <= 5):
            raise PricingError("Supported dividend yield is 0–1 and volatility is 0–5.")


def deterministic_price(p: ModelInputs, *, american: bool) -> float:
    """Exact zero-volatility payoff, optimized over exercise times if American."""
    times = [p.time]
    if american:
        times.append(0.0)
        if p.rate > 0 and p.dividend > 0 and p.rate != p.dividend:
            critical = log(p.dividend * p.spot / (p.rate * p.strike)) / (p.dividend - p.rate)
            if 0 < critical < p.time:
                times.append(critical)
    sign = 1 if p.is_call else -1
    return max(
        0.0,
        *(sign * (p.spot * exp(-p.dividend * t) - p.strike * exp(-p.rate * t)) for t in times),
    )


def black_scholes(p: ModelInputs) -> float:
    if p.time == 0 or p.volatility == 0:
        return deterministic_price(p, american=False)
    sigma_t = p.volatility * sqrt(p.time)
    if sigma_t == 0:
        raise PricingError("Volatility-time product is below numerical precision.")
    d1 = (log(p.spot / p.strike) + (p.rate - p.dividend) * p.time) / sigma_t + sigma_t / 2
    d2 = d1 - sigma_t
    sign = 1 if p.is_call else -1
    value = sign * (
        p.spot * exp(-p.dividend * p.time) * ndtr(sign * d1)
        - p.strike * exp(-p.rate * p.time) * ndtr(sign * d2)
    )
    return max(float(value), 0.0)


def binomial_crr(p: ModelInputs, *, steps: int = 1000, american: bool = True) -> float:
    if not isinstance(steps, int) or isinstance(steps, bool) or not 50 <= steps <= 2000:
        raise PricingError("Tree steps must be an integer between 50 and 2000.")
    if p.time == 0 or p.volatility == 0:
        return deterministic_price(p, american=american)
    dt = p.time / steps
    jump = p.volatility * sqrt(dt)
    if jump == 0:
        raise PricingError("Tree jump is below numerical precision.")
    drift = (p.rate - p.dividend) * dt
    if abs(drift) > jump:
        raise PricingError(
            "CRR probability is invalid at this step count. Increase tree_steps (up to 2000) "
            "or use different model inputs; no price was approximated."
        )
    probability = expm1(drift + jump) / expm1(2 * jump)
    discount = exp(-p.rate * dt)
    sign = 1 if p.is_call else -1
    indices = np.arange(steps + 1)
    # Avoid overflow in extreme lattice nodes; fail explicitly instead of returning NaN.
    if log(p.spot) + steps * jump > 700:
        raise PricingError("Tree nodes exceed the supported numerical range.")
    spots = p.spot * np.exp((2 * indices - steps) * jump)
    values = np.maximum(sign * (spots - p.strike), 0.0)
    for level in range(steps - 1, -1, -1):
        values = discount * (probability * values[1:] + (1 - probability) * values[:-1])
        if american:
            spots = p.spot * np.exp((2 * indices[: level + 1] - level) * jump)
            values = np.maximum(values, sign * (spots - p.strike))
    result = float(values[0])
    if not isfinite(result):
        raise PricingError("Price exceeds the supported numerical range.")
    return max(result, 0.0)
