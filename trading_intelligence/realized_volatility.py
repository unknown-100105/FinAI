"""Dependency-free realized-volatility baseline for market research.

This is a descriptive close-to-close estimator, not a forward forecast,
implied volatility surface, or trade authorization signal.
"""
from __future__ import annotations

from math import isfinite, log, sqrt
from statistics import stdev
from typing import Sequence


def estimate_realized_volatility(
    close_prices: Sequence[float], *, periods_per_year: float = 252.0
) -> dict[str, float | int | str]:
    """Estimate sample standard deviation of log returns and annualize it.

    Requires at least three closes (two returns) so sample dispersion is
    defined. Prices and annualization periods must be finite and positive.
    Callers are responsible for supplying a consistent instrument/session
    calendar and adjusted, point-in-time prices.
    """
    if isinstance(periods_per_year, bool):
        raise ValueError("periods_per_year must be numeric, not boolean")
    try:
        annualization = float(periods_per_year)
    except (TypeError, ValueError):
        raise ValueError("periods_per_year must be numeric") from None
    if not isfinite(annualization) or not 0 < annualization <= 1_000_000:
        raise ValueError("periods_per_year must be finite and in (0, 1000000]")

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

    returns = [log(prices[i] / prices[i - 1]) for i in range(1, len(prices))]
    period_volatility = stdev(returns)
    annualized = period_volatility * sqrt(annualization)
    return {
        "method": "SAMPLE_STANDARD_DEVIATION_OF_CLOSE_TO_CLOSE_LOG_RETURNS",
        "return_observations": len(returns),
        "periods_per_year": annualization,
        "period_volatility": period_volatility,
        "annualized_realized_volatility": annualized,
        "forecast": False,
        "limitations": (
            "Historical descriptive estimate only; not implied volatility, "
            "a forward forecast, calibrated risk, or a guarantee of future range."
        ),
    }
