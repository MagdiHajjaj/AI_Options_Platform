from datetime import UTC, datetime, timedelta
from time import monotonic

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from options_platform.api.routes.ai import retrieve_comparison
from options_platform.core.config import Settings
from options_platform.main import create_app
from options_platform.providers.base import ProviderUnavailableError
from options_platform.providers.fixture import FixtureOptionsProvider
from options_platform.schemas.chains import ChainSnapshot, UnderlyingPrice
from options_platform.schemas.options import OptionContract, OptionQuote
from options_platform.schemas.research import BuildRequest
from options_platform.services.comparison import scenario_targets, strikes, usable


def request(**kwargs):
    intent = dict(
        symbol="DEMO",
        current_price=100,
        outlook="moderately_bullish",
        horizon_days=80,
        max_loss=600,
        objective="Compare",
        risk_preference="balanced",
    )
    intent.update(kwargs)
    return BuildRequest(intent=intent)


def demo(fee=0, **kwargs):
    body = request(**kwargs)
    body.fee_per_contract = fee
    return retrieve_comparison(
        body, FixtureOptionsProvider(), datetime.now(UTC), monotonic() + 45, 900
    )


def test_priorities_risk_and_family_winners():
    baseline = demo()
    lower = demo(priority="lower_loss")
    profit = demo(priority="scenario_profit")
    probability = demo(priority="probability")
    assert lower.candidates[0].analysis.max_loss < profit.candidates[0].analysis.max_loss
    assert profit.candidates[0].scenario_profit > baseline.candidates[0].scenario_profit
    assert (
        probability.candidates[0].probability_of_profit
        > baseline.candidates[0].probability_of_profit
    )
    assert (
        demo(risk_preference="conservative").candidates[0].analysis.max_loss
        < demo(risk_preference="aggressive").candidates[0].analysis.max_loss
    )
    assert [c.rank for c in baseline.candidates[:6]] == list(range(1, 7))
    assert baseline.candidates[-1].rank > 6 and baseline.candidates[-1].family_winner
    assert len({c.strategy.kind for c in baseline.candidates if c.family_winner}) == 3
    assert baseline.candidates[0].sizing.max_units == 2
    assert baseline.candidates[0].sizing.max_loss == 460
    assert baseline.candidates[0].sizing.scenario_profit == 540
    assert (
        baseline.candidates[0].percentiles["scenario_profit"]
        == (baseline.candidates[1].percentiles["scenario_profit"])
    )
    for result in (baseline, lower, profit, probability):
        assert sum(result.weights.values()) == 100
        for c in result.candidates:
            assert c.score == pytest.approx(
                sum(c.percentiles[k] * w for k, w in result.weights.items()) / 100, abs=0.006
            )
            assert c.sizing.max_loss <= 600
    assert baseline.candidates == demo().candidates
    stronger = demo(outlook="bullish")
    assert stronger.targets[0] - 100 == pytest.approx(2 * (baseline.targets[0] - 100))
    assert [c.strategy for c in stronger.candidates[:6]] != [
        c.strategy for c in baseline.candidates[:6]
    ]


def test_fees_deadline_capital_and_scenario_filters():
    limits = dict(horizon_mode="within", horizon_days=45, max_loss=300, available_capital=5000)
    result = demo(**limits)
    assert result.targets == pytest.approx([104.38904302])
    assert result.quotes_excluded == 2
    assert [round(c.analysis.max_loss) for c in result.candidates] == [230, 300]
    assert all("assigned early" in c.rationale for c in result.candidates)
    charged = demo(fee=1, **limits)
    assert len(charged.candidates) == 1 and charged.candidates[0].sizing.max_loss == 232
    assert charged.candidates[0].score == 50
    assert set(charged.candidates[0].percentiles.values()) == {50}
    assert charged.excluded["loss_limit"] == result.excluded["loss_limit"] + 1
    smaller = demo(available_capital=231, max_loss=600, fee=1)
    assert not smaller.candidates and smaller.excluded["capital_limit"] > 0
    assert demo(available_capital=450, fee=1).candidates[0].sizing.max_units == 1
    assert demo(horizon_mode="within", horizon_days=44).searched_expirations == []
    none = demo(outlook="volatile", expected_move_pct=2, max_loss=2000)
    assert none.eligible == 0 and none.evaluated == none.excluded["scenario"]
    both = demo(outlook="volatile", expected_move_pct=15, max_loss=2000)
    assert both.targets == [85, 115] and both.candidates
    assert all(min(c.scenario_pnls) == c.scenario_profit > 0 for c in both.candidates)
    assert any(c.strategy.kind == "bear_call_spread" for c in demo(outlook="bearish").candidates)


def test_sizing_respects_contract_limit_and_exact_cap_with_fees():
    assert demo(max_loss=1_000_000).candidates[0].sizing.max_units == 1000
    sized = demo(fee=1, available_capital=464).candidates[0].sizing
    assert sized.max_units == 2
    assert sized.capital_required == sized.max_loss == 464
    assert sized.scenario_profit == 536


def test_scenario_validation():
    assert scenario_targets(request(target_price=105), 100) == [105]
    assert scenario_targets(request(outlook="bearish", expected_move_pct=-3), 100) == [97]
    assert scenario_targets(request(outlook="neutral"), 100) == [100]
    for args in (
        dict(target_price=95),
        dict(expected_move_pct=-2),
        dict(expected_move_pct=2, target_price=102),
    ):
        with pytest.raises(HTTPException) as exc:
            scenario_targets(request(**args), 100)
        assert exc.value.status_code == 422
    with pytest.raises(ValidationError):
        request(available_capital=-1)


class Market:
    """Dense synthetic chain for testing real-symbol routing without external traffic."""

    def __init__(self):
        self.now = datetime.now(UTC)
        self.dates = [self.now.date() + timedelta(days=d) for d in (14, 27, 35, 45, 46)]
        self.failed = set()
        self.calls = []
        self.open = True
        self.clock_calls = 0

    def is_market_open(self):
        self.clock_calls += 1
        if self.open is None:
            raise ProviderUnavailableError()
        return self.open

    def get_underlying_price(self, symbol):
        return UnderlyingPrice(symbol=symbol, price=100, as_of=self.now, source="alpaca_iex")

    def get_expirations(self, symbol):
        return self.dates

    def get_chain(self, symbol, expiration):
        self.calls.append(expiration)
        if expiration in self.failed:
            raise ProviderUnavailableError()
        quotes = []
        for strike in range(70, 131):
            for kind in ("put", "call"):
                intrinsic = max(0, (100 - strike) * (1 if kind == "call" else -1))
                price = intrinsic + 27 / (10 + abs(100 - strike))
                contract = OptionContract(
                    underlying=symbol,
                    expiration=expiration,
                    strike=strike,
                    option_type=kind,
                    exercise_style="european",
                    currency="USD",
                    multiplier=100,
                )
                quotes.append(
                    OptionQuote(
                        contract=contract,
                        bid=price - 0.05,
                        ask=price + 0.05,
                        quoted_at=self.now,
                        source="mock",
                        is_sample=False,
                        is_stale=False,
                    )
                )
        return ChainSnapshot(
            symbol=symbol, source="mock", is_sample=False, as_of=self.now, quotes=quotes
        )


def test_auto_mode_resolves_each_build_and_manual_modes_skip_clock():
    market = Market()
    body = request(symbol="TSLA", current_price=None)

    def build():
        return retrieve_comparison(body, market, datetime.now(UTC), monotonic() + 45, 900)

    assert body.quote_mode == "auto"
    result = build()
    assert result.market_open is True and result.quote_mode == "fresh"
    assert result.requested_quote_mode == "auto"
    market.open = False
    market.now -= timedelta(hours=2)
    result = build()
    assert result.market_open is False and result.quote_mode == "snapshot"
    assert result.candidates and result.requested_quote_mode == "auto"
    body.quote_mode = "fresh"
    with pytest.raises(HTTPException, match="stale"):
        build()
    market.open = True
    body.quote_mode = "snapshot"
    assert build().quote_mode == "snapshot"
    assert market.clock_calls == 2


def test_auto_fails_closed_on_clock_failure_and_rejects_stale_chains_when_open():
    market = Market()
    body = request(symbol="AAPL", current_price=None)

    def build():
        return retrieve_comparison(body, market, datetime.now(UTC), monotonic() + 45, 900)

    market.open = None
    result = build()
    assert result.market_open is None and result.quote_mode == "fresh"
    assert any("Market status unavailable" in warning for warning in result.warnings)
    market.now -= timedelta(hours=2)
    with pytest.raises(HTTPException, match="Market status is unavailable"):
        build()
    market.open = True
    body.intent.current_price = 100
    result = build()
    assert result.quote_mode == "fresh" and not result.candidates
    assert "Latest snapshot" in result.warnings[0]


def test_manual_snapshot_keeps_stale_flags():
    market = Market()
    market.now -= timedelta(hours=2)
    body = request(symbol="TSLA", current_price=None, horizon_days=30)

    def build():
        return retrieve_comparison(body, market, datetime.now(UTC), monotonic() + 45, 900)

    with pytest.raises(HTTPException, match="Latest snapshot"):
        build()
    body.quote_mode = "snapshot"
    result = build()
    assert result.quote_mode == "snapshot"
    assert result.spot_as_of == result.as_of == market.now
    assert result.candidates and all(q.is_stale for c in result.candidates for q in c.quotes)
    assert "Historical research" in result.warnings[0]
    q = result.candidates[0].quotes[0]
    cutoff = market.now - timedelta(minutes=30)
    assert usable(q, False, cutoff)
    assert not usable(
        q.model_copy(update={"quoted_at": cutoff - timedelta(seconds=1)}), False, cutoff
    )
    assert not usable(q.model_copy(update={"quality_flags": ["future_timestamp"]}), False, cutoff)
    assert not usable(q.model_copy(update={"quoted_at": None}), False, cutoff)
    market.now -= timedelta(days=5)
    with pytest.raises(HTTPException, match="stock price is over four days"):
        build()
    body.intent.current_price = 100
    with pytest.raises(HTTPException, match="option quotes from the last four days"):
        build()


def test_apple_prompt_partial_search_and_saved_snapshot(tmp_path, monkeypatch):
    market = Market()
    market.failed = {market.dates[2]}
    app = create_app(
        Settings(_env_file=None, environment="test", database_path=str(tmp_path / "db.sqlite3"))
    )
    app.state.alpaca_provider = market

    def extract(settings, instructions, prompt, schema):
        assert "Apple" in prompt
        assert set(schema["required"]) == set(schema["properties"])
        assert schema["properties"]["available_capital"]["type"] == ["number", "null"]
        return request(
            symbol="AAPL",
            current_price=None,
            horizon_days=45,
            horizon_mode="within",
            max_loss=300,
            available_capital=5000,
        ).intent.model_dump()

    monkeypatch.setattr("options_platform.services.ai_research.openai_json", extract)
    with TestClient(app) as client:
        client.post(
            "/api/v1/auth/register",
            json={"email": "apple@example.org", "password": "synthetic-test-only"},
        )
        response = client.post(
            "/api/v1/ai/parse",
            json={
                "prompt": "I have $5,000 available, expect Apple to increase moderately "
                "within 45 days, and want to limit my loss to $300."
            },
        )
        assert response.status_code == 200
        body = {"intent": response.json()}
        result = client.post("/api/v1/ai/build", json=body).json()
        assert market.calls == market.dates[1:4][::-1]
        assert result["skipped_expirations"] == [market.dates[2].isoformat()]
        assert any("Partial search" in warning for warning in result["warnings"])
        assert result["evaluated"] == 3200
        assert result["eligible"] + sum(result["excluded"].values()) == 3200
        assert {c["strategy"]["kind"] for c in result["candidates"]} == {
            "long_call",
            "bull_call_spread",
            "bull_put_spread",
        }
        for c in result["candidates"]:
            assert c["days"] <= 45 and c["scenario_profit"] > 0
            assert c["sizing"]["max_loss"] <= 300 and c["sizing"]["capital_required"] <= 5000
            assert all(q["contract"]["expiration"] == c["expiration"] for q in c["quotes"])
        saved = client.get("/api/v1/research").json()[0]
        assert saved["id"] == result.pop("research_id")
        assert saved["result"] == result
        market.failed = set(market.dates)
        assert client.post("/api/v1/ai/build", json=body).status_code == 503


def test_strike_coverage_quality_and_condors():
    market = Market()
    quotes = market.get_chain("AAPL", market.dates[3]).quotes
    selected = strikes(quotes, "call", [100, 125, 85])
    assert len(selected) == 40
    assert {85, 100, 125} <= {q.contract.strike for q in selected}
    for change in (
        dict(is_stale=True),
        dict(quality_flags=["future_timestamp"]),
        dict(is_sample=True),
        dict(bid=None),
        dict(ask=0),
    ):
        assert not usable(quotes[0].model_copy(update=change), False)
    result = retrieve_comparison(
        request(symbol="AAPL", outlook="neutral", horizon_days=45),
        market,
        market.now,
        monotonic() + 45,
        900,
    )
    assert result.evaluated == 3 * 66 * 66
    assert result.candidates and all(c.strategy.kind == "iron_condor" for c in result.candidates)
    assert market.calls[1:] == [market.dates[i] for i in (3, 4, 2)]
