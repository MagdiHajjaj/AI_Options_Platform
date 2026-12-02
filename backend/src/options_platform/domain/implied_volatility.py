from dataclasses import replace
from math import log, sqrt

from scipy.optimize import brentq

from options_platform.domain.pricing import ModelInputs, PricingError, binomial_crr, black_scholes


def solve_iv(p: ModelInputs, target: float, *, american: bool, steps: int) -> tuple[float, float]:
    if p.time == 0:
        raise PricingError("Implied volatility is undefined at expiration.")

    def value(vol):
        adjusted = replace(p, volatility=vol)
        return binomial_crr(adjusted, steps=steps) if american else black_scholes(adjusted)

    floor = value(0)
    if target < floor - 1e-7:
        raise PricingError("Market price is below the model's zero-volatility lower bound.")
    if abs(target - floor) <= 1e-7:
        if american:
            raise PricingError(
                "IV is not uniquely identifiable at the American exercise lower bound."
            )
        return 0.0, floor
    lower = (
        max(1e-9, abs(p.rate - p.dividend) * sqrt(p.time / steps) * (1 + 1e-8))
        if american
        else 1e-9
    )
    upper = min(5.0, (699 - log(p.spot)) / sqrt(p.time * steps)) if american else 5.0
    if lower >= upper or target < value(lower) or target > value(upper):
        raise PricingError(
            "Market price cannot be bracketed within the supported volatility range."
        )
    try:
        volatility = brentq(lambda v: value(v) - target, lower, upper, xtol=1e-12, maxiter=100)
    except (ValueError, RuntimeError) as exc:
        raise PricingError("Implied volatility solver did not converge.") from exc
    repriced = value(volatility)
    if abs(repriced - target) > 1e-7:
        raise PricingError("Implied volatility residual exceeds the 1e-7 price tolerance.")
    return volatility, repriced
