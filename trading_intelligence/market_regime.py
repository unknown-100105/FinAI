"""Deterministic, dependency-free market regime diagnostics.

This module labels observed OHLC closes for strategy screening. It is not a
forecast, a trading signal, or evidence of an exploitable edge. Callers must
supply trusted, point-in-time bars and enforce portfolio risk independently.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from math import expm1, isfinite, log, sqrt
from typing import Iterable, Optional, Sequence


@dataclass(frozen=True)
class RegimeResult:
    regime: str
    decision: str
    reason: str
    observations: int
    trend_strength: Optional[float]
    annualized_volatility: Optional[float]
    latest_close: Optional[float]
    data_age_seconds: Optional[float]


def classify_market_regime(
    closes: Iterable[float],
    *,
    observed_at: Optional[datetime],
    now: Optional[datetime] = None,
    max_age_seconds: float = 300.0,
    min_observations: int = 30,
    annualization_periods: float = 252.0,
    trend_threshold: float = 0.015,
    volatility_threshold: float = 0.35,
) -> RegimeResult:
    """Classify a close series as TRENDING, MEAN_REVERTING, HIGH_VOLATILITY,
    or UNCLASSIFIED. Missing/stale/invalid evidence always abstains.

    Trend strength is the absolute endpoint return over the sample. Volatility
    is population standard deviation of log returns annualized by sqrt(periods).
    Thresholds are screening heuristics and must be validated per instrument
    and timeframe before any strategy use.
    """
    try:
        values = tuple(float(value) for value in closes)
    except (TypeError, ValueError, OverflowError):
        values = ()
    if len(values) < min_observations or any(not isfinite(v) or v <= 0 for v in values):
        return RegimeResult("UNCLASSIFIED", "NO_TRADE", "INSUFFICIENT_OR_INVALID_BARS",
                            len(values), None, None, values[-1] if values else None, None)
    if observed_at is None or observed_at.tzinfo is None or observed_at.utcoffset() is None:
        return RegimeResult("UNCLASSIFIED", "NO_TRADE", "TRUSTED_TIMESTAMP_REQUIRED",
                            len(values), None, None, values[-1], None)
    clock = now or datetime.now(timezone.utc)
    if clock.tzinfo is None or clock.utcoffset() is None:
        return RegimeResult("UNCLASSIFIED", "NO_TRADE", "AWARE_CLOCK_REQUIRED",
                            len(values), None, None, values[-1], None)
    age = (clock - observed_at).total_seconds()
    if age < -30 or age > max_age_seconds:
        return RegimeResult("UNCLASSIFIED", "NO_TRADE", "STALE_OR_FUTURE_DATA",
                            len(values), None, None, values[-1], age)
    if (not isfinite(max_age_seconds) or max_age_seconds < 0
            or not isfinite(annualization_periods) or annualization_periods <= 0
            or not isfinite(trend_threshold) or trend_threshold < 0
            or not isfinite(volatility_threshold) or volatility_threshold < 0):
        return RegimeResult("UNCLASSIFIED", "NO_TRADE", "INVALID_CONFIGURATION",
                            len(values), None, None, values[-1], age)

    # Subtract logarithms rather than dividing prices first: two finite positive
    # floats can still produce an infinite/zero ratio through overflow/underflow.
    log_returns = tuple(log(values[i]) - log(values[i - 1])
                        for i in range(1, len(values)))
    average = sum(log_returns) / len(log_returns)
    variance = sum((value - average) ** 2 for value in log_returns) / len(log_returns)
    volatility = sqrt(variance) * sqrt(annualization_periods)
    log_move = log(values[-1]) - log(values[0])
    try:
        trend = abs(expm1(log_move))
    except OverflowError:
        trend = float("inf")
    if not isfinite(volatility) or not isfinite(trend):
        return RegimeResult("UNCLASSIFIED", "NO_TRADE", "NON_FINITE_DERIVED_METRIC",
                            len(values), None, None, values[-1], age)
    direction = "UP" if log_move > 0 else "DOWN" if log_move < 0 else "FLAT"

    if volatility >= volatility_threshold:
        regime = "HIGH_VOLATILITY"
    elif trend >= trend_threshold:
        regime = f"TRENDING_{direction}"
    else:
        regime = "MEAN_REVERTING"
    return RegimeResult(regime, "SCREEN_ONLY", "HEURISTIC_REGIME_LABEL",
                        len(values), trend, volatility, values[-1], age)
