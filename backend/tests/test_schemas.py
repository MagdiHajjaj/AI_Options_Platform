import pytest
from pydantic import ValidationError

from options_platform.schemas.options import OptionContract, OptionQuote
from options_platform.schemas.pricing import PricingRequest


@pytest.fixture
def contract():
    return OptionContract(
        underlying="EXAMPLE",
        expiration="2027-01-15",
        strike=100,
        option_type="call",
        exercise_style="european",
        currency="USD",
        multiplier=100,
    )


def test_missing_quotes_are_not_zero(contract):
    quote = OptionQuote(
        contract=contract,
        quoted_at="2026-11-30T15:00:00Z",
        source="fixture",
        is_sample=True,
        is_stale=False,
    )
    assert quote.bid is None
    assert quote.ask is None
    assert quote.volume is None


def test_crossed_market_is_flagged(contract):
    quote = OptionQuote(
        contract=contract,
        bid=3,
        ask=2,
        quoted_at="2026-11-30T15:00:00Z",
        source="fixture",
        is_sample=True,
        is_stale=True,
    )
    assert "crossed_market" in quote.quality_flags


def test_quote_requires_timezone(contract):
    with pytest.raises(ValidationError):
        OptionQuote(
            contract=contract,
            quoted_at="2026-11-30T15:00:00",
            source="fixture",
            is_sample=True,
            is_stale=False,
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("spot", 0),
        ("spot", float("inf")),
        ("volatility", -0.2),
        ("volatility", float("nan")),
        ("time_to_expiry_years", -1),
        ("risk_free_rate", float("inf")),
    ],
)
def test_invalid_pricing_inputs(contract, field, value):
    data = dict(
        contract=contract,
        spot=100,
        valuation_at="2026-11-30T15:00:00Z",
        time_to_expiry_years=0.125,
        risk_free_rate=0.04,
        volatility=0.2,
    )
    data[field] = value
    with pytest.raises(ValidationError):
        PricingRequest(**data)


def test_zero_time_and_volatility_and_negative_rates_are_valid(contract):
    request = PricingRequest(
        contract=contract,
        spot=100,
        valuation_at="2027-01-15T21:00:00Z",
        time_to_expiry_years=0,
        risk_free_rate=-0.01,
        volatility=0,
    )
    assert request.time_to_expiry_years == 0


@pytest.mark.parametrize(
    "field,value",
    [
        ("strike", -1),
        ("multiplier", 0),
        ("multiplier", 1.5),
        ("exercise_style", "unknown"),
        ("currency", "usd"),
    ],
)
def test_invalid_contracts(contract, field, value):
    data = contract.model_dump()
    data[field] = value
    with pytest.raises(ValidationError):
        OptionContract(**data)
