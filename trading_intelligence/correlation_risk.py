"""Deterministic correlation-aware portfolio volatility checks.

This module consumes explicitly supplied, point-in-time volatility estimates and
a complete correlation matrix. It never estimates correlations from incomplete
prices and never treats missing pairs as zero correlation.
"""
from __future__ import annotations

from math import isfinite, sqrt
from typing import Mapping, Sequence


def _finite(value: object, label: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{label} must be numeric, not boolean")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be numeric") from None
    if not isfinite(number):
        raise ValueError(f"{label} must be finite")
    return number


def _validate_correlation_matrix(
    symbols: Sequence[str], matrix: Mapping[str, Mapping[str, object]]
) -> list[list[float]]:
    if len(set(symbols)) != len(symbols) or not symbols:
        raise ValueError("symbols must be non-empty and unique")
    if set(matrix) != set(symbols):
        raise ValueError("correlation matrix must contain exactly the portfolio symbols")
    values: list[list[float]] = []
    for left in symbols:
        row = matrix.get(left)
        if not isinstance(row, Mapping) or set(row) != set(symbols):
            raise ValueError(f"correlation row {left} must contain every portfolio symbol")
        values.append([_finite(row[right], f"correlation[{left},{right}]") for right in symbols])
    n = len(symbols)
    for i in range(n):
        if abs(values[i][i] - 1.0) > 1e-8:
            raise ValueError("correlation matrix diagonal must equal one")
        for j in range(n):
            if not -1.0 <= values[i][j] <= 1.0:
                raise ValueError("correlations must be in [-1, 1]")
            if abs(values[i][j] - values[j][i]) > 1e-8:
                raise ValueError("correlation matrix must be symmetric")
    # Cholesky-style PSD check with a tolerance for singular matrices.
    lower = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            residual = values[i][j] - sum(lower[i][k] * lower[j][k] for k in range(j))
            if i == j:
                if residual < -1e-8:
                    raise ValueError("correlation matrix must be positive semidefinite")
                lower[i][j] = sqrt(max(0.0, residual))
            elif lower[j][j] > 1e-12:
                lower[i][j] = residual / lower[j][j]
            elif abs(residual) > 1e-8:
                raise ValueError("correlation matrix must be positive semidefinite")
    return values


def assess_portfolio_volatility(
    positions: Sequence[Mapping[str, object]],
    correlations: Mapping[str, Mapping[str, object]],
    *,
    max_annualized_volatility: object,
    candidate: Mapping[str, object] | None = None,
    max_absolute_correlation: object | None = None,
) -> dict[str, object]:
    """Return volatility and an optional fail-closed candidate decision.

    Each position requires symbol, signed portfolio weight (fraction of equity),
    and annualized volatility (fraction, e.g. 0.25 for 25%). The candidate uses
    the same fields. Weights are not normalized: cash/unallocated equity may
    therefore remain outside the risky portfolio.
    """
    cap = _finite(max_annualized_volatility, "max_annualized_volatility")
    if not 0 < cap <= 10:
        raise ValueError("max_annualized_volatility must be in (0, 10]")
    rows = list(positions)
    if candidate is not None:
        rows.append(candidate)
    if not rows or len(rows) > 200:
        raise ValueError("one to 200 positions are required")
    normalized = []
    for row in rows:
        if not isinstance(row, Mapping):
            raise ValueError("each position must be an object")
        symbol = row.get("symbol")
        if not isinstance(symbol, str) or not symbol.strip():
            raise ValueError("position symbol is required")
        normalized.append({
            "symbol": symbol.strip().upper(),
            "weight": _finite(row.get("weight"), "weight"),
            "volatility": _finite(row.get("annualized_volatility"), "annualized_volatility"),
        })
    symbols = [row["symbol"] for row in normalized]
    if len(set(symbols)) != len(symbols):
        raise ValueError("duplicate symbols are not allowed")
    if any(row["volatility"] < 0 or row["volatility"] > 10 for row in normalized):
        raise ValueError("annualized volatility must be in [0, 10]")
    corr = _validate_correlation_matrix(symbols, correlations)
    correlation_limit = None
    if max_absolute_correlation is not None:
        correlation_limit = _finite(max_absolute_correlation, "max_absolute_correlation")
        if not 0 < correlation_limit <= 1:
            raise ValueError("max_absolute_correlation must be in (0, 1]")
    blocked_pairs = [
        {"left": symbols[i], "right": symbols[j], "correlation": corr[i][j]}
        for i in range(len(symbols)) for j in range(i + 1, len(symbols))
        if correlation_limit is not None and abs(corr[i][j]) > correlation_limit
        and (candidate is None or i == len(symbols) - 1 or j == len(symbols) - 1)
    ]
    exposures = [row["weight"] * row["volatility"] for row in normalized]
    variance = sum(
        exposures[i] * corr[i][j] * exposures[j]
        for i in range(len(rows)) for j in range(len(rows))
    )
    if variance < -1e-10:
        raise ValueError("computed portfolio variance is invalid")
    portfolio_vol = sqrt(max(0.0, variance))

    # Report the candidate's incremental effect against the existing book.
    # This is deliberately signed: a negative value is modelled diversification,
    # not proof that the candidate is safe or suitable.
    candidate_marginal_change = None
    candidate_marginal_change_percent = None
    candidate_standalone_volatility = None
    existing_portfolio_volatility = None
    existing_portfolio_limit_breached = None
    candidate_caused_limit_breach = None
    if candidate is not None:
        existing_exposures = exposures[:-1]
        existing_corr = [row[:-1] for row in corr[:-1]]
        existing_variance = sum(
            existing_exposures[i] * existing_corr[i][j] * existing_exposures[j]
            for i in range(len(existing_exposures))
            for j in range(len(existing_exposures))
        )
        if existing_variance < -1e-10:
            raise ValueError("computed existing portfolio variance is invalid")
        existing_portfolio_vol = sqrt(max(0.0, existing_variance))
        candidate_marginal_change = portfolio_vol - existing_portfolio_vol
        candidate_standalone_volatility = abs(exposures[-1])
        existing_portfolio_volatility = existing_portfolio_vol
        existing_portfolio_limit_breached = existing_portfolio_vol > cap + 1e-12
        candidate_caused_limit_breach = (
            portfolio_vol > cap + 1e-12
            and not existing_portfolio_limit_breached
        )
        # A percentage is undefined when the baseline portfolio has zero risk.
        if existing_portfolio_vol > 1e-12:
            candidate_marginal_change_percent = (
                100.0 * candidate_marginal_change / existing_portfolio_vol
            )
    component = []
    for i, row in enumerate(normalized):
        covariance_exposure = sum(corr[i][j] * exposures[j] for j in range(len(rows)))
        contribution = exposures[i] * covariance_exposure / portfolio_vol if portfolio_vol > 1e-12 else 0.0
        component.append({
            "symbol": row["symbol"],
            "component_volatility_contribution": round(contribution, 10),
            "component_contribution_percent": round(100.0 * contribution / portfolio_vol, 8) if portfolio_vol > 1e-12 else 0.0,
        })
    breached = portfolio_vol > cap + 1e-12
    decision = (
        "NO_TRADE" if candidate is not None and (breached or blocked_pairs)
        else "LIMIT_BREACHED" if breached or blocked_pairs
        else "WITHIN_VOLATILITY_LIMIT"
    )
    reason = (
        "PAIRWISE_CORRELATION_LIMIT" if blocked_pairs
        else
        "EXISTING_PORTFOLIO_VOLATILITY_LIMIT"
        if breached and candidate is not None and existing_portfolio_limit_breached
        else "CORRELATED_PORTFOLIO_VOLATILITY_LIMIT"
        if breached and candidate is not None
        else "EXISTING_PORTFOLIO_VOLATILITY_LIMIT"
        if breached
        else None
    )
    return {
        "decision": decision,
        "reason": reason,
        "annualized_portfolio_volatility": round(portfolio_vol, 10),
        "gross_standalone_volatility": round(sum(abs(value) for value in exposures), 10),
        "diversification_ratio": round(sum(abs(value) for value in exposures) / portfolio_vol, 10) if portfolio_vol > 1e-12 else None,
        "component_contributions_sum_to_portfolio_volatility": abs(sum(item["component_volatility_contribution"] for item in component) - portfolio_vol) <= 1e-7,
        "max_annualized_volatility": cap,
        "max_absolute_correlation": correlation_limit,
        "blocked_correlation_pairs": blocked_pairs,
        "correlation_limit_breached": bool(blocked_pairs),
        "limit_breached": breached or bool(blocked_pairs),
        "candidate_included": candidate is not None,
        "existing_portfolio_volatility_before_candidate": (
            round(existing_portfolio_volatility, 10)
            if existing_portfolio_volatility is not None else None
        ),
        "candidate_standalone_volatility": (
            round(candidate_standalone_volatility, 10)
            if candidate_standalone_volatility is not None else None
        ),
        "candidate_marginal_volatility_change": (
            round(candidate_marginal_change, 10)
            if candidate_marginal_change is not None else None
        ),
        "candidate_marginal_volatility_change_percent": (
            round(candidate_marginal_change_percent, 8)
            if candidate_marginal_change_percent is not None else None
        ),
        "existing_portfolio_limit_breached_before_candidate": existing_portfolio_limit_breached,
        "candidate_caused_volatility_limit_breach": candidate_caused_limit_breach,
        "candidate_marginal_volatility_interpretation": (
            "NEGATIVE_CHANGE_IS_MODELLED_DIVERSIFICATION_NOT_A_SAFETY_GUARANTEE"
            if candidate_marginal_change is not None and candidate_marginal_change < 0
            else "POSITIVE_CHANGE_INCREASES_MODELLED_PORTFOLIO_VOLATILITY"
            if candidate_marginal_change is not None and candidate_marginal_change > 0
            else "NO_CHANGE_OR_NOT_APPLICABLE"
        ),
        "component_contributions": component,
        "assumptions": [
            "Weights are signed fractions of account equity and are not normalized.",
            "Volatility estimates and correlations are caller-supplied, not authenticated or calibrated here.",
            "All values must refer to compatible horizons and point-in-time windows.",
            "This check is a risk diagnostic, not an order reservation or execution gate.",
        ],
    }
