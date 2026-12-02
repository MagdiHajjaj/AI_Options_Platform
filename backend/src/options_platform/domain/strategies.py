"""Piecewise-linear expiration P&L and exact interval-based risk-neutral probability."""

from dataclasses import dataclass
from math import exp, log, sqrt

import numpy as np
from scipy.special import ndtr


@dataclass(frozen=True)
class PayoffLeg:
    strike: float
    is_call: bool
    units: int  # signed contracts * multiplier
    premium: float


@dataclass(frozen=True)
class Position:
    legs: tuple[PayoffLeg, ...]
    shares: int = 0
    stock_entry: float = 0
    fees: float = 0


def expiry_pnl(position: Position, spot: float) -> float:
    return float(
        sum(
            leg.units * (max((spot - leg.strike) * (1 if leg.is_call else -1), 0) - leg.premium)
            for leg in position.legs
        )
        + position.shares * (spot - position.stock_entry)
        - position.fees
    )


def critical_points(position: Position) -> list[float]:
    return sorted({0.0, *(leg.strike for leg in position.legs)})


def tail_slope(position: Position) -> float:
    return position.shares + sum(leg.units for leg in position.legs if leg.is_call)


def payoff_metrics(position: Position) -> dict:
    knots = critical_points(position)
    values = [expiry_pnl(position, s) for s in knots]
    slope = tail_slope(position)
    roots, intervals = [], []
    for left, right, y1, y2 in zip(knots, knots[1:], values, values[1:]):
        if abs(y1) < 1e-9 and abs(y2) < 1e-9:
            intervals.append(dict(lower=left, upper=right))
        elif y1 * y2 < 0:
            roots.append(left - y1 * (right - left) / (y2 - y1))
    roots.extend(s for s, y in zip(knots, values) if abs(y) < 1e-9)
    if slope != 0:
        root = knots[-1] - values[-1] / slope
        if root > knots[-1]:
            roots.append(root)
    elif abs(values[-1]) < 1e-9:
        intervals.append(dict(lower=knots[-1], upper=None))
    return dict(
        max_profit=None if slope > 0 else max(0.0, max(values)),
        unlimited_profit=slope > 0,
        max_loss=None if slope < 0 else max(0.0, -min(values)),
        unlimited_loss=slope < 0,
        break_even_points=sorted(set(roots)),
        break_even_intervals=intervals,
    )


def price_grid(position: Position, spot: float | None = None, points: int = 81) -> list[float]:
    knots = critical_points(position)
    roots = payoff_metrics(position)["break_even_points"]
    high = max(knots[-1] * 1.5, max(roots, default=0) * 1.2, (spot or 0) * 1.5)
    return sorted(
        set(np.linspace(0, high, points).tolist() + knots + roots + ([spot] if spot else []))
    )


def probability_of_profit(
    position: Position, spot: float, time: float, rate: float, dividend: float, volatility: float
) -> float:
    if time == 0 or volatility == 0:
        terminal = spot * exp((rate - dividend) * time)
        return float(expiry_pnl(position, terminal) > 0)
    boundaries = sorted(
        set(critical_points(position) + payoff_metrics(position)["break_even_points"])
    )

    def cdf(price):
        if price is None:
            return 1.0
        if price <= 0:
            return 0.0
        return float(
            ndtr(
                (log(price / spot) - (rate - dividend - volatility**2 / 2) * time)
                / (volatility * sqrt(time))
            )
        )

    total = 0.0
    for lower, upper in zip(boundaries, boundaries[1:] + [None]):
        midpoint = (lower + upper) / 2 if upper is not None else lower + max(1, lower)
        if expiry_pnl(position, midpoint) > 0:
            total += cdf(upper) - cdf(lower)
    return min(1.0, max(0.0, total))
