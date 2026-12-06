from datetime import date
from enum import StrEnum
from typing import Annotated, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

PositiveNumber = Annotated[float, Field(gt=0, allow_inf_nan=False)]
NonnegativeNumber = Annotated[float, Field(ge=0, allow_inf_nan=False)]
FiniteNumber = Annotated[float, Field(allow_inf_nan=False)]


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OptionType(StrEnum):
    CALL = "call"
    PUT = "put"


class ExerciseStyle(StrEnum):
    EUROPEAN = "european"
    AMERICAN = "american"


class OptionContract(Schema):
    underlying: str = Field(min_length=1, pattern=r"^\S+$")
    expiration: date
    strike: PositiveNumber
    option_type: OptionType
    exercise_style: ExerciseStyle
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    multiplier: int = Field(gt=0, strict=True)


class OptionQuote(Schema):
    contract: OptionContract
    bid: NonnegativeNumber | None = None
    ask: NonnegativeNumber | None = None
    last: NonnegativeNumber | None = None
    volume: int | None = Field(default=None, ge=0, strict=True)
    open_interest: int | None = Field(default=None, ge=0, strict=True)
    quoted_at: AwareDatetime | None
    contract_symbol: str | None = None
    last_traded_at: AwareDatetime | None = None
    volume_as_of: AwareDatetime | None = None
    open_interest_date: date | None = None
    implied_volatility: NonnegativeNumber | None = None
    delta: FiniteNumber | None = None
    gamma: NonnegativeNumber | None = None
    source: str = Field(min_length=1)
    is_sample: bool
    is_stale: bool
    quality_flags: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def flag_crossed_market(self) -> Self:
        if self.bid is not None and self.ask is not None and self.bid > self.ask:
            if "crossed_market" not in self.quality_flags:
                self.quality_flags.append("crossed_market")
        return self
