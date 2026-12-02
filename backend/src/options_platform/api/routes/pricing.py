from typing import Annotated

from fastapi import APIRouter, Body, HTTPException

from options_platform.domain.pricing import PricingError
from options_platform.schemas.pricing import (
    ImpliedVolatilityRequest,
    ImpliedVolatilityResponse,
    PricingRequest,
    PricingResponse,
)
from options_platform.services.pricing import implied_volatility, price_option

router = APIRouter(prefix="/options", tags=["options"])


@router.post("/implied-volatility", response_model=ImpliedVolatilityResponse)
def implied_vol(request: ImpliedVolatilityRequest) -> ImpliedVolatilityResponse:
    """Solve decimal IV from a per-unit market price using the contract's pricing model."""
    try:
        return implied_volatility(request)
    except PricingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


EXAMPLE = {
    "contract": {
        "underlying": "DEMO",
        "expiration": "2027-01-15",
        "strike": 100,
        "option_type": "call",
        "exercise_style": "european",
        "currency": "USD",
        "multiplier": 100,
    },
    "spot": 100,
    "valuation_at": "2026-01-15T21:00:00Z",
    "time_to_expiry_years": 1,
    "risk_free_rate": 0.05,
    "dividend_yield": 0,
    "volatility": 0.2,
    "tree_steps": 1000,
}


@router.post("/price", response_model=PricingResponse)
def price(
    request: Annotated[
        PricingRequest,
        Body(
            openapi_examples={
                "european_call": {
                    "summary": "European call (about 10.4506 per share)",
                    "value": EXAMPLE,
                },
                "american_put": {
                    "summary": "American put with early-exercise support",
                    "value": {
                        **EXAMPLE,
                        "contract": {
                            **EXAMPLE["contract"],
                            "option_type": "put",
                            "exercise_style": "american",
                        },
                    },
                },
            }
        ),
    ],
) -> PricingResponse:
    """Price a vanilla option; exercise style selects the model. No live data is fetched."""
    try:
        return price_option(request)
    except PricingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
