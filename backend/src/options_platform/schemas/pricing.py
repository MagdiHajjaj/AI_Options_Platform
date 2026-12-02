from typing import Literal

from pydantic import AwareDatetime, Field

from options_platform.schemas.options import (
    FiniteNumber,
    NonnegativeNumber,
    OptionContract,
    PositiveNumber,
    Schema,
)


class PricingRequest(Schema):
    contract: OptionContract
    spot: PositiveNumber
    valuation_at: AwareDatetime
    time_to_expiry_years: NonnegativeNumber
    risk_free_rate: FiniteNumber
    dividend_yield: NonnegativeNumber = 0.0
    volatility: NonnegativeNumber
    tree_steps: int = Field(default=1000, ge=50, le=2000, strict=True)


class Greeks(Schema):
    delta: FiniteNumber
    gamma: FiniteNumber
    theta: FiniteNumber = Field(description="Price change per calendar day")
    vega: FiniteNumber = Field(description="Price change per one percentage point of volatility")
    rho: FiniteNumber = Field(description="Price change per one percentage point of interest rate")


class PricingResponse(Schema):
    price: NonnegativeNumber = Field(description="Model price per underlying unit")
    greeks: Greeks | None = Field(
        default=None, description="Not calculated by this pricing release"
    )
    model: str = Field(min_length=1)
    valuation_at: AwareDatetime
    value_basis: Literal["per_underlying_unit"] = "per_underlying_unit"
    warnings: list[str] = Field(default_factory=list)
    tree_steps: int | None = None
