from datetime import UTC, timedelta

from options_platform.domain.pricing import ModelInputs, PricingError, binomial_crr, black_scholes
from options_platform.schemas.options import ExerciseStyle, OptionType
from options_platform.schemas.pricing import PricingRequest, PricingResponse


def price_option(request: PricingRequest) -> PricingResponse:
    inputs = ModelInputs(
        spot=request.spot,
        strike=request.contract.strike,
        time=request.time_to_expiry_years,
        rate=request.risk_free_rate,
        dividend=request.dividend_yield,
        volatility=request.volatility,
        is_call=request.contract.option_type == OptionType.CALL,
    )
    # ACT/365F; the caller supplies the expiry time through an explicit year fraction.
    implied_expiry = request.valuation_at.astimezone(UTC) + timedelta(days=365 * inputs.time)
    if implied_expiry.date() != request.contract.expiration:
        raise PricingError(
            "time_to_expiry_years must imply the contract expiration date in UTC using ACT/365F."
        )
    american = request.contract.exercise_style == ExerciseStyle.AMERICAN
    price = binomial_crr(inputs, steps=request.tree_steps) if american else black_scholes(inputs)
    warnings = [
        "Model value using constant volatility, continuously compounded rates, and continuous "
        "dividend yield. Discrete cash dividends and transaction costs are not modeled.",
        "Greeks are not calculated in this release.",
    ]
    if american and inputs.time > 0 and inputs.volatility > 0:
        warnings.append(
            "American price is a finite-step approximation; convergence is not guaranteed."
        )
    return PricingResponse(
        price=price,
        model="binomial_crr" if american else "black_scholes",
        valuation_at=request.valuation_at,
        warnings=warnings,
        tree_steps=request.tree_steps
        if american and inputs.time > 0 and inputs.volatility > 0
        else None,
    )
