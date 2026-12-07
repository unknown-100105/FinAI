"""Fail-closed correlation guard for proposed portfolio additions.

This is a deterministic screening primitive over caller-supplied estimates.
It does not estimate correlations or authenticate market data.
"""
from __future__ import annotations

from math import isfinite
from typing import Mapping, Sequence


def screen_correlated_exposure(
    symbols: Sequence[str],
    correlations: Sequence[Sequence[float]],
    *,
    max_absolute_correlation: float = 0.90,
) -> dict:
    """Return NO_TRADE when proposed instruments exceed a pairwise limit.

    The matrix must be square, symmetric, finite, bounded to [-1, 1], and
    have a unit diagonal. Missing/invalid matrices are rejected, never treated
    as zero correlation.
    """
    if isinstance(max_absolute_correlation, bool):
        raise ValueError("max_absolute_correlation must be numeric")
    try:
        limit = float(max_absolute_correlation)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("max_absolute_correlation must be numeric") from None
    if not isfinite(limit) or not 0 <= limit <= 1:
        raise ValueError("max_absolute_correlation must be in [0, 1]")
    if not isinstance(symbols, Sequence) or isinstance(symbols, (str, bytes)):
        raise ValueError("symbols must be a sequence")
    normalized = []
    for raw in symbols:
        if not isinstance(raw, str):
            raise ValueError("symbols must contain text")
        symbol = raw.strip().upper()
        if not symbol or len(symbol) > 24:
            raise ValueError("symbols must be non-empty and at most 24 characters")
        if symbol in normalized:
            raise ValueError("symbols must be unique after normalization")
        normalized.append(symbol)
    n = len(normalized)
    if n < 2 or n > 100:
        raise ValueError("between 2 and 100 symbols are required")
    if not isinstance(correlations, Sequence) or len(correlations) != n:
        raise ValueError("correlation matrix dimensions must match symbols")
    matrix = []
    for row in correlations:
        if not isinstance(row, Sequence) or isinstance(row, (str, bytes)) or len(row) != n:
            raise ValueError("correlation matrix must be square")
        values = []
        for raw in row:
            if isinstance(raw, bool):
                raise ValueError("correlations must be numeric, not boolean")
            try:
                value = float(raw)
            except (TypeError, ValueError, OverflowError):
                raise ValueError("correlations must be numeric") from None
            if not isfinite(value) or not -1 <= value <= 1:
                raise ValueError("correlations must be finite and in [-1, 1]")
            values.append(value)
        matrix.append(values)
    for i in range(n):
        if abs(matrix[i][i] - 1.0) > 1e-6:
            raise ValueError("correlation matrix diagonal must equal 1")
        for j in range(i + 1, n):
            if abs(matrix[i][j] - matrix[j][i]) > 1e-6:
                raise ValueError("correlation matrix must be symmetric")
    # Pairwise-valid values do not necessarily form a mathematically valid
    # correlation matrix. Enforce positive semidefiniteness before using it
    # for portfolio screening; inconsistent pair estimates must fail closed.
    lower = [[0.0] * n for _ in range(n)]
    tolerance = 1e-10
    for i in range(n):
        for j in range(i + 1):
            residual = matrix[i][j] - sum(lower[i][k] * lower[j][k] for k in range(j))
            if i == j:
                if residual < -tolerance:
                    raise ValueError("correlation matrix must be positive semidefinite")
                lower[i][j] = residual ** 0.5 if residual > tolerance else 0.0
            elif lower[j][j] > tolerance:
                lower[i][j] = residual / lower[j][j]
            elif abs(residual) > tolerance:
                raise ValueError("correlation matrix must be positive semidefinite")

    pairs = []
    for i in range(n):
        for j in range(i + 1, n):
            value = matrix[i][j]
            pairs.append({
                "symbol_a": normalized[i],
                "symbol_b": normalized[j],
                "correlation": value,
                "absolute_correlation": abs(value),
                "decision": "NO_TRADE" if abs(value) > limit else "WITHIN_LIMIT",
            })
    blocked = [pair for pair in pairs if pair["decision"] == "NO_TRADE"]
    return {
        "status": "NO_TRADE" if blocked else "SCREENED",
        "reason": "CORRELATED_EXPOSURE_LIMIT" if blocked else None,
        "max_absolute_correlation": limit,
        "pairs": pairs,
        "blocked_pairs": blocked,
        "data_origin": "caller_supplied_estimates",
        "warning": "Screening only; estimates require point-in-time provenance and are not a portfolio risk guarantee.",
    }
