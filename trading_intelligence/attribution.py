"""Deterministic trade-level performance attribution.

Consumes closed-trade records emitted by backtest engines. It does not infer
causality, estimate alpha, or validate source market data.
"""
from __future__ import annotations

from math import isfinite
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


def summarize_trade_attribution(
    trades: Sequence[Mapping[str, Any]], group_by: str = "symbol"
) -> dict[str, Any]:
    """Summarize realized contribution by symbol, strategy, or side."""
    if group_by not in GROUP_FIELDS:
        raise ValueError("group_by must be one of: symbol, strategy, side")
    if not isinstance(trades, Sequence) or isinstance(trades, (str, bytes)):
        raise ValueError("trades must be a sequence")
    buckets: dict[str, dict[str, float | int]] = {}
    total_gross = total_costs = total_net = 0.0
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
        bucket = buckets.setdefault(key, {"trades": 0, "gross_pnl": 0.0, "costs": 0.0, "net_pnl": 0.0, "wins": 0, "losses": 0})
        bucket["trades"] += 1
        bucket["gross_pnl"] += gross
        bucket["costs"] += costs
        bucket["net_pnl"] += net
        bucket["wins"] += int(net > 0)
        bucket["losses"] += int(net < 0)
        total_gross += gross
        total_costs += costs
        total_net += net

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
            "win_rate_percent": round(int(value["wins"]) / count * 100, 4),
            "contribution_percent": round(net / total_net * 100, 4) if abs(total_net) > 1e-12 else None,
        })
    return {
        "status": "ATTRIBUTED",
        "group_by": group_by,
        "trade_count": len(trades),
        "gross_pnl": round(total_gross, 2),
        "costs": round(total_costs, 2),
        "net_pnl": round(total_net, 2),
        "groups": groups,
        "limitations": [
            "Realized-trade attribution only; open positions and unrealized P&L are excluded.",
            "Contribution percentages are undefined when aggregate net P&L is zero.",
            "Grouping is descriptive, not causal attribution or proof of strategy skill.",
            "Input trades and market-data provenance are not authenticated here.",
        ],
    }
