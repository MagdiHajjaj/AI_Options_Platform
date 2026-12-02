from datetime import UTC, timedelta

from options_platform.domain.greeks import american_greeks, european_greeks
from options_platform.domain.implied_volatility import solve_iv
from options_platform.domain.pricing import ModelInputs, PricingError, binomial_crr, black_scholes
from options_platform.schemas.options import ExerciseStyle, OptionType
from options_platform.schemas.pricing import (
    ImpliedVolatilityRequest,
    ImpliedVolatilityResponse,
    PricingRequest,
    PricingResponse,
)


def model_inputs(request: PricingRequest) -> ModelInputs:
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
    return inputs


def price_option(request: PricingRequest) -> PricingResponse:
    inputs = model_inputs(request)
    american = request.contract.exercise_style == ExerciseStyle.AMERICAN
    price = binomial_crr(inputs, steps=request.tree_steps) if american else black_scholes(inputs)
    warnings = [
        "Model value using constant volatility, continuously compounded rates, and continuous "
        "dividend yield. Discrete cash dividends and transaction costs are not modeled.",
    ]
    if american and inputs.time > 0 and inputs.volatility > 0:
        warnings.append(
            "American price is a finite-step approximation; convergence is not guaranteed."
        )
    greeks = american_greeks(inputs, request.tree_steps) if american else european_greeks(inputs)
    if greeks is None:
        warnings.append("Greeks unavailable at this boundary or with these numerical bumps.")
    elif american:
        warnings.append(
            "American Greeks use finite differences and can be noisy near exercise boundaries."
        )
    return PricingResponse(
        price=price,
        model="binomial_crr" if american else "black_scholes",
        valuation_at=request.valuation_at,
        warnings=warnings,
        greeks=greeks,
        tree_steps=request.tree_steps
        if american and inputs.time > 0 and inputs.volatility > 0
        else None,
    )


def implied_volatility(request: ImpliedVolatilityRequest) -> ImpliedVolatilityResponse:
    inputs = model_inputs(
        PricingRequest(**request.model_dump(exclude={"market_price"}), volatility=0)
    )
    american = request.contract.exercise_style == ExerciseStyle.AMERICAN
    volatility, repriced = solve_iv(
        inputs,
        request.market_price,
        american=american,
        steps=request.tree_steps,
    )
    return ImpliedVolatilityResponse(
        implied_volatility=volatility,
        repriced_value=repriced,
        absolute_error=abs(repriced - request.market_price),
        model="binomial_crr" if american else "black_scholes",
        warnings=["IV is model-dependent; American IV also depends on tree resolution."],
    )
