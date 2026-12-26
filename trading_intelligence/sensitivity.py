"""Bounded execution/risk assumption sensitivity for OHLC research backtests.

This compares user-defined cost and sizing scenarios around one fixed strategy.
It does not tune entry/exit signals or select a best-performing configuration.
"""
from __future__ import annotations

from math import isfinite
from typing import Any, Mapping

from trading_intelligence.backtest import run_backtest

MAX_SCENARIOS = 6
_ALLOWED_OVERRIDES = {
    "risk_percent",
    "max_position_percent",
    "transaction_cost_bps",
    "slippage_bps",
}
_METRIC_KEYS = (
    "total_trades",
    "win_rate_percent",
    "net_pnl",
    "total_return_percent",
    "profit_factor",
    "max_drawdown_percent",
    "total_costs",
    "exposure_percent",
    "buy_hold_return_percent",
)


def _metrics(result: Mapping[str, Any]) -> dict[str, Any]:
    source = result["metrics"]
    return {key: source[key] for key in _METRIC_KEYS}


def _parameters(payload: Mapping[str, Any]) -> dict[str, float]:
    return {
        key: round(float(payload[key]), 6)
        for key in (
            "risk_percent",
            "max_position_percent",
            "transaction_cost_bps",
            "slippage_bps",
        )
    }


def run_execution_sensitivity(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Run a baseline plus at most six explicit execution/risk scenarios."""
    base_payload = dict(payload)
    raw_scenarios = base_payload.pop("scenarios", None)
    if not isinstance(raw_scenarios, list) or not 1 <= len(raw_scenarios) <= MAX_SCENARIOS:
        raise ValueError(f"Provide between 1 and {MAX_SCENARIOS} sensitivity scenarios.")

    baseline_result = run_backtest(base_payload)
    baseline_metrics = _metrics(baseline_result)
    baseline_parameters = _parameters(base_payload)
    seen_names: set[str] = set()
    results = []

    for index, raw in enumerate(raw_scenarios, start=1):
        if not isinstance(raw, Mapping):
            raise ValueError(f"Scenario {index} must be an object.")
        name = str(raw.get("name", "")).strip()
        if not name or len(name) > 40:
            raise ValueError(f"Scenario {index} name must contain 1–40 characters.")
        normalized_name = name.casefold()
        if normalized_name in seen_names:
            raise ValueError("Sensitivity scenario names must be unique.")
        seen_names.add(normalized_name)

        unknown = set(raw) - (_ALLOWED_OVERRIDES | {"name"})
        if unknown:
            raise ValueError(f"Scenario {name}: unsupported override(s): {', '.join(sorted(unknown))}.")
        overrides = {key: value for key, value in raw.items() if key in _ALLOWED_OVERRIDES and value is not None}
        if not overrides:
            raise ValueError(f"Scenario {name} must override at least one execution or risk setting.")

        variant_payload = {**base_payload, **overrides}
        # run_backtest owns the authoritative finite/range checks for each setting.
        variant_result = run_backtest(variant_payload)
        variant_metrics = _metrics(variant_result)
        results.append({
            "name": name,
            "overrides": {
                key: round(float(value), 6)
                for key, value in overrides.items()
            },
            "parameters": _parameters(variant_payload),
            "metrics": variant_metrics,
            "delta_vs_baseline": {
                "net_pnl": round(variant_metrics["net_pnl"] - baseline_metrics["net_pnl"], 2),
                "return_percentage_points": round(
                    variant_metrics["total_return_percent"] - baseline_metrics["total_return_percent"], 4
                ),
                "max_drawdown_percentage_points": round(
                    variant_metrics["max_drawdown_percent"] - baseline_metrics["max_drawdown_percent"], 4
                ),
                "total_costs": round(variant_metrics["total_costs"] - baseline_metrics["total_costs"], 2),
                "trade_count": variant_metrics["total_trades"] - baseline_metrics["total_trades"],
            },
        })

    return {
        "status": "EXECUTION_SENSITIVITY_RESEARCH",
        "symbol": baseline_result["symbol"],
        "strategy": baseline_result["strategy"],
        "asset_class": baseline_result["asset_class"],
        "timeframe": baseline_result["timeframe"],
        "data_source": baseline_result["data_source"],
        "bar_count": baseline_result["bar_count"],
        "baseline": {
            "parameters": baseline_parameters,
            "metrics": baseline_metrics,
        },
        "scenarios": results,
        "methodology": (
            "One baseline and up to six explicitly supplied execution/risk overrides are run on identical candles "
            "with identical fixed strategy rules. Deltas are scenario minus baseline. No scenario is ranked or "
            "selected, and no entry/exit signal thresholds are tuned."
        ),
        "disclaimer": (
            "Sensitivity results are deterministic research diagnostics on supplied candles. They do not establish "
            "strategy robustness, predictive validity, realistic market impact, borrow/funding costs, taxes, "
            "corporate actions or live execution quality. User-supplied scenarios may omit important risks."
        ),
    }
