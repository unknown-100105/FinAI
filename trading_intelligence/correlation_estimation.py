"""Leakage-conscious sample covariance and correlation estimation.

Inputs are caller-supplied aligned simple returns. This module deliberately does
not fetch prices or infer missing observations. Shrinkage toward a diagonal
covariance stabilizes noisy sample correlations without introducing dependencies.
"""
from __future__ import annotations

from math import isfinite, sqrt
from typing import Mapping, Sequence


def _number(value: object, label: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{label} must be numeric, not boolean")
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be numeric") from None
    if not isfinite(result):
        raise ValueError(f"{label} must be finite")
    return result


def estimate_return_risk(
    returns: Mapping[str, Sequence[object]],
    *,
    periods_per_year: object = 252,
    shrinkage: object = 0.10,
) -> dict[str, object]:
    """Estimate annualized volatility and a shrunk correlation matrix.

    All series must have equal length and complete observations. The estimator
    uses sample covariance (ddof=1), then multiplies off-diagonal covariance by
    (1 - shrinkage), equivalent to shrinking toward the diagonal target.
    """
    periods = _number(periods_per_year, "periods_per_year")
    alpha = _number(shrinkage, "shrinkage")
    if periods <= 0 or periods > 100_000 or int(periods) != periods:
        raise ValueError("periods_per_year must be a positive integer <= 100000")
    if not 0 <= alpha <= 1:
        raise ValueError("shrinkage must be in [0, 1]")
    if not isinstance(returns, Mapping) or not 2 <= len(returns) <= 30:
        raise ValueError("returns must contain between 2 and 30 symbols")

    symbols = list(returns)
    series: dict[str, list[float]] = {}
    for raw_symbol in symbols:
        if not isinstance(raw_symbol, str) or not raw_symbol.strip():
            raise ValueError("return series symbols must be non-empty strings")
        symbol = raw_symbol.strip().upper()
        if symbol in series:
            raise ValueError("duplicate symbols after normalization are not allowed")
        values = returns[raw_symbol]
        if not isinstance(values, Sequence) or isinstance(values, (str, bytes)):
            raise ValueError(f"returns for {symbol} must be an array")
        if not 20 <= len(values) <= 5000:
            raise ValueError(f"returns for {symbol} must contain 20 to 5000 observations")
        clean = [_number(value, f"returns[{symbol}]") for value in values]
        if any(value <= -1 for value in clean):
            raise ValueError(f"simple returns for {symbol} must be greater than -1")
        series[symbol] = clean

    lengths = {len(values) for values in series.values()}
    if len(lengths) != 1:
        raise ValueError("all return series must have the same observation count")
    count = lengths.pop()
    names = list(series)
    means = {name: sum(series[name]) / count for name in names}
    covariance: dict[str, dict[str, float]] = {name: {} for name in names}
    for left in names:
        for right in names:
            raw = sum(
                (a - means[left]) * (b - means[right])
                for a, b in zip(series[left], series[right])
            ) / (count - 1)
            covariance[left][right] = raw if left == right else raw * (1 - alpha)

    variances = {name: covariance[name][name] for name in names}
    if any(value < 0 or not isfinite(value) for value in variances.values()):
        raise ValueError("estimated variance is invalid")
    volatilities = {
        name: sqrt(variances[name] * periods) for name in names
    }
    correlations: dict[str, dict[str, float]] = {}
    for left in names:
        correlations[left] = {}
        for right in names:
            denominator = sqrt(variances[left] * variances[right])
            correlations[left][right] = (
                covariance[left][right] / denominator if denominator > 0
                else (1.0 if left == right else 0.0)
            )

    return {
        "status": "ESTIMATED_FROM_SUPPLIED_RETURNS",
        "symbols": names,
        "observations": count,
        "periods_per_year": int(periods),
        "shrinkage_to_diagonal": alpha,
        "annualized_volatility": {
            name: round(volatilities[name], 10) for name in names
        },
        "correlations": {
            left: {right: round(value, 10) for right, value in row.items()}
            for left, row in correlations.items()
        },
        "method": "sample covariance (ddof=1), off-diagonal shrinkage toward diagonal target",
        "limitations": [
            "Returns are caller-supplied, aligned and unadjusted; no source is authenticated.",
            "This is a historical estimator, not a forecast or guarantee under regime shifts.",
            "The fixed shrinkage intensity is user-selected, not statistically optimized.",
            "Use point-in-time data and an untouched holdout before research conclusions.",
        ],
    }
