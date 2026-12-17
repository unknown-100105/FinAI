"""Deterministic trade-level performance attribution.

Consumes closed-trade records emitted by backtest engines. It does not infer
causality, estimate alpha, or validate source market data.
"""
from __future__ import annotations

from math import isfinite
from statistics import median
from typing import Any, Mapping, Sequence

GROUP_FIELDS = {"symbol", "strategy", "side"}


def _finite(value: Any, field: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{field} must be numeric, not boolean")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be numeric") from None
    if not isfinite(number):
        raise ValueError(f"{field} must be finite")
    return number


def _safe_add(left: float, right: float, field: str) -> float:
    """Reject finite inputs whose aggregate overflows IEEE-754 float range."""
    result = left + right
    if not isfinite(result):
        raise ValueError(f"{field} aggregate exceeds the supported numeric range")
    return result


def _safe_ratio(numerator: float, denominator: float, field: str) -> float:
    """Reject finite operands whose quotient overflows IEEE-754 range."""
    result = numerator / denominator
    if not isfinite(result):
        raise ValueError(f"{field} ratio exceeds the supported numeric range")
    return result


def _realized_path_diagnostics(net_values: Sequence[float]) -> dict[str, Any]:
    """Describe the supplied closed-trade order; not an equity-curve risk metric."""
    cumulative = peak = max_drawdown = 0.0
    current_loss_streak = max_loss_streak = 0
    for value in net_values:
        cumulative = _safe_add(cumulative, float(value), "Realized P&L path")
        peak = max(peak, cumulative)
        max_drawdown = max(max_drawdown, peak - cumulative)
        if not isfinite(max_drawdown):
            raise ValueError("Realized P&L drawdown exceeds the supported numeric range")
        if value < 0:
            current_loss_streak += 1
            max_loss_streak = max(max_loss_streak, current_loss_streak)
        else:
            current_loss_streak = 0
    return {
        "realized_pnl_path_drawdown": round(max_drawdown, 2),
        "maximum_consecutive_net_losses": max_loss_streak,
        "ending_cumulative_realized_pnl": round(cumulative, 2),
        "path_order_basis": "INPUT_SEQUENCE",
    }


def summarize_trade_attribution(
    trades: Sequence[Mapping[str, Any]], group_by: str = "symbol"
) -> dict[str, Any]:
    """Summarize realized contribution by symbol, strategy, or side."""
    if group_by not in GROUP_FIELDS:
        raise ValueError("group_by must be one of: symbol, strategy, side")
    if not isinstance(trades, Sequence) or isinstance(trades, (str, bytes)):
        raise ValueError("trades must be a sequence")
    buckets: dict[str, dict[str, Any]] = {}
    total_gross = total_costs = total_net = 0.0
    total_gross_wins = total_gross_losses = 0.0
    total_net_wins = total_net_losses = 0.0
    all_net_pnl: list[float] = []
    for index, trade in enumerate(trades, start=1):
        if not isinstance(trade, Mapping):
            raise ValueError(f"Trade {index} must be an object")
        label = trade.get(group_by)
        if not isinstance(label, str) or not label.strip():
            raise ValueError(f"Trade {index} requires a non-empty {group_by}")
        key = label.strip().upper()
        gross = _finite(trade.get("gross_pnl"), f"Trade {index} gross_pnl")
        costs = _finite(trade.get("trade_costs"), f"Trade {index} trade_costs")
        net = _finite(trade.get("net_pnl"), f"Trade {index} net_pnl")
        if costs < 0:
            raise ValueError(f"Trade {index} trade_costs must be non-negative")
        if abs((gross - costs) - net) > max(0.011, abs(net) * 1e-8):
            raise ValueError(f"Trade {index} violates gross_pnl - trade_costs = net_pnl")
        bucket = buckets.setdefault(key, {"trades": 0, "gross_pnl": 0.0, "costs": 0.0, "net_pnl": 0.0, "wins": 0, "losses": 0, "gross_wins": 0.0, "gross_losses": 0.0, "net_wins": 0.0, "net_losses": 0.0, "net_values": []})
        bucket["trades"] += 1
        bucket["gross_pnl"] = _safe_add(bucket["gross_pnl"], gross, "Group gross P&L")
        bucket["costs"] = _safe_add(bucket["costs"], costs, "Group costs")
        bucket["net_pnl"] = _safe_add(bucket["net_pnl"], net, "Group net P&L")
        bucket["net_values"].append(net)
        bucket["wins"] += int(net > 0)
        bucket["losses"] += int(net < 0)
        bucket["gross_wins"] = _safe_add(bucket["gross_wins"], max(gross, 0.0), "Group gross wins")
        bucket["gross_losses"] = _safe_add(bucket["gross_losses"], abs(min(gross, 0.0)), "Group gross losses")
        bucket["net_wins"] = _safe_add(bucket["net_wins"], max(net, 0.0), "Group net wins")
        bucket["net_losses"] = _safe_add(bucket["net_losses"], abs(min(net, 0.0)), "Group net losses")
        total_gross = _safe_add(total_gross, gross, "Portfolio gross P&L")
        total_costs = _safe_add(total_costs, costs, "Portfolio costs")
        total_net = _safe_add(total_net, net, "Portfolio net P&L")
        total_gross_wins = _safe_add(total_gross_wins, max(gross, 0.0), "Portfolio gross wins")
        total_gross_losses = _safe_add(total_gross_losses, abs(min(gross, 0.0)), "Portfolio gross losses")
        total_net_wins = _safe_add(total_net_wins, max(net, 0.0), "Portfolio net wins")
        total_net_losses = _safe_add(total_net_losses, abs(min(net, 0.0)), "Portfolio net losses")
        all_net_pnl.append(net)

    groups = []
    for key, value in sorted(buckets.items()):
        net = float(value["net_pnl"])
        count = int(value["trades"])
        groups.append({
            "group": key,
            "trades": count,
            "gross_pnl": round(float(value["gross_pnl"]), 2),
            "costs": round(float(value["costs"]), 2),
            "net_pnl": round(net, 2),
            "wins": int(value["wins"]),
            "losses": int(value["losses"]),
            "breakeven_trades": sum(1 for item in value["net_values"] if float(item) == 0.0),
            "win_rate_percent": round(int(value["wins"]) / count * 100, 4),
            "breakeven_rate_percent": round(sum(1 for item in value["net_values"] if float(item) == 0.0) / count * 100, 8),
            "contribution_percent": round(_safe_ratio(net, total_net, "Group contribution") * 100, 4) if abs(total_net) > 1e-12 else None,
            "expectancy_per_trade": round(net / count, 4),
            "median_net_pnl": round(median([float(item) for item in (value.get("net_values") or [])]), 4) if value.get("net_values") else None,
            "average_cost_per_trade": round(float(value["costs"]) / count, 4),
            "average_win": round(float(value["net_wins"]) / int(value["wins"]), 4) if value["wins"] else None,
            "average_loss": round(-float(value["net_losses"]) / int(value["losses"]), 4) if value["losses"] else None,
            "gross_profit_factor": round(_safe_ratio(float(value["gross_wins"]), float(value["gross_losses"]), "Group gross profit factor"), 8) if value["gross_losses"] else (None if value["gross_wins"] == 0 else "UNDEFINED_NO_GROSS_LOSSES"),
            "net_profit_factor": round(_safe_ratio(float(value["net_wins"]), float(value["net_losses"]), "Group net profit factor"), 8) if value["net_losses"] else (None if value["net_wins"] == 0 else "UNDEFINED_NO_NET_LOSSES"),
            **_realized_path_diagnostics(value["net_values"]),
        })
    return {
        "status": "ATTRIBUTED",
        "group_by": group_by,
        "trade_count": len(trades),
        "gross_pnl": round(total_gross, 2),
        "costs": round(total_costs, 2),
        "net_pnl": round(total_net, 2),
        "expectancy_per_trade": round(total_net / len(trades), 4) if trades else None,
        "median_net_pnl": round(median(all_net_pnl), 4) if all_net_pnl else None,
        "average_cost_per_trade": round(total_costs / len(trades), 4) if trades else None,
        "gross_profit_factor": round(_safe_ratio(total_gross_wins, total_gross_losses, "Portfolio gross profit factor"), 8) if total_gross_losses else (None if total_gross_wins == 0 else "UNDEFINED_NO_GROSS_LOSSES"),
        "net_profit_factor": round(_safe_ratio(total_net_wins, total_net_losses, "Portfolio net profit factor"), 8) if total_net_losses else (None if total_net_wins == 0 else "UNDEFINED_NO_NET_LOSSES"),
        "wins": sum(1 for value in all_net_pnl if value > 0),
        "losses": sum(1 for value in all_net_pnl if value < 0),
        "breakeven_trades": sum(1 for value in all_net_pnl if value == 0.0),
        "win_rate_percent": round(sum(1 for value in all_net_pnl if value > 0) / len(all_net_pnl) * 100, 4) if all_net_pnl else None,
        "breakeven_rate_percent": round(sum(1 for value in all_net_pnl if value == 0.0) / len(all_net_pnl) * 100, 8) if all_net_pnl else None,
        **_realized_path_diagnostics(all_net_pnl),
        "average_win": round(sum(value for value in all_net_pnl if value > 0) / sum(1 for value in all_net_pnl if value > 0), 4) if any(value > 0 for value in all_net_pnl) else None,
        "average_loss": round(sum(value for value in all_net_pnl if value < 0) / sum(1 for value in all_net_pnl if value < 0), 4) if any(value < 0 for value in all_net_pnl) else None,
        "groups": groups,
        "limitations": [
            "Realized-trade attribution only; open positions and unrealized P&L are excluded.",
            "Contribution percentages are undefined when aggregate net P&L is zero.",
            "Grouping is descriptive, not causal attribution or proof of strategy skill.",
            "Input trades and market-data provenance are not authenticated here.",
        ],
    }
