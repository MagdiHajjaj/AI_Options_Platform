from typing import Literal, Self

from pydantic import Field, model_validator

from options_platform.schemas.options import (
    FiniteNumber,
    NonnegativeNumber,
    OptionContract,
    PositiveNumber,
    Schema,
)

StrategyKind = Literal[
    "long_call",
    "long_put",
    "covered_call",
    "cash_secured_put",
    "bull_call_spread",
    "bear_put_spread",
    "bull_put_spread",
    "bear_call_spread",
    "iron_condor",
    "straddle",
    "strangle",
]


class StrategyLeg(Schema):
    contract: OptionContract
    side: Literal["buy", "sell"]
    quantity: int = Field(ge=1, le=1000, strict=True)
    premium: NonnegativeNumber


class StrategyRequest(Schema):
    kind: StrategyKind
    legs: list[StrategyLeg] = Field(min_length=1, max_length=4)
    stock_shares: int = Field(default=0, ge=0, le=1000000, strict=True)
    stock_entry_price: NonnegativeNumber = 0
    cash_available: NonnegativeNumber = 0
    fee_per_contract: NonnegativeNumber = 0
    stock_fee: NonnegativeNumber = 0

    @model_validator(mode="after")
    def validate_structure(self) -> Self:
        first = self.legs[0]
        if max(self.fee_per_contract, self.stock_fee, self.stock_entry_price) > 1e9:
            raise ValueError("Fees and stock entry price must not exceed 1 billion")
        for leg in self.legs:
            if not 1e-6 <= leg.contract.strike <= 1e9 or leg.premium > 1e9:
                raise ValueError("Strike or premium is outside supported numerical limits")
            if leg.contract.multiplier > 1000000:
                raise ValueError("Multiplier must not exceed one million")

        def identity(leg):
            return (
                leg.contract.underlying,
                leg.contract.expiration,
                leg.contract.currency,
                leg.contract.multiplier,
                leg.contract.exercise_style,
                leg.quantity,
            )

        if any(identity(leg) != identity(first) for leg in self.legs):
            raise ValueError(
                "Legs must share underlying, expiration, currency, style, multiplier, and quantity"
            )
        ordered = sorted(self.legs, key=lambda leg: (leg.contract.strike, leg.contract.option_type))
        actual = [(leg.contract.option_type.value, leg.side) for leg in ordered]
        expected = {
            "long_call": [("call", "buy")],
            "long_put": [("put", "buy")],
            "covered_call": [("call", "sell")],
            "cash_secured_put": [("put", "sell")],
            "bull_call_spread": [("call", "buy"), ("call", "sell")],
            "bear_put_spread": [("put", "sell"), ("put", "buy")],
            "bull_put_spread": [("put", "buy"), ("put", "sell")],
            "bear_call_spread": [("call", "sell"), ("call", "buy")],
            "iron_condor": [("put", "buy"), ("put", "sell"), ("call", "sell"), ("call", "buy")],
            "straddle": [("call", "buy"), ("put", "buy")],
            "strangle": [("put", "buy"), ("call", "buy")],
        }[self.kind]
        if actual != expected:
            raise ValueError("Leg types, directions, or strike order do not match the strategy")
        strikes = [leg.contract.strike for leg in ordered]
        if self.kind == "straddle" and strikes[0] != strikes[1]:
            raise ValueError("A straddle requires equal strikes")
        if self.kind.endswith("_spread") or self.kind in {"iron_condor", "strangle"}:
            if any(a >= b for a, b in zip(strikes, strikes[1:])):
                raise ValueError("This strategy requires strictly increasing strikes")
        if self.kind in {"bull_put_spread", "bear_call_spread"}:
            credit = sum(leg.premium * (1 if leg.side == "sell" else -1) for leg in ordered)
            if not 0 < credit < strikes[1] - strikes[0]:
                raise ValueError("Credit must be positive and smaller than the spread width")
        if self.kind == "covered_call":
            if self.stock_shares != first.quantity * first.contract.multiplier:
                raise ValueError("Covered calls require shares covering every short contract")
            if self.stock_entry_price <= 0:
                raise ValueError("Covered calls require a positive stock entry price")
        elif self.stock_shares or self.stock_entry_price or self.stock_fee:
            raise ValueError("Stock holdings and stock fees are supported only for covered calls")
        if self.kind == "cash_secured_put":
            collateral = first.contract.strike * first.quantity * first.contract.multiplier
            if self.cash_available < collateral + self.fee_per_contract * first.quantity:
                raise ValueError(
                    "Cash-secured puts require cash for strike collateral plus entry fees"
                )
        return self


class PayoffPoint(Schema):
    stock_price: NonnegativeNumber
    pnl: FiniteNumber


class BreakEvenInterval(Schema):
    lower: NonnegativeNumber
    upper: NonnegativeNumber | None


class StrategyAnalysis(Schema):
    kind: StrategyKind
    currency: str
    net_premium: FiniteNumber = Field(
        description="Positive means premium paid; negative means credit"
    )
    total_fees: NonnegativeNumber
    max_profit: NonnegativeNumber | None
    unlimited_profit: bool
    max_loss: NonnegativeNumber | None
    unlimited_loss: bool
    break_even_points: list[NonnegativeNumber]
    break_even_intervals: list[BreakEvenInterval]
    capital_required: NonnegativeNumber
    collateral_required: NonnegativeNumber
    risk_reward_ratio: NonnegativeNumber | None
    payoff: list[PayoffPoint]
    warnings: list[str]


class SimulationRequest(Schema):
    strategy: StrategyRequest
    spot: PositiveNumber
    time_to_expiry_years: NonnegativeNumber = Field(le=30)
    elapsed_years: NonnegativeNumber = 0
    volatility: NonnegativeNumber = Field(le=5)
    risk_free_rate: FiniteNumber = Field(ge=-1, le=1)
    dividend_yield: NonnegativeNumber = Field(default=0, le=1)
    tree_steps: int = Field(default=200, ge=50, le=500, strict=True)
    points: int = Field(default=41, ge=11, le=101, strict=True)

    @model_validator(mode="after")
    def check_horizon(self) -> Self:
        if self.elapsed_years > self.time_to_expiry_years:
            raise ValueError("Elapsed time cannot exceed time to expiry")
        return self


class SimulationResponse(Schema):
    analysis: StrategyAnalysis
    scenario: list[PayoffPoint]
    scenario_pnl: FiniteNumber
    remaining_years: NonnegativeNumber
    probability_of_profit: NonnegativeNumber = Field(le=1)
    probability_measure: Literal["risk_neutral_lognormal"] = "risk_neutral_lognormal"
    warnings: list[str]
