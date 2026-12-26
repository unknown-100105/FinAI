"""Dependency-free realized-volatility estimators for market research.

Sample volatility is descriptive; EWMA is a one-step conditional estimate.
Neither is implied volatility, calibrated risk, or trade authorization.
"""
from __future__ import annotations
from math import isfinite, log, sqrt
from statistics import stdev
from typing import Sequence


def estimate_realized_volatility(
    close_prices: Sequence[float], *, periods_per_year: float = 252.0,
    estimator: str = "sample", decay_factor: float = 0.94,
) -> dict[str, float | int | str | bool | None]:
    """Estimate annualized sample or EWMA volatility from positive closes."""
    if isinstance(periods_per_year, bool):
        raise ValueError("periods_per_year must be numeric, not boolean")
    try:
        annualization = float(periods_per_year)
    except (TypeError, ValueError):
        raise ValueError("periods_per_year must be numeric") from None
    if not isfinite(annualization) or not 0 < annualization <= 1_000_000:
        raise ValueError("periods_per_year must be finite and in (0, 1000000]")
    if not isinstance(estimator, str) or estimator not in {"sample", "ewma"}:
        raise ValueError("estimator must be 'sample' or 'ewma'")
    if isinstance(decay_factor, bool):
        raise ValueError("decay_factor must be numeric, not boolean")
    try:
        decay = float(decay_factor)
    except (TypeError, ValueError):
        raise ValueError("decay_factor must be numeric") from None
    if not isfinite(decay) or not 0.5 <= decay < 1:
        raise ValueError("decay_factor must be finite and in [0.5, 1)")
    if isinstance(close_prices, (str, bytes)) or len(close_prices) < 3:
        raise ValueError("At least three close prices are required")
    prices: list[float] = []
    for value in close_prices:
        if isinstance(value, bool):
            raise ValueError("close prices must be numeric, not boolean")
        try:
            price = float(value)
        except (TypeError, ValueError):
            raise ValueError("close prices must be numeric") from None
        if not isfinite(price) or price <= 0:
            raise ValueError("close prices must be finite and positive")
        prices.append(price)
    returns = [log(prices[i]) - log(prices[i - 1]) for i in range(1, len(prices))]
    if estimator == "sample":
        period_volatility = stdev(returns)
        forecast = False
        method = "SAMPLE_STANDARD_DEVIATION_OF_CLOSE_TO_CLOSE_LOG_RETURNS"
        reported_decay = None
        half_life = None
    else:
        variance = returns[0] ** 2
        for observed_return in returns[1:]:
            variance = decay * variance + (1.0 - decay) * observed_return**2
        if not isfinite(variance) or variance < 0:
            raise ValueError("EWMA variance is outside the finite numeric domain")
        period_volatility = sqrt(variance)
        forecast = True
        method = "EWMA_ONE_STEP_CONDITIONAL_VOLATILITY_FORECAST"
        reported_decay = decay
        # Number of observations for the weight on an old shock to halve.
        half_life = log(0.5) / log(decay)
    annualized = period_volatility * sqrt(annualization)
    if not isfinite(annualized):
        raise ValueError("Annualized volatility is outside the finite numeric domain")
    return {
        "method": method, "estimator": estimator,
        "return_observations": len(returns), "periods_per_year": annualization,
        "period_volatility": period_volatility,
        "annualized_realized_volatility": annualized,
        "forecast": forecast, "decay_factor": reported_decay,
        "decay_half_life_periods": half_life,
        "limitations": (
            "Historical descriptive estimate only; not implied volatility, "
            "calibrated risk, or a guarantee of future range."
            if estimator == "sample" else
            "One-step EWMA conditional estimate; decay is fixed, not fitted or calibrated."
        ),
    }
