from datetime import date

from pydantic import AwareDatetime, Field

from options_platform.schemas.options import OptionQuote, Schema


class ChainSnapshot(Schema):
    symbol: str
    source: str
    is_sample: bool
    as_of: AwareDatetime
    quotes: list[OptionQuote]


class OptionsChain(ChainSnapshot):
    evaluated_at: AwareDatetime
    stale_after_seconds: int = Field(gt=0)
    available_expirations: list[date]
    warnings: list[str] = Field(default_factory=list)
