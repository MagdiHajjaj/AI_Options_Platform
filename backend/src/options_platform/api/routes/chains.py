from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request

from options_platform.providers.base import (
    OptionsDataProvider,
    ProviderUnavailableError,
    SymbolNotFoundError,
)
from options_platform.providers.fixture import FixtureOptionsProvider
from options_platform.schemas.chains import OptionsChain
from options_platform.services.chains import ExpirationNotFoundError, get_options_chain

router = APIRouter(prefix="/options", tags=["options"])


def get_provider() -> OptionsDataProvider:
    return FixtureOptionsProvider()


def get_now() -> datetime:
    return datetime.now(UTC)


@router.get(
    "/chains/{symbol}",
    response_model=OptionsChain,
    responses={
        404: {"description": "Symbol or expiration not found"},
        503: {"description": "Data provider unavailable"},
    },
)
def options_chain(
    request: Request,
    symbol: Annotated[str, Path(min_length=1, max_length=16, pattern=r"^[A-Za-z0-9.^-]+$")],
    provider: Annotated[OptionsDataProvider, Depends(get_provider)],
    now: Annotated[datetime, Depends(get_now)],
    expiration: Annotated[date | None, Query(description="Expiration date (YYYY-MM-DD)")] = None,
) -> OptionsChain:
    """Retrieve synthetic DEMO quotes; optionally filter by expiration."""
    try:
        return get_options_chain(
            provider,
            symbol.upper(),
            expiration=expiration,
            now=now,
            stale_after_seconds=request.app.state.settings.quote_stale_after_seconds,
        )
    except SymbolNotFoundError as exc:
        raise HTTPException(404, "Symbol not found. Sample provider supports DEMO.") from exc
    except ExpirationNotFoundError as exc:
        raise HTTPException(404, "Expiration not available for this symbol.") from exc
    except ProviderUnavailableError as exc:
        raise HTTPException(503, "Options data is temporarily unavailable.") from exc
