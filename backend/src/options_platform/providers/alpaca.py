"""Read-only Alpaca indicative data; no order or account mutation endpoints."""

from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, date, datetime, timedelta
from threading import Lock
from time import monotonic, sleep
from typing import Callable

import httpx
from pydantic import ValidationError

from options_platform.providers.base import (
    ProviderAuthenticationError,
    ProviderCapacityError,
    ProviderEntitlementError,
    ProviderRateLimitError,
    ProviderUnavailableError,
    SymbolNotFoundError,
)
from options_platform.schemas.chains import ChainSnapshot, UnderlyingPrice
from options_platform.schemas.options import OptionContract, OptionQuote

_research_deadline: ContextVar[float | None] = ContextVar("research_deadline", default=None)


@contextmanager
def research_budget(deadline: float):
    """Share a retrieval deadline across calls in this request only."""
    token = _research_deadline.set(deadline)
    try:
        yield
    finally:
        _research_deadline.reset(token)


class AlpacaOptionsProvider:
    CACHE_SECONDS = 30
    MAX_CACHE_ENTRIES = 16
    MAX_PAGES = 20
    REQUEST_BUDGET_SECONDS = 20

    def __init__(
        self,
        key: str,
        secret: str,
        *,
        transport: httpx.BaseTransport | None = None,
        now: Callable[[], datetime] | None = None,
        min_interval: float = 0.35,
    ):
        self._headers = {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret}
        self._transport = transport
        self._now = now or (lambda: datetime.now(UTC))
        self._min_interval = min_interval
        self._next_request = 0.0
        self._blocked_until = 0.0
        self._lock = Lock()
        self._prices: OrderedDict[str, tuple[float, UnderlyingPrice]] = OrderedDict()
        self._assets: tuple[float, list[dict[str, str]]] | None = None
        self._expirations: OrderedDict[str, tuple[float, list[date]]] = OrderedDict()
        self._cache: OrderedDict[tuple[str, date | None], tuple[float, ChainSnapshot]] = (
            OrderedDict()
        )

    def _pages(self, client: httpx.Client, url: str, params: dict, key: str, deadline: float):
        deadline = min(deadline, _research_deadline.get() or deadline)
        seen = set()
        for _ in range(self.MAX_PAGES):
            wait = max(0, self._next_request - monotonic())
            if monotonic() + wait >= deadline:
                raise ProviderCapacityError()
            if wait:
                sleep(wait)
            self._next_request = monotonic() + self._min_interval
            response = client.get(
                url, params=params, timeout=min(10, max(0.1, deadline - monotonic()))
            )
            if response.status_code == 401:
                raise ProviderAuthenticationError()
            if response.status_code == 403:
                raise ProviderEntitlementError()
            if response.status_code == 429:
                self._blocked_until = monotonic() + 60
                raise ProviderRateLimitError()
            if response.status_code != 200:
                raise ProviderUnavailableError()
            payload = response.json()
            if not isinstance(payload, dict) or key not in payload:
                raise ProviderUnavailableError()
            yield payload[key]
            token = payload.get("next_page_token")
            if not token:
                return
            if not isinstance(token, str) or token in seen:
                raise ProviderCapacityError()
            seen.add(token)
            params = {**params, "page_token": token}
        raise ProviderCapacityError()

    def is_market_open(self) -> bool:
        """Read the US market clock once per automatic comparison, even at session changes."""
        if not self._lock.acquire(timeout=1):
            raise ProviderUnavailableError()
        try:
            if monotonic() < self._blocked_until:
                raise ProviderRateLimitError()
            with httpx.Client(
                headers=self._headers, transport=self._transport, follow_redirects=False
            ) as client:
                is_open = next(
                    self._pages(
                        client,
                        "https://paper-api.alpaca.markets/v2/clock",
                        {},
                        "is_open",
                        monotonic() + 5,
                    )
                )
            if not isinstance(is_open, bool):
                raise ProviderUnavailableError()
            return is_open
        except (httpx.HTTPError, ValueError, TypeError, StopIteration):
            raise ProviderUnavailableError() from None
        finally:
            self._lock.release()

    def get_underlying_price(self, symbol: str) -> UnderlyingPrice:
        if not self._lock.acquire(timeout=1):
            raise ProviderUnavailableError()
        try:
            cached = self._prices.get(symbol)
            if cached and monotonic() - cached[0] < self.CACHE_SECONDS:
                self._prices.move_to_end(symbol)
                return cached[1].model_copy(deep=True)
            if monotonic() < self._blocked_until:
                raise ProviderRateLimitError()
            with httpx.Client(
                headers=self._headers, transport=self._transport, follow_redirects=False
            ) as client:
                trade = next(
                    self._pages(
                        client,
                        f"https://data.alpaca.markets/v2/stocks/{symbol}/trades/latest",
                        {"feed": "iex"},
                        "trade",
                        monotonic() + self.REQUEST_BUDGET_SECONDS,
                    )
                )
            if not isinstance(trade, dict):
                raise ProviderUnavailableError()
            result = UnderlyingPrice(
                symbol=symbol, price=trade["p"], as_of=trade["t"], source="alpaca_iex"
            )
            self._prices[symbol] = (monotonic(), result)
            self._prices.move_to_end(symbol)
            while len(self._prices) > self.MAX_CACHE_ENTRIES:
                self._prices.popitem(last=False)
            return result.model_copy(deep=True)
        except (httpx.HTTPError, ValueError, TypeError, KeyError, StopIteration):
            raise ProviderUnavailableError() from None
        finally:
            self._lock.release()

    def search_symbols(self, query: str) -> list[dict[str, str]]:
        if not self._lock.acquire(timeout=1):
            raise ProviderUnavailableError()
        try:
            if self._assets is None or monotonic() - self._assets[0] >= 3600:
                if monotonic() < self._blocked_until:
                    raise ProviderRateLimitError()
                sleep(max(0, self._next_request - monotonic()))
                self._next_request = monotonic() + self._min_interval
                with httpx.Client(
                    headers=self._headers,
                    transport=self._transport,
                    follow_redirects=False,
                    timeout=10,
                ) as client:
                    response = client.get(
                        "https://paper-api.alpaca.markets/v2/assets",
                        params={
                            "status": "active",
                            "asset_class": "us_equity",
                            "attributes": "has_options",
                        },
                    )
                if response.status_code == 401:
                    raise ProviderAuthenticationError()
                if response.status_code == 403:
                    raise ProviderEntitlementError()
                if response.status_code == 429:
                    self._blocked_until = monotonic() + 60
                    raise ProviderRateLimitError()
                if response.status_code != 200:
                    raise ProviderUnavailableError()
                payload = response.json()
                if not isinstance(payload, list):
                    raise ProviderUnavailableError()
                assets = []
                for item in payload:
                    if not isinstance(item, dict):
                        raise ProviderUnavailableError()
                    if (
                        isinstance(item.get("symbol"), str)
                        and isinstance(item.get("name"), str)
                        and item.get("status") == "active"
                    ):
                        assets.append({"symbol": item["symbol"], "name": item["name"]})
                self._assets = (monotonic(), assets)
            term = query.strip().upper()
            if not term:
                return []
            matches = [
                a
                for a in self._assets[1]
                if term in a["symbol"].upper() or term in a["name"].upper()
            ]
            matches.sort(
                key=lambda a: (
                    a["symbol"].upper() != term,
                    not a["symbol"].upper().startswith(term),
                    len(a["symbol"]),
                    a["symbol"],
                )
            )
            return [dict(a) for a in matches[:8]]
        except (httpx.HTTPError, ValueError, TypeError, KeyError):
            raise ProviderUnavailableError() from None
        finally:
            self._lock.release()

    def get_expirations(self, symbol: str) -> list[date]:
        if not self._lock.acquire(timeout=1):
            raise ProviderUnavailableError()
        try:
            cached = self._expirations.get(symbol)
            if cached and monotonic() - cached[0] < self.CACHE_SECONDS:
                self._expirations.move_to_end(symbol)
                return list(cached[1])
            if monotonic() < self._blocked_until:
                raise ProviderRateLimitError()
            dates: set[date] = set()
            today = self._now().date()
            with httpx.Client(
                headers=self._headers, transport=self._transport, follow_redirects=False
            ) as client:
                for page in self._pages(
                    client,
                    "https://paper-api.alpaca.markets/v2/options/contracts",
                    {
                        "underlying_symbols": symbol,
                        "limit": 1000,
                        "show_deliverables": "true",
                        "status": "active",
                        "expiration_date_gte": today.isoformat(),
                        "expiration_date_lte": "2099-12-31",
                    },
                    "option_contracts",
                    monotonic() + self.REQUEST_BUDGET_SECONDS,
                ):
                    if not isinstance(page, list):
                        raise ProviderUnavailableError()
                    for meta in page:
                        if not isinstance(meta, dict):
                            raise ProviderUnavailableError()
                        if self._standard_contract(meta, symbol):
                            expiry = date.fromisoformat(meta["expiration_date"])
                            if expiry >= today:
                                dates.add(expiry)
            if not dates:
                raise SymbolNotFoundError(symbol)
            result = sorted(dates)
            self._expirations[symbol] = (monotonic(), result)
            self._expirations.move_to_end(symbol)
            while len(self._expirations) > self.MAX_CACHE_ENTRIES:
                self._expirations.popitem(last=False)
            return list(result)
        except (httpx.HTTPError, ValueError, TypeError, KeyError, OverflowError):
            raise ProviderUnavailableError() from None
        finally:
            self._lock.release()

    def get_chain(self, symbol: str, expiration: date | None = None) -> ChainSnapshot:
        if not self._lock.acquire(timeout=1):
            raise ProviderUnavailableError()
        try:
            key = (symbol, expiration)
            cached = self._cache.get(key)
            if cached and monotonic() - cached[0] < self.CACHE_SECONDS:
                self._cache.move_to_end(key)
                return cached[1].model_copy(deep=True)
            if monotonic() < self._blocked_until:
                raise ProviderRateLimitError()
            snapshot = self._fetch(symbol, expiration)
            self._cache[key] = (monotonic(), snapshot)
            self._cache.move_to_end(key)
            while len(self._cache) > self.MAX_CACHE_ENTRIES:
                self._cache.popitem(last=False)
            return snapshot.model_copy(deep=True)
        except (httpx.HTTPError, ValidationError, ValueError, TypeError, KeyError, OverflowError):
            # Never expose upstream response bodies, URLs with parameters, or headers.
            raise ProviderUnavailableError() from None
        finally:
            self._lock.release()

    def _fetch(self, symbol: str, expiration: date | None) -> ChainSnapshot:
        started = self._now()
        lower, upper = (
            (expiration, expiration)
            if expiration
            else (
                started.date(),
                started.date() + timedelta(days=45),
            )
        )
        dates = (
            {"expiration_date": expiration.isoformat()}
            if expiration
            else {
                "expiration_date_gte": lower.isoformat(),
                "expiration_date_lte": upper.isoformat(),
            }
        )
        contracts, snapshots = [], {}
        deadline = monotonic() + self.REQUEST_BUDGET_SECONDS
        with httpx.Client(
            headers=self._headers, transport=self._transport, follow_redirects=False
        ) as client:
            for page in self._pages(
                client,
                "https://paper-api.alpaca.markets/v2/options/contracts",
                {"underlying_symbols": symbol, "limit": 1000, "show_deliverables": "true", **dates},
                "option_contracts",
                deadline,
            ):
                if not isinstance(page, list):
                    raise ProviderUnavailableError()
                contracts.extend(page)
                if len(contracts) > 10000:
                    raise ProviderCapacityError()
            if not contracts:
                raise SymbolNotFoundError(symbol)
            for page in self._pages(
                client,
                f"https://data.alpaca.markets/v1beta1/options/snapshots/{symbol}",
                {"feed": "indicative", "limit": 1000, **dates},
                "snapshots",
                deadline,
            ):
                if not isinstance(page, dict):
                    raise ProviderUnavailableError()
                snapshots.update(page)
                if len(snapshots) > 10000:
                    raise ProviderCapacityError()
        quotes, skipped = [], 0
        for metadata in contracts:
            if not isinstance(metadata, dict):
                raise ProviderUnavailableError()
            if not self._standard_contract(metadata, symbol):
                skipped += 1
                continue
            contract_symbol = metadata["symbol"]
            snapshot = snapshots.get(contract_symbol) or {}
            if not isinstance(snapshot, dict):
                raise ProviderUnavailableError()
            quote, trade, bar = (
                snapshot.get(k) or {} for k in ("latestQuote", "latestTrade", "dailyBar")
            )
            if not all(isinstance(item, dict) for item in (quote, trade, bar)):
                raise ProviderUnavailableError()
            greeks = snapshot.get("greeks") or {}
            if not isinstance(greeks, dict):
                raise ProviderUnavailableError()
            contract = OptionContract(
                underlying=symbol,
                expiration=metadata["expiration_date"],
                strike=metadata["strike_price"],
                option_type=metadata["type"],
                exercise_style=metadata["style"],
                currency="USD",
                multiplier=100,
            )
            flags = ["indicative_feed"]
            if not snapshot:
                flags.append("missing_snapshot")
            if metadata.get("open_interest") is not None and not metadata.get("open_interest_date"):
                flags.append("missing_open_interest_date")
            quotes.append(
                OptionQuote(
                    contract=contract,
                    contract_symbol=contract_symbol,
                    bid=quote.get("bp"),
                    ask=quote.get("ap"),
                    last=trade.get("p"),
                    volume=self._count(bar.get("v")),
                    open_interest=self._count(metadata.get("open_interest")),
                    quoted_at=quote.get("t"),
                    last_traded_at=trade.get("t"),
                    volume_as_of=bar.get("t"),
                    open_interest_date=metadata.get("open_interest_date"),
                    implied_volatility=snapshot.get("impliedVolatility"),
                    delta=greeks.get("delta"),
                    gamma=greeks.get("gamma"),
                    source="alpaca_indicative",
                    is_sample=False,
                    is_stale=False,
                    quality_flags=flags,
                )
            )
        if not quotes:
            raise ProviderUnavailableError()
        warnings = [
            "Alpaca indicative feed: quotes are modified indicative values; trades are delayed. "
            "These are not live OPRA exchange quotes.",
            "Only standard USD equity/ETF contracts delivering 100 shares are supported. "
            "Volume is from the latest daily bar; open interest has its own observation date.",
        ]
        if skipped:
            warnings.append(f"Excluded {skipped} unsupported or unverified contract(s).")
        return ChainSnapshot(
            symbol=symbol,
            source="alpaca_indicative",
            is_sample=False,
            feed="indicative",
            as_of=max((q.quoted_at for q in quotes if q.quoted_at is not None), default=None),
            retrieved_at=self._now(),
            expiration_from=lower,
            expiration_to=upper,
            quotes=quotes,
            warnings=warnings,
        )

    @staticmethod
    def _count(value) -> int | None:
        if value is None:
            return None
        number = float(value)
        if not number.is_integer() or number < 0:
            raise ValueError("Invalid count")
        return int(number)

    @staticmethod
    def _standard_contract(meta: dict, symbol: str) -> bool:
        deliverables = meta.get("deliverables") or []
        if not isinstance(deliverables, list) or not all(isinstance(d, dict) for d in deliverables):
            return False
        return (
            meta.get("underlying_symbol") == symbol
            and meta.get("root_symbol") == symbol
            and str(meta.get("multiplier")) == "100"
            and str(meta.get("size")) == "100"
            and meta.get("style") in {"american", "european"}
            and meta.get("type") in {"call", "put"}
            and len(deliverables) == 1
            and deliverables[0].get("type") == "equity"
            and deliverables[0].get("symbol") == symbol
            and str(deliverables[0].get("amount")) == "100"
        )
