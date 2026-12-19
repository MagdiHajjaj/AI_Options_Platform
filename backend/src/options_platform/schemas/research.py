"""Confirmed inputs and immutable comparison snapshot returned to the dashboard."""

from datetime import date, datetime
from typing import Literal

from pydantic import Field

from options_platform.schemas.options import OptionQuote, Schema
from options_platform.schemas.strategies import StrategyAnalysis, StrategyRequest


class Intent(Schema):
    symbol: str | None = Field(pattern=r"^[A-Z0-9.^-]{1,16}$")
    current_price: float | None = Field(ge=1e-6, le=1e9, allow_inf_nan=False)
    outlook: Literal[
        "bullish",
        "moderately_bullish",
        "bearish",
        "moderately_bearish",
        "neutral",
        "volatile",
        "unspecified",
    ]
    horizon_days: int | None = Field(ge=1, le=365)
    max_loss: float | None = Field(gt=0, le=1e9, allow_inf_nan=False)
    objective: str = Field(max_length=300)
    risk_preference: Literal[
        "defined_risk", "unspecified", "conservative", "balanced", "aggressive"
    ]
    available_capital: float | None = Field(default=None, gt=0, le=1e12, allow_inf_nan=False)
    target_price: float | None = Field(default=None, ge=0, le=1e9, allow_inf_nan=False)
    expected_move_pct: float | None = Field(default=None, ge=-100, le=10000, allow_inf_nan=False)
    priority: Literal["balanced", "lower_loss", "scenario_profit", "probability"] = "balanced"
    horizon_mode: Literal["within", "around"] = "around"


QuoteMode = Literal["auto", "fresh", "snapshot"]


class BuildRequest(Schema):
    intent: Intent
    quote_mode: QuoteMode = "auto"
    fee_per_contract: float = Field(default=0, ge=0, le=100, allow_inf_nan=False)
    assumed_volatility: float = Field(default=0.25, gt=0, le=5, allow_inf_nan=False)
    portfolio_value: float | None = Field(default=None, gt=0, le=1e12, allow_inf_nan=False)


class RiskProfile(Schema):
    traits: dict[str, str]
    greeks: dict[str, float] | None
    assumptions: dict[str, float]
    notes: str


class Sizing(Schema):
    max_units: int
    capital_required: float
    max_loss: float
    scenario_profit: float


class Candidate(Schema):
    strategy: StrategyRequest
    analysis: StrategyAnalysis
    dna: RiskProfile
    quotes: list[OptionQuote]
    expiration: date
    days: int
    rank: int
    family_winner: bool
    score: float
    percentiles: dict[str, float]
    scenario_pnls: list[float]
    scenario_profit: float
    return_on_risk: float
    probability_of_profit: float
    max_relative_spread: float
    sizing: Sizing
    rationale: str


class Comparison(Schema):
    research_id: int | None = None
    scoring_version: Literal["v1"]
    intent: Intent
    spot: float
    spot_source: str
    spot_as_of: datetime | None
    requested_quote_mode: QuoteMode
    market_open: bool | None
    quote_mode: Literal["fresh", "snapshot"]
    source: str
    is_sample: bool
    as_of: datetime | None
    expiration: date | None
    days: int | None
    searched_expirations: list[date]
    skipped_expirations: list[date]
    targets: list[float]
    assumed_volatility: float
    fee_per_contract: float
    portfolio_value: float | None
    weights: dict[str, int]
    quotes_excluded: int
    evaluated: int
    excluded: dict[str, int]
    eligible: int
    warnings: list[str]
    candidates: list[Candidate]
