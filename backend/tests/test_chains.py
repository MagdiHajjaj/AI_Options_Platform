from datetime import UTC, date, datetime, timedelta

import pytest

from options_platform.api.routes.chains import get_now, get_provider
from options_platform.providers.base import ProviderUnavailableError
from options_platform.providers.fixture import FixtureOptionsProvider
from options_platform.services.chains import get_options_chain

NOW = datetime(2026, 12, 1, 15, 5, tzinfo=UTC)
URL = "/api/v1/options/chains/DEMO"


def test_discover_expirations_without_a_selected_date(client):
    response = client.get("/api/v1/options/expirations/demo?provider=fixture")
    assert response.status_code == 200
    assert response.json() == ["2027-01-15", "2027-02-19"]
    assert client.get("/api/v1/options/expirations/UNKNOWN").status_code == 404


@pytest.fixture
def chain_client(client):
    client.app.dependency_overrides[get_now] = lambda: NOW
    yield client
    client.app.dependency_overrides.clear()


def test_chain_returns_calls_puts_and_expirations(chain_client):
    response = chain_client.get(URL)
    assert response.status_code == 200
    body = response.json()
    assert body["symbol"] == "DEMO"
    assert body["is_sample"] is True
    assert body["available_expirations"] == ["2027-01-15", "2027-02-19"]
    assert len(body["quotes"]) == 12
    assert {q["contract"]["option_type"] for q in body["quotes"]} == {"call", "put"}
    assert all(q["is_sample"] for q in body["quotes"])
    assert all(q["source"] == "synthetic_fixture" for q in body["quotes"])
    assert body["warnings"]


def test_expiration_filter_and_case_normalization(chain_client):
    response = chain_client.get(URL.lower(), params={"expiration": "2027-02-19"})
    assert response.status_code == 200
    body = response.json()
    assert body["symbol"] == "DEMO"
    assert len(body["quotes"]) == 6
    assert all(q["contract"]["expiration"] == "2027-02-19" for q in body["quotes"])
    assert len(body["available_expirations"]) == 2


@pytest.mark.parametrize(
    "url,params,status",
    [
        ("/api/v1/options/chains/UNKNOWN", {}, 404),
        (URL, {"expiration": "2027-03-19"}, 404),
        (URL, {"expiration": "not-a-date"}, 422),
        (URL, {"expiration": "2027-02-30"}, 422),
        ("/api/v1/options/chains/TOO_LONG_SYMBOL_NAME", {}, 422),
        ("/api/v1/options/chains/BAD%20SYMBOL", {}, 422),
    ],
)
def test_invalid_requests(chain_client, url, params, status):
    assert chain_client.get(url, params=params).status_code == status


def test_missing_stale_and_crossed_quotes_are_flagged(chain_client):
    quotes = chain_client.get(URL).json()["quotes"]
    missing, old, crossed = quotes[:3]
    assert missing["bid"] is None
    assert missing["volume"] is None
    assert {"missing_bid", "missing_last", "missing_volume"} <= set(missing["quality_flags"])
    assert missing["is_stale"] is False
    assert old["is_stale"] is True
    assert "stale_quote" in old["quality_flags"]
    assert "crossed_market" in crossed["quality_flags"]
    assert "missing_open_interest" in quotes[-1]["quality_flags"]


@pytest.mark.parametrize("age,stale", [(899, False), (900, False), (901, True)])
def test_staleness_boundary(age, stale):
    snapshot_time = datetime(2026, 12, 1, 15, tzinfo=UTC)
    chain = get_options_chain(
        FixtureOptionsProvider(),
        "DEMO",
        expiration=None,
        now=snapshot_time + timedelta(seconds=age),
        stale_after_seconds=900,
    )
    assert chain.quotes[0].is_stale is stale


def test_future_timestamps_are_flagged():
    chain = get_options_chain(
        FixtureOptionsProvider(),
        "DEMO",
        expiration=None,
        now=datetime(2026, 12, 1, 13, tzinfo=UTC),
        stale_after_seconds=900,
    )
    assert all("future_timestamp" in q.quality_flags for q in chain.quotes)
    assert all(not q.is_stale for q in chain.quotes)


def test_service_does_not_mutate_provider_snapshot():
    snapshot = FixtureOptionsProvider().get_chain("DEMO")
    original = snapshot.model_dump()

    class SharedProvider:
        def get_chain(self, symbol, expiration=None):
            return snapshot

    first = get_options_chain(
        SharedProvider(),
        "DEMO",
        expiration=date(2027, 1, 15),
        now=NOW,
        stale_after_seconds=900,
    )
    second = get_options_chain(
        SharedProvider(),
        "DEMO",
        expiration=date(2027, 1, 15),
        now=NOW,
        stale_after_seconds=900,
    )
    assert first == second
    assert snapshot.model_dump() == original


def test_provider_failure_returns_safe_503(chain_client):
    class BrokenProvider:
        def get_chain(self, symbol, expiration=None):
            raise ProviderUnavailableError("Private provider credentials or internal path")

    chain_client.app.dependency_overrides[get_provider] = lambda: BrokenProvider()
    response = chain_client.get(URL)
    assert response.status_code == 503
    assert response.json() == {"detail": "Options data is temporarily unavailable."}


def test_openapi_documents_chain_and_filter(chain_client):
    spec = chain_client.get("/openapi.json").json()
    endpoint = spec["paths"]["/api/v1/options/chains/{symbol}"]["get"]
    assert {p["name"] for p in endpoint["parameters"]} == {"symbol", "expiration", "provider"}
    assert {"200", "404", "422", "503"} <= endpoint["responses"].keys()
