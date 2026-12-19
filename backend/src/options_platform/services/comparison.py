"""Deterministic comparison of defined-risk positions at expiration."""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import combinations, product
from math import sqrt

from fastapi import HTTPException
from pydantic import ValidationError

from options_platform.domain.strategies import expiry_pnl, payoff_metrics, probability_of_profit
from options_platform.schemas.chains import OptionsChain
from options_platform.schemas.options import OptionQuote
from options_platform.schemas.research import BuildRequest, Candidate, Intent, Sizing
from options_platform.schemas.strategies import StrategyLeg, StrategyRequest
from options_platform.services.ai_research import DNARequest, dna
from options_platform.services.strategies import analyze_strategy, position_from

METRICS = (
    "scenario_profit",
    "return_on_risk",
    "probability",
    "downside_protection",
    "liquidity",
    "horizon_alignment",
)
PRESETS = {
    "balanced": (25, 20, 20, 20, 10, 5),
    "lower_loss": (10, 10, 20, 45, 10, 5),
    "scenario_profit": (50, 25, 5, 5, 10, 5),
    "probability": (10, 10, 55, 10, 10, 5),
}
MOVES = {
    "moderately_bullish": 0.5,
    "bullish": 1,
    "moderately_bearish": -0.5,
    "bearish": -1,
    "neutral": 0,
    "volatile": 1.5,
}


def weights_for(intent: Intent):
    weights = dict(zip(METRICS, PRESETS[intent.priority], strict=True))
    if intent.risk_preference == "conservative":
        weights["downside_protection"] += 10
        weights["scenario_profit"] -= 5
        weights["return_on_risk"] -= 5
    elif intent.risk_preference == "aggressive":
        shift = min(10, weights["downside_protection"])
        weights["downside_protection"] -= shift
        weights["scenario_profit"] += shift
    return weights


def scenario_targets(body: BuildRequest, spot: float) -> list[float]:
    i = body.intent
    factor = MOVES[i.outlook]
    if i.target_price is not None and i.expected_move_pct is not None:
        raise HTTPException(422, "Enter a price target or a percentage move, not both.")
    if i.target_price is not None:
        move = i.target_price - spot
    elif i.expected_move_pct is not None:
        move = spot * (i.expected_move_pct / 100)
    else:
        move = spot * factor * body.assumed_volatility * sqrt(i.horizon_days / 365)
    if i.outlook == "volatile":
        if not 0 < abs(move) <= spot:
            raise HTTPException(422, "Choose a two-sided move above 0% and at most 100%.")
        return [spot - abs(move), spot + abs(move)]
    if (factor == 0 and move != 0) or (factor != 0 and factor * move <= 0) or move < -spot:
        raise HTTPException(422, "Choose a feasible price target consistent with your outlook.")
    return [i.target_price if i.target_price is not None else spot + move]


SNAPSHOT_MAX_AGE = timedelta(days=4)
SNAPSHOT_WINDOW = timedelta(minutes=30)


def usable(q: OptionQuote, sample: bool, snapshot_since: datetime | None = None):
    return (
        q.contract.currency == "USD"
        and q.contract.multiplier == 100
        and q.bid is not None
        and q.ask is not None
        and q.bid <= q.ask
        and q.ask > 0
        and q.is_sample == sample
        and (
            sample
            or (
                q.quoted_at is not None
                and (not q.is_stale if snapshot_since is None else q.quoted_at >= snapshot_since)
                and "future_timestamp" not in q.quality_flags
            )
        )
    )


def strikes(quotes, option_type, anchors):
    # Round-robin nearest neighbors so a dense region cannot crowd out the target.
    pool = [q for q in quotes if q.contract.option_type == option_type]
    by_anchor = [
        sorted(
            pool,
            key=lambda q: (
                abs(q.contract.strike - a),
                q.contract.strike,
                q.ask - q.bid,
                q.contract_symbol or "",
            ),
        )
        for a in sorted(set(anchors))
    ]
    chosen = {}
    for neighbors in zip(*by_anchor, strict=True):
        for q in neighbors:
            chosen.setdefault(q.contract.strike, q)
            if len(chosen) == 40:
                return [chosen[k] for k in sorted(chosen)]
    return [chosen[k] for k in sorted(chosen)]


def structures(outlook, calls, puts, spot):
    if outlook.endswith("bullish"):
        for q in calls:
            yield "long_call", [(q, "buy")]
        for kind, pool in (("bull_call_spread", calls), ("bull_put_spread", puts)):
            for lo, hi in combinations(pool, 2):
                yield kind, [(lo, "buy"), (hi, "sell")]
    elif outlook.endswith("bearish"):
        for q in puts:
            yield "long_put", [(q, "buy")]
        for kind, pool in (("bear_put_spread", puts), ("bear_call_spread", calls)):
            for lo, hi in combinations(pool, 2):
                yield kind, [(lo, "sell"), (hi, "buy")]
    elif outlook == "volatile":
        for p, c in product(puts, calls):
            if p.contract.strike == c.contract.strike:
                yield "straddle", [(p, "buy"), (c, "buy")]
            elif p.contract.strike < spot < c.contract.strike:
                yield "strangle", [(p, "buy"), (c, "buy")]
    elif outlook == "neutral":
        lower = [p for p in puts if p.contract.strike < spot][-12:]
        upper = [c for c in calls if c.contract.strike > spot][:12]
        for (pl, ph), (cl, ch) in product(combinations(lower, 2), combinations(upper, 2)):
            yield "iron_condor", [(pl, "buy"), (ph, "sell"), (cl, "sell"), (ch, "buy")]


@dataclass
class Match:
    request: StrategyRequest
    quotes: list[OptionQuote]
    days: int
    pnls: list[float]
    metrics: dict[str, float]
    percentiles: dict[str, float] = field(default_factory=dict)
    score: float = 0

    @property
    def expiration(self):
        return self.request.legs[0].contract.expiration


def rank(matches: list[Match], weights):
    for key in METRICS:
        values = sorted(m.metrics[key] for m in matches)
        for m in matches:
            value = m.metrics[key]
            # Midrank of ties, 0 to 100. A singleton supplies no relative advantage.
            midpoint = (bisect_left(values, value) + bisect_right(values, value) - 1) / 2
            m.percentiles[key] = 100 * midpoint / (len(values) - 1) if len(values) > 1 else 50
    for m in matches:
        m.score = round(sum(m.percentiles[k] * weights[k] for k in METRICS) / 100, 8)
    matches.sort(
        key=lambda m: (
            -m.score,
            -m.metrics["downside_protection"],
            -m.metrics["liquidity"],
            m.expiration,
            m.request.kind,
            tuple(leg.contract.strike for leg in m.request.legs),
        )
    )


def size_position(body, match, analysis, targets):
    loss = round(analysis.max_loss, 8)
    cap = body.intent.available_capital
    units = min(1000, int(body.intent.max_loss / loss + 1e-10))
    if cap is not None:
        units = min(units, int(cap / round(analysis.capital_required, 8) + 1e-10))
    while units >= 1:
        scaled = StrategyRequest(
            **{
                **match.request.model_dump(),
                "legs": [leg.model_copy(update={"quantity": units}) for leg in match.request.legs],
            }
        )
        totals = analyze_strategy(scaled)
        if round(totals.max_loss, 8) <= body.intent.max_loss and (
            cap is None or round(totals.capital_required, 8) <= cap
        ):
            position = position_from(scaled)
            return Sizing(
                max_units=units,
                max_loss=round(totals.max_loss, 8),
                capital_required=round(totals.capital_required, 8),
                scenario_profit=round(min(expiry_pnl(position, s) for s in targets), 8),
            )
        units -= 1
    raise ValueError("Eligible strategy failed sizing validation")


def describe(body, m, number, winner, spot, targets, weights):
    analysis = analyze_strategy(m.request)
    profile = dna(
        DNARequest(
            strategy=m.request,
            spot=spot,
            days=m.days,
            volatility=body.assumed_volatility,
            portfolio_value=body.portfolio_value,
        ),
        m.quotes,
    )
    strong = max(METRICS, key=lambda k: weights[k] * m.percentiles[k])
    weak = min(METRICS, key=lambda k: m.percentiles[k])
    facts = {
        "scenario_profit": f"${min(m.pnls):,.2f} scenario profit",
        "return_on_risk": f"{m.metrics['return_on_risk']:.1%} scenario return on risk",
        "probability": f"{m.metrics['probability']:.1%} modeled probability of profit",
        "downside_protection": f"${analysis.max_loss:,.2f} maximum loss",
        "liquidity": f"{-m.metrics['liquidity']:.1%} widest relative bid/ask spread",
        "horizon_alignment": f"{m.days} days to expiration",
    }
    reason = f"The largest score contribution comes from {facts[strong]}."
    if m.percentiles[weak] < m.percentiles[strong]:
        reason += f" Its weakest relative result is {facts[weak]}."
    if len(set(m.percentiles.values())) == 1:
        reason = "All metrics have the same relative standing in this search."
    reason += " Gains are capped." if not analysis.unlimited_profit else " Gains are uncapped."
    if any(
        leg.side == "sell" and leg.contract.exercise_style == "american" for leg in m.request.legs
    ):
        reason += " A short leg may be assigned early."
    return Candidate(
        strategy=m.request,
        analysis=analysis,
        dna=profile,
        quotes=m.quotes,
        expiration=m.expiration,
        days=m.days,
        rank=number,
        family_winner=winner,
        score=round(m.score, 2),
        percentiles=m.percentiles,
        scenario_pnls=m.pnls,
        scenario_profit=min(m.pnls),
        return_on_risk=m.metrics["return_on_risk"],
        probability_of_profit=m.metrics["probability"],
        max_relative_spread=-m.metrics["liquidity"],
        sizing=size_position(body, m, analysis, targets),
        rationale=reason,
    )


def compare(
    body: BuildRequest,
    chains: list[tuple[OptionsChain, int]],
    spot: float,
    targets: list[float],
    *,
    snapshot_since: datetime | None = None,
):
    i = body.intent
    weights = weights_for(i)
    excluded = dict(invalid_structure=0, loss_limit=0, capital_limit=0, scenario=0)
    matches = []
    rejected_quotes = 0
    distance = spot * body.assumed_volatility * sqrt(i.horizon_days / 365)
    anchors = [spot, *targets, max(0, spot - distance), spot + distance]
    for chain, days in chains:
        valid = [
            q
            for q in chain.quotes
            if usable(q, i.symbol == "DEMO" and chain.is_sample, snapshot_since)
        ]
        rejected_quotes += len(chain.quotes) - len(valid)
        # Condor wings use the closest strikes on each side even on very dense chains.
        if i.outlook == "neutral":
            calls = strikes([q for q in valid if q.contract.strike > spot], "call", [spot])
            puts = strikes([q for q in valid if q.contract.strike < spot], "put", [spot])
        else:
            calls = strikes(valid, "call", anchors)
            puts = strikes(valid, "put", anchors)
        for kind, specs in structures(i.outlook, calls, puts, spot):
            if any(side == "sell" and q.bid <= 0 for q, side in specs):
                excluded["invalid_structure"] += 1
                continue
            try:
                request = StrategyRequest(
                    kind=kind,
                    fee_per_contract=body.fee_per_contract,
                    legs=[
                        StrategyLeg(
                            contract=q.contract,
                            side=side,
                            quantity=1,
                            premium=q.ask if side == "buy" else q.bid,
                        )
                        for q, side in specs
                    ],
                )
            except ValidationError:
                excluded["invalid_structure"] += 1
                continue
            position = position_from(request)
            payoff = payoff_metrics(position)
            loss = round(payoff["max_loss"] or 0, 8)
            if (
                loss <= 0
                or payoff["unlimited_loss"]
                or not (payoff["unlimited_profit"] or payoff["max_profit"])
            ):
                excluded["invalid_structure"] += 1
                continue
            if loss > i.max_loss:
                excluded["loss_limit"] += 1
                continue
            # All supported option-only structures reserve modeled maximum loss.
            if i.available_capital is not None and loss > i.available_capital:
                excluded["capital_limit"] += 1
                continue
            pnls = [round(expiry_pnl(position, s), 8) for s in targets]
            if min(pnls) <= 0:
                excluded["scenario"] += 1
                continue
            quotes = [q for q, _ in specs]
            spread = max((q.ask - q.bid) / max((q.ask + q.bid) / 2, 0.01) for q in quotes)
            probability = probability_of_profit(
                position, spot, days / 365, 0.05, 0, body.assumed_volatility
            )
            metrics = dict(
                scenario_profit=min(pnls),
                return_on_risk=min(pnls) / loss,
                probability=probability,
                downside_protection=-loss,
                liquidity=-spread,
                horizon_alignment=-abs(days - i.horizon_days),
            )
            matches.append(Match(request, quotes, days, pnls, metrics))
    rank(matches, weights)
    seen = set()
    selected = []
    for number, m in enumerate(matches, 1):
        winner = m.request.kind not in seen
        if number <= 6 or winner:
            selected.append(describe(body, m, number, winner, spot, targets, weights))
            seen.add(m.request.kind)
    return dict(
        weights=weights,
        eligible=len(matches),
        excluded=excluded,
        evaluated=sum(excluded.values()) + len(matches),
        quotes_excluded=rejected_quotes,
        candidates=selected,
    )
