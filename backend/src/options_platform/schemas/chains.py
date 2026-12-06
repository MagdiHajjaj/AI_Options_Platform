from datetime import date
from typing import Literal

from pydantic import AwareDatetime, Field

from options_platform.schemas.options import OptionQuote, Schema


class ChainSnapshot(Schema):
    symbol: str
    source: str
    is_sample: bool
    as_of: AwareDatetime | None
    quotes: list[OptionQuote]
    feed: Literal["synthetic", "indicative"] = "synthetic"
    retrieved_at: AwareDatetime | None = None
    expiration_from: date | None = None
    expiration_to: date | None = None
    warnings: list[str] = Field(default_factory=list)


class OptionsChain(ChainSnapshot):
    evaluated_at: AwareDatetime
    stale_after_seconds: int = Field(gt=0)
    available_expirations: list[date]


class UnderlyingPrice(Schema):
    symbol: str
    price: float = Field(gt=0, allow_inf_nan=False)
    as_of: AwareDatetime
    source: Literal["alpaca_iex", "synthetic_fixture"]
    is_stale: bool = False
