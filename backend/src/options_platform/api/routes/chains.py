from datetime import UTC, date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request

from options_platform.providers.base import (
    OptionsDataProvider,
    ProviderUnavailableError,
    SymbolNotFoundError,
)
from options_platform.providers.fixture import FixtureOptionsProvider
from options_platform.schemas.chains import OptionsChain, UnderlyingPrice
from options_platform.services.chains import ExpirationNotFoundError, get_options_chain

router = APIRouter(prefix="/options", tags=["options"])


def get_provider(
    request: Request,
    provider: Annotated[
        Literal["fixture", "alpaca"], Query(description="fixture = DEMO; alpaca = indicative feed")
    ] = "fixture",
) -> OptionsDataProvider:
    if provider == "fixture":
        return FixtureOptionsProvider()
    if request.app.state.alpaca_provider is None:
        raise HTTPException(
            503, "Alpaca credentials are missing. Set them in backend/.env and restart."
        )
    return request.app.state.alpaca_provider


def get_now() -> datetime:
    return datetime.now(UTC)


@router.get("/underlying/{symbol}", response_model=UnderlyingPrice)
def underlying_price(
    request: Request,
    symbol: Annotated[str, Path(min_length=1, max_length=16, pattern=r"^[A-Za-z0-9.^-]+$")],
    now: Annotated[datetime, Depends(get_now)],
) -> UnderlyingPrice:
    """Latest IEX stock trade, or the explicitly synthetic DEMO reference price."""
    symbol = symbol.upper()
    if symbol == "DEMO":
        price = UnderlyingPrice(
            symbol=symbol,
            price=100,
            as_of=datetime(2026, 12, 1, 15, tzinfo=UTC),
            source="synthetic_fixture",
        )
    else:
        provider = request.app.state.alpaca_provider
        if provider is None:
            raise HTTPException(503, "Stock price unavailable.")
        try:
            price = provider.get_underlying_price(symbol)
        except ProviderUnavailableError as exc:
            raise HTTPException(503, exc.public_message) from exc
    age = (now - price.as_of).total_seconds()
    price.is_stale = age < 0 or age > request.app.state.settings.quote_stale_after_seconds
    return price


@router.get("/symbols", response_model=list[dict[str, str]])
def search_symbols(
    request: Request,
    q: Annotated[str, Query(min_length=1, max_length=80)],
) -> list[dict[str, str]]:
    """Suggest stock/ETF symbols by ticker or name; contracts are checked on selection."""
    if q.strip().upper() == "DEMO":
        return [{"symbol": "DEMO", "name": "Synthetic sample chain"}]
    provider = request.app.state.alpaca_provider
    if provider is None:
        raise HTTPException(503, "Symbol suggestions unavailable. Enter a ticker directly.")
    try:
        return provider.search_symbols(q)
    except ProviderUnavailableError as exc:
        raise HTTPException(503, exc.public_message) from exc


@router.get(
    "/expirations/{symbol}",
    response_model=list[date],
    responses={
        404: {"description": "No supported contracts"},
        503: {"description": "Data provider unavailable"},
    },
)
def options_expirations(
    symbol: Annotated[str, Path(min_length=1, max_length=16, pattern=r"^[A-Za-z0-9.^-]+$")],
    provider: Annotated[OptionsDataProvider, Depends(get_provider)],
) -> list[date]:
    """Discover listed expirations; pass provider=alpaca for market contracts."""
    try:
        return provider.get_expirations(symbol.upper())
    except SymbolNotFoundError as exc:
        raise HTTPException(404, "No supported options found for this symbol.") from exc
    except ProviderUnavailableError as exc:
        raise HTTPException(503, exc.public_message) from exc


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
    """Retrieve DEMO fixtures or Alpaca indicative data (default scope: next 45 days)."""
    try:
        return get_options_chain(
            provider,
            symbol.upper(),
            expiration=expiration,
            now=now,
            stale_after_seconds=request.app.state.settings.quote_stale_after_seconds,
        )
    except SymbolNotFoundError as exc:
        raise HTTPException(
            404, "Symbol not found or no contracts in the selected expiry window."
        ) from exc
    except ExpirationNotFoundError as exc:
        raise HTTPException(404, "Expiration not available for this symbol.") from exc
    except ProviderUnavailableError as exc:
        raise HTTPException(503, exc.public_message) from exc
