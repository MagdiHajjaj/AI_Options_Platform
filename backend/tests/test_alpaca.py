from copy import deepcopy
from datetime import UTC, date, datetime

import httpx
import pytest

from options_platform.core.config import Settings
from options_platform.providers.alpaca import AlpacaOptionsProvider
from options_platform.providers.base import (
    ProviderAuthenticationError,
    ProviderCapacityError,
    ProviderEntitlementError,
    ProviderRateLimitError,
    ProviderUnavailableError,
    SymbolNotFoundError,
)
from options_platform.services.chains import get_options_chain

NOW = datetime(2026, 12, 2, 16, tzinfo=UTC)
SYMBOL = "AAPL261204C00100000"


def test_clock_checks_each_session_and_rejects_invalid_flags():
    flags = iter([True, False, "false", None])

    def handler(request):
        assert request.url.path == "/v2/clock"
        assert request.url.host == "paper-api.alpaca.markets"
        return httpx.Response(200, json={"is_open": next(flags)})

    adapter = provider(handler)
    assert adapter.is_market_open() is True
    assert adapter.is_market_open() is False
    for _ in range(2):
        with pytest.raises(ProviderUnavailableError):
            adapter.is_market_open()


def test_provider_analytics_are_preserved_when_present():
    def handler(request):
        if request.url.host == "paper-api.alpaca.markets":
            return standard_handler(request)
        return httpx.Response(
            200,
            json={
                "snapshots": {
                    SYMBOL: {
                        **snapshot(),
                        "impliedVolatility": 0.25,
                        "greeks": {"delta": 0.61, "gamma": 0.034},
                    }
                }
            },
        )

    quote = provider(handler).get_chain("AAPL").quotes[0]
    assert quote.implied_volatility == 0.25
    assert quote.delta == 0.61
    assert quote.gamma == 0.034
    missing = provider(standard_handler).get_chain("AAPL").quotes[0]
    assert missing.implied_volatility is None
    assert missing.delta is None and missing.gamma is None


def test_underlying_price_uses_iex_and_preserves_timestamp_on_cache_hit():
    calls = []

    def handler(request):
        calls.append(request)
        assert request.url.path == "/v2/stocks/AAPL/trades/latest"
        assert request.url.params["feed"] == "iex"
        return httpx.Response(200, json={"trade": {"p": 150.25, "t": NOW.isoformat()}})

    adapter = provider(handler)
    first = adapter.get_underlying_price("AAPL")
    assert first.price == 150.25 and first.as_of == NOW
    first.price = 1
    assert adapter.get_underlying_price("AAPL").price == 150.25
    assert len(calls) == 1


@pytest.mark.parametrize(
    "trade", [None, {}, {"p": 0, "t": NOW.isoformat()}, {"p": 100, "t": "invalid"}]
)
def test_missing_or_invalid_underlying_price_is_unavailable(trade):
    adapter = provider(lambda r: httpx.Response(200, json={"trade": trade}))
    with pytest.raises(ProviderUnavailableError):
        adapter.get_underlying_price("AAPL")


def test_symbol_search_ranks_tickers_matches_names_and_caches():
    calls = []

    def handler(request):
        calls.append(request)
        assert request.url.path == "/v2/assets"
        assert request.url.params["attributes"] == "has_options"
        return httpx.Response(
            200,
            json=[
                {"symbol": "AAPL", "name": "Apple Inc.", "status": "active"},
                {"symbol": "AAP", "name": "Advance Auto Parts", "status": "active"},
                {"symbol": "OLD", "name": "Apple old", "status": "inactive"},
            ],
        )

    adapter = provider(handler)
    assert [a["symbol"] for a in adapter.search_symbols("aap")] == ["AAP", "AAPL"]
    assert adapter.search_symbols("apple") == [{"symbol": "AAPL", "name": "Apple Inc."}]
    assert adapter.search_symbols("unknown") == []
    assert len(calls) == 1


def test_symbol_search_authentication_is_sanitized():
    adapter = provider(lambda r: httpx.Response(401, text="secret response"))
    with pytest.raises(ProviderAuthenticationError):
        adapter.search_symbols("aapl")


def test_expiration_discovery_paginates_beyond_45_days_and_caches():
    calls = []

    def handler(request):
        calls.append(request)
        assert request.url.host == "paper-api.alpaca.markets"
        assert request.url.params["expiration_date_lte"] == "2099-12-31"
        assert request.url.params["status"] == "active"
        second = request.url.params.get("page_token") == "next"
        metadata = contract()
        metadata["expiration_date"] = "2028-01-21" if second else "2026-12-04"
        adjusted = {**metadata, "size": "150"}
        return httpx.Response(
            200,
            json={
                "option_contracts": [metadata, adjusted],
                "next_page_token": None if second else "next",
            },
        )

    adapter = provider(handler)
    dates = adapter.get_expirations("AAPL")
    assert dates == [date(2026, 12, 4), date(2028, 1, 21)]
    dates.clear()
    assert len(adapter.get_expirations("AAPL")) == 2
    assert len(calls) == 2


def test_discovery_empty_and_authentication_failures():
    adapter = provider(lambda r: httpx.Response(200, json={"option_contracts": []}))
    with pytest.raises(SymbolNotFoundError):
        adapter.get_expirations("AAPL")
    adapter = provider(lambda r: httpx.Response(401, text="private upstream response"))
    with pytest.raises(ProviderAuthenticationError):
        adapter.get_expirations("AAPL")


def contract(symbol=SYMBOL):
    return dict(
        symbol=symbol,
        underlying_symbol="AAPL",
        root_symbol="AAPL",
        size="100",
        multiplier="100",
        style="american",
        type="call",
        strike_price="100",
        expiration_date="2026-12-04",
        open_interest="12",
        open_interest_date="2026-12-01",
        deliverables=[dict(type="equity", symbol="AAPL", amount="100")],
    )


def snapshot():
    return dict(
        latestQuote=dict(bp=5.1, ap=5.3, t="2026-12-02T15:59:00Z"),
        latestTrade=dict(p=5.2, t="2026-12-02T15:44:00Z"),
        dailyBar=dict(v=123, t="2026-12-02T05:00:00Z"),
    )


def provider(handler):
    return AlpacaOptionsProvider(
        "test-key",
        "test-secret",
        transport=httpx.MockTransport(handler),
        now=lambda: NOW,
        min_interval=0,
    )


def standard_handler(request):
    assert request.method == "GET"
    assert request.headers["APCA-API-KEY-ID"] == "test-key"
    if request.url.host == "paper-api.alpaca.markets":
        assert request.url.path == "/v2/options/contracts"
        assert request.url.params["show_deliverables"] == "true"
        return httpx.Response(200, json=dict(option_contracts=[contract()], next_page_token=None))
    assert request.url.host == "data.alpaca.markets"
    assert request.url.params["feed"] == "indicative"
    return httpx.Response(200, json=dict(snapshots={SYMBOL: snapshot()}, next_page_token=None))


def test_normalizes_metadata_timestamps_and_provenance():
    result = get_options_chain(
        provider(standard_handler), "AAPL", expiration=None, now=NOW, stale_after_seconds=900
    )
    quote = result.quotes[0]
    assert result.feed == "indicative" and result.is_sample is False
    assert result.expiration_from == NOW.date()
    assert result.expiration_to == date(2027, 1, 16)
    assert result.retrieved_at == NOW
    assert quote.contract.multiplier == 100
    assert quote.contract.strike == 100 and quote.bid == 5.1
    assert quote.volume == 123 and quote.open_interest == 12
    assert quote.last_traded_at < quote.quoted_at
    assert quote.open_interest_date == date(2026, 12, 1)
    assert quote.is_stale is False
    assert "indicative_feed" in quote.quality_flags


def test_both_endpoints_paginate_and_use_exact_expiry():
    calls = []
    second = "AAPL261204C00105000"

    def handler(request):
        calls.append(request)
        assert request.url.params["expiration_date"] == "2026-12-04"
        page2 = request.url.params.get("page_token") == "second-page"
        token = None if page2 else "second-page"
        if "contracts" in request.url.path:
            return httpx.Response(
                200,
                json=dict(
                    option_contracts=[contract(second if page2 else SYMBOL)], next_page_token=token
                ),
            )
        return httpx.Response(
            200,
            json=dict(snapshots={second if page2 else SYMBOL: snapshot()}, next_page_token=token),
        )

    result = provider(handler).get_chain("AAPL", date(2026, 12, 4))
    assert len(result.quotes) == 2 and len(calls) == 4


def test_cache_is_bounded_and_returns_independent_copies():
    calls = []

    def handler(request):
        calls.append(request)
        return standard_handler(request)

    adapter = provider(handler)
    first = adapter.get_chain("AAPL")
    first.quotes.clear()
    second = adapter.get_chain("AAPL")
    assert len(second.quotes) == 1 and len(calls) == 2
    # Expiring a cache entry causes both upstream resources to be refreshed.
    adapter._cache[("AAPL", None)] = (0, second)
    adapter.get_chain("AAPL")
    assert len(calls) == 4


def test_missing_quote_time_never_uses_trade_time_as_fresh_quote():
    def handler(request):
        if "contracts" in request.url.path:
            return standard_handler(request)
        data = snapshot()
        data.pop("latestQuote")
        return httpx.Response(200, json={"snapshots": {SYMBOL: data}})

    result = get_options_chain(
        provider(handler), "AAPL", expiration=None, now=NOW, stale_after_seconds=900
    )
    quote = result.quotes[0]
    assert quote.quoted_at is None and quote.bid is None and quote.is_stale
    assert result.as_of is None
    assert {"missing_timestamp", "missing_bid", "missing_ask"} <= set(quote.quality_flags)


def test_missing_snapshot_and_adjusted_contract_are_explicit():
    def handler(request):
        if "contracts" in request.url.path:
            adjusted = deepcopy(contract())
            adjusted["size"] = "10"
            return httpx.Response(200, json={"option_contracts": [contract(), adjusted]})
        return httpx.Response(200, json={"snapshots": {}})

    result = provider(handler).get_chain("AAPL")
    assert len(result.quotes) == 1
    assert "missing_snapshot" in result.quotes[0].quality_flags
    assert any("Excluded 1" in warning for warning in result.warnings)


@pytest.mark.parametrize(
    "status,error",
    [
        (401, ProviderAuthenticationError),
        (403, ProviderEntitlementError),
        (429, ProviderRateLimitError),
        (500, ProviderUnavailableError),
        (302, ProviderUnavailableError),
    ],
)
def test_upstream_failures_are_sanitized_and_not_cached(status, error):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(status, json={"message": "private-server-message"})

    adapter = provider(handler)
    with pytest.raises(error) as failure:
        adapter.get_chain("AAPL")
    assert "private-server-message" not in str(failure.value)
    assert len(adapter._cache) == 0
    if status == 429:
        with pytest.raises(ProviderRateLimitError):
            adapter.get_chain("AAPL")
        assert len(calls) == 1


def test_pagination_cycle_fails_instead_of_returning_partial_data():
    adapter = provider(
        lambda request: httpx.Response(
            200,
            json={
                "option_contracts": [contract()],
                "next_page_token": "loop",
            },
        )
    )
    with pytest.raises(ProviderCapacityError):
        adapter.get_chain("AAPL")


def test_network_timeout_is_safe():
    def handler(request):
        raise httpx.ReadTimeout("private request details", request=request)

    with pytest.raises(ProviderUnavailableError) as failure:
        provider(handler).get_chain("AAPL")
    assert "private" not in str(failure.value)


def test_empty_contracts_are_not_synthetic_fallback():
    with pytest.raises(SymbolNotFoundError):
        provider(lambda request: httpx.Response(200, json={"option_contracts": []})).get_chain(
            "AAPL"
        )


def test_alpaca_route_and_missing_credentials(client):
    response = client.get("/api/v1/options/chains/AAPL?provider=alpaca")
    assert response.status_code == 503
    assert "credentials are missing" in response.json()["detail"]
    client.app.state.alpaca_provider = provider(standard_handler)
    response = client.get("/api/v1/options/chains/AAPL?provider=alpaca")
    assert response.status_code == 200 and response.json()["feed"] == "indicative"
    assert client.get("/api/v1/options/chains/DEMO").json()["is_sample"] is True


def test_secret_settings_load_aliases_without_exposing_values(tmp_path):
    path = tmp_path / ".env"
    path.write_text("ALPACA_API_KEY=test-key\nALPACA_SECRET_KEY=test-secret\n", encoding="utf-8")
    settings = Settings(_env_file=path)
    assert settings.alpaca_api_key.get_secret_value() == "test-key"
    assert "test-secret" not in repr(settings)
    assert "test-secret" not in settings.model_dump_json()
