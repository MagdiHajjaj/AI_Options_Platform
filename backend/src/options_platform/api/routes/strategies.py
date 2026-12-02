from fastapi import APIRouter, HTTPException

from options_platform.domain.pricing import PricingError
from options_platform.schemas.strategies import (
    SimulationRequest,
    SimulationResponse,
    StrategyAnalysis,
    StrategyRequest,
)
from options_platform.services.strategies import analyze_strategy, simulate_strategy
from options_platform.services.templates import strategy_templates

router = APIRouter(prefix="/strategies", tags=["strategies"])


@router.get("/templates")
def templates() -> list[dict]:
    """Nine editable strategy presets with synthetic premiums, not trading recommendations."""
    return strategy_templates()


@router.post("/analyze", response_model=StrategyAnalysis)
def analyze(request: StrategyRequest) -> StrategyAnalysis:
    return analyze_strategy(request)


@router.post("/simulate", response_model=SimulationResponse)
def simulate(request: SimulationRequest) -> SimulationResponse:
    try:
        return simulate_strategy(request)
    except PricingError as exc:
        raise HTTPException(422, str(exc)) from exc
