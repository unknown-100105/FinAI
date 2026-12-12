"""Inverse portfolio shock solver for transparent reverse-stress experiments.

This research-only module solves for the common market shock needed to reach a
user-specified portfolio loss, while holding sector/class/holding shocks fixed.
It reuses the production forward-stress validator, but remains isolated from the
production API until benchmarked and reviewed.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any




def _decimal(value: Any, label: str) -> Decimal:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(f"{label} must be a finite number.") from None
    if not number.is_finite():
        raise ValueError(f"{label} must be a finite number.")
    return number


def _shock_map(values: dict[str, Any] | None) -> dict[str, Decimal]:
    return {key.strip().casefold(): _decimal(value, f"shock[{key}]") for key, value in (values or {}).items()}



def reverse_stress_test(
    assets: list[dict[str, Any]],
    target_loss_percent: Any,
    scenario_name: str = "Reverse stress",
    sector_shocks: dict[str, Any] | None = None,
    asset_class_shocks: dict[str, Any] | None = None,
    holding_shocks: dict[str, Any] | None = None,
    market_shock_bounds: tuple[Any, Any] = (Decimal("-100"), Decimal("100")),
) -> dict[str, Any]:
    """Solve the market-wide shock for a target loss against baseline value.


    Loss is measured as a percent of the unshocked baseline market value. A
    target is feasible only if it can be attained within the supplied market
    shock bounds. The solver uses bounded bisection on a continuous monotone
    portfolio-value function, with the same per-position -100% loss floor as the
    forward sensitivity engine. Positive gains remain uncapped.
    """
    from portfolio.stress_test import run_stress_test

    target_loss = _decimal(target_loss_percent, "target_loss_percent")
    if target_loss < 0 or target_loss > 100:
        raise ValueError("target_loss_percent must be between 0 and 100.")
    if not isinstance(market_shock_bounds, (tuple, list)) or len(market_shock_bounds) != 2:
        raise ValueError("market_shock_bounds must contain lower and upper percentages.")
    lower = _decimal(market_shock_bounds[0], "market_shock_bounds[0]")
    upper = _decimal(market_shock_bounds[1], "market_shock_bounds[1]")
    if lower < -100 or upper > 100 or lower > upper:
        raise ValueError("market_shock_bounds must be ordered and within -100 to 100.")

    # The forward engine is the single source of truth for input and taxonomy
    # validation (unknown sector/class/name shocks, invalid quantities, etc.).
    validated = run_stress_test(
        assets, scenario_name, Decimal("0"), sector_shocks,
        asset_class_shocks, holding_shocks,
    )
    # Use raw Decimal inputs for solving; the forward engine's returned totals
    # are rounded for display and must not drive inverse math.
    baseline = sum(
        _decimal(asset["quantity"], "quantity") * _decimal(asset["current_price"], "current_price")
        for asset in assets
    )
    if baseline <= 0:
        raise ValueError("Reverse stress requires a portfolio with positive baseline value.")

    sectors = _shock_map(sector_shocks)
    classes = _shock_map(asset_class_shocks)
    holdings = _shock_map(holding_shocks)
    normalized_assets: list[tuple[Decimal, Decimal]] = []
    for asset in assets:
        base = _decimal(asset["quantity"], "quantity") * _decimal(asset["current_price"], "current_price")
        fixed = Decimal("0")
        sector = asset.get("sector")
        asset_class = asset.get("asset_class")
        name = str(asset["name"]).strip().casefold()
        if sector:
            fixed += sectors.get(str(sector).strip().casefold(), Decimal("0"))
        if asset_class:
            fixed += classes.get(str(asset_class).strip().casefold(), Decimal("0"))
        fixed += holdings.get(name, Decimal("0"))
        normalized_assets.append((base, fixed))

    target_value = baseline * (Decimal("1") - target_loss / Decimal("100"))

    def value_at(market_shock: Decimal) -> Decimal:
        total = Decimal("0")
        for base, fixed in normalized_assets:
            combined = max(Decimal("-100"), market_shock + fixed)
            total += base * (Decimal("1") + combined / Decimal("100"))
        return total


    lower_value = value_at(lower)
    upper_value = value_at(upper)
    tolerance = Decimal("0.00000001")
    if target_value < lower_value - tolerance or target_value > upper_value + tolerance:
        attainable_min_loss = (baseline - upper_value) / baseline * Decimal("100")
        attainable_max_loss = (baseline - lower_value) / baseline * Decimal("100")
        raise ValueError(
            "Target loss is unreachable within the market shock bounds; "
            f"attainable loss range is {attainable_min_loss:.4f}% to {attainable_max_loss:.4f}%."
        )

    if abs(target_value - lower_value) <= tolerance:
        required = lower
    elif abs(target_value - upper_value) <= tolerance:
        required = upper
    else:
        lo, hi = lower, upper
        for _ in range(96):
            mid = (lo + hi) / Decimal("2")
            current = value_at(mid)
            if abs(current - target_value) <= tolerance:
                lo = hi = mid
                break
            if current < target_value:
                lo = mid
            else:
                hi = mid
            if abs(hi - lo) <= tolerance:
                break
        required = (lo + hi) / Decimal("2")

    achieved_value = value_at(required)
    achieved_loss = (baseline - achieved_value) / baseline * Decimal("100")
    return {
        "status": "SOLVED",
        "scenario_name": scenario_name.strip(),
        "target_loss_percent": round(float(target_loss), 6),
        "target_portfolio_value": round(float(target_value), 2),
        "required_market_shock_percent": round(float(required), 6),
        "achieved_portfolio_value": round(float(achieved_value), 2),
        "achieved_loss_percent": round(float(achieved_loss), 6),
        "baseline_total_value": round(float(baseline), 2),
        "market_shock_bounds": [round(float(lower), 6), round(float(upper), 6)],
        "fixed_shocks": {
            "sector": {key: round(float(value), 6) for key, value in (sector_shocks or {}).items()},
            "asset_class": {key: round(float(value), 6) for key, value in (asset_class_shocks or {}).items()},
            "holding": {key: round(float(value), 6) for key, value in (holding_shocks or {}).items()},
        },
        "xai": {
            "method": "bounded bisection over deterministic additive-shock sensitivity",
            "target_definition": "target portfolio loss is relative to unshocked baseline market value",
            "shock_combination": "market shock plus fixed sector, asset-class and holding shocks; additive, not compounded",
            "loss_floor": "-100% per position",
            "precision": "up to 96 iterations; stops at value error <= 1e-8 currency units or shock interval <= 1e-8 percentage points",
            "assumptions": ["Current holdings and prices are fixed inputs.", "The portfolio value is monotone in the common market shock.", "No gain cap is applied."],
            "limitations": ["Not a forecast, VaR, causal model, or systemic-risk estimate.", "No covariance, liquidity, volatility, taxes, slippage, defaults, changing weights, or dynamic feedback.", "A target may be unreachable within the configured market shock bounds."],
        },
    }
