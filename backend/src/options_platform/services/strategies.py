from options_platform.domain.pricing import ModelInputs, binomial_crr, black_scholes
from options_platform.domain.strategies import (
    PayoffLeg,
    Position,
    expiry_pnl,
    payoff_metrics,
    price_grid,
    probability_of_profit,
)
from options_platform.schemas.strategies import (
    SimulationRequest,
    SimulationResponse,
    StrategyAnalysis,
    StrategyRequest,
)


def position_from(request: StrategyRequest) -> Position:
    return Position(
        legs=tuple(
            PayoffLeg(
                strike=leg.contract.strike,
                is_call=leg.contract.option_type == "call",
                units=leg.quantity * leg.contract.multiplier * (1 if leg.side == "buy" else -1),
                premium=leg.premium,
            )
            for leg in request.legs
        ),
        shares=request.stock_shares,
        stock_entry=request.stock_entry_price,
        fees=sum(leg.quantity for leg in request.legs) * request.fee_per_contract
        + request.stock_fee,
    )


def analyze_strategy(request: StrategyRequest) -> StrategyAnalysis:
    position = position_from(request)
    metrics = payoff_metrics(position)
    collateral = 0.0
    if request.kind == "cash_secured_put":
        leg = request.legs[0]
        collateral = leg.contract.strike * leg.quantity * leg.contract.multiplier
        capital = collateral + position.fees
    elif request.kind == "covered_call":
        capital = request.stock_shares * request.stock_entry_price + position.fees
    else:
        capital = metrics["max_loss"] or 0.0
    return StrategyAnalysis(
        kind=request.kind,
        currency=request.legs[0].contract.currency,
        net_premium=sum(leg.units * leg.premium for leg in position.legs),
        total_fees=position.fees,
        **metrics,
        capital_required=capital,
        collateral_required=collateral,
        risk_reward_ratio=(
            metrics["max_profit"] / metrics["max_loss"]
            if metrics["max_loss"] and metrics["max_profit"] is not None
            else None
        ),
        payoff=[dict(stock_price=s, pnl=expiry_pnl(position, s)) for s in price_grid(position)],
        warnings=[
            "Expiration P&L includes entry premiums and fees; excludes exit fees, slippage, "
            "financing, dividends received on stock, and early assignment cash flows.",
            "Capital is a conservative strategy estimate, not broker margin. Covered stock uses "
            "entry cost; cash-secured puts reserve full strike collateral plus fees.",
        ],
    )


def simulate_strategy(request: SimulationRequest) -> SimulationResponse:
    position = position_from(request.strategy)
    remaining = request.time_to_expiry_years - request.elapsed_years

    def pnl(spot):
        if remaining == 0:
            return expiry_pnl(position, spot)
        result = position.shares * (spot - position.stock_entry) - position.fees
        for leg, spec in zip(position.legs, request.strategy.legs):
            if spot == 0:
                # Absorbing zero stock limit; American puts may exercise immediately.
                from math import exp

                value = 0 if leg.is_call else leg.strike * exp(-request.risk_free_rate * remaining)
                if not leg.is_call and spec.contract.exercise_style == "american":
                    value = max(leg.strike, value)
            else:
                inputs = ModelInputs(
                    spot,
                    leg.strike,
                    remaining,
                    request.risk_free_rate,
                    request.dividend_yield,
                    request.volatility,
                    leg.is_call,
                )
                value = (
                    binomial_crr(inputs, steps=request.tree_steps)
                    if spec.contract.exercise_style == "american"
                    else black_scholes(inputs)
                )
            result += leg.units * (value - leg.premium)
        return result

    # Validate numerical limits even if every scenario is at expiration.
    ModelInputs(
        request.spot,
        position.legs[0].strike,
        request.time_to_expiry_years,
        request.risk_free_rate,
        request.dividend_yield,
        request.volatility,
        True,
    )
    grid = price_grid(position, request.spot, request.points)
    return SimulationResponse(
        analysis=analyze_strategy(request.strategy),
        scenario=[dict(stock_price=s, pnl=pnl(s)) for s in grid],
        scenario_pnl=pnl(request.spot),
        remaining_years=remaining,
        probability_of_profit=probability_of_profit(
            position,
            request.spot,
            remaining,
            request.risk_free_rate,
            request.dividend_yield,
            request.volatility,
        ),
        warnings=[
            "Probability is risk-neutral lognormal, conditional on scenario spot and remaining "
            "time. It is model-dependent, not a forecast or guarantee.",
            "Scenario P&L is mark-to-model before expiration; the expiration curve is payoff. "
            "American prices use a finite-step tree; exercise/assignment paths are not simulated.",
            "Time is a hypothetical horizon; no exchange calendar is inferred from contract dates.",
        ],
    )
