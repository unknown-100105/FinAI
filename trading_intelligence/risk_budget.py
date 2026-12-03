"""Deterministic portfolio risk-budget allocator.

This module sizes candidate trades from stop distance and a shared portfolio
risk budget. It is intentionally not a broker margin or execution engine.
"""
from __future__ import annotations

from math import isfinite
from typing import Any, Mapping, Sequence


def _number(value: Any, name: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be numeric") from None
    if not isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def allocate_portfolio_risk(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Rank and size candidates without exceeding a shared stop-risk budget.

    A zero drawdown threshold disables this optional guard; a positive
    threshold halts at or above the configured drawdown. Candidate ordering
    is deterministic. Correlated exposure is not inferred by this allocator.
    """
    equity = _number(payload.get("account_equity"), "account_equity")
    budget_pct = _number(payload.get("portfolio_risk_percent"), "portfolio_risk_percent")
    open_risk = _number(payload.get("open_risk_amount", 0), "open_risk_amount")
    max_position_pct = _number(payload.get("max_position_percent", 20), "max_position_percent")
    max_drawdown = _number(payload.get("max_drawdown_percent", 20), "max_drawdown_percent")
    current_drawdown = _number(payload.get("current_drawdown_percent", 0), "current_drawdown_percent")
    if equity <= 0 or not 0 < budget_pct <= 10 or open_risk < 0:
        raise ValueError("Equity must be positive, risk budget in (0, 10]%, and open risk non-negative")
    if not 0 < max_position_pct <= 100 or not 0 <= max_drawdown <= 100:
        raise ValueError("Position cap must be in (0, 100]% and drawdown limit in [0, 100]%")
    if not 0 <= current_drawdown <= 100:
        raise ValueError("Current drawdown must be in [0, 100]%")
    candidates = payload.get("candidates")
    if not isinstance(candidates, Sequence) or isinstance(candidates, (str, bytes)) or not candidates:
        raise ValueError("At least one candidate is required")
    if len(candidates) > 100:
        raise ValueError("At most 100 candidates are supported")

    budget = equity * budget_pct / 100
    remaining = max(0.0, budget - open_risk)
    drawdown_breached = max_drawdown > 0 and current_drawdown >= max_drawdown
    halted = bool(payload.get("kill_switch_active")) or drawdown_breached
    normalized = []
    seen_symbols: set[str] = set()
    for item in candidates:
        if not isinstance(item, Mapping):
            raise ValueError("Each candidate must be an object")
        symbol = str(item.get("symbol", "")).strip().upper()
        entry = _number(item.get("entry_price"), "entry_price")
        stop = _number(item.get("stop_price"), "stop_price")
        edge = _number(item.get("expected_edge_bps"), "expected_edge_bps")
        costs = _number(item.get("estimated_cost_bps", 0), "estimated_cost_bps")
        confidence = _number(item.get("confidence", 0), "confidence")
        if not symbol or len(symbol) > 24 or entry <= 0 or stop <= 0 or entry == stop:
            raise ValueError("Candidate requires a valid symbol and distinct positive entry/stop prices")
        if symbol in seen_symbols:
            raise ValueError(f"Duplicate candidate symbol is not allowed: {symbol}")
        seen_symbols.add(symbol)
        if not 0 <= confidence <= 1 or costs < 0 or edge < -10000 or edge > 100000 or costs > 10000:
            raise ValueError("Candidate confidence or edge/cost values are outside supported bounds")
        normalized.append({
            "symbol": symbol, "entry": entry, "stop": stop,
            "risk_per_unit": abs(entry - stop), "edge": edge - costs,
            "gross_edge_bps": edge, "cost_bps": costs, "confidence": confidence,
        })

    normalized.sort(key=lambda x: (-x["edge"], -x["confidence"], x["symbol"]))
    allocations = []
    for item in normalized:
        reason = None
        risk_amount = units = notional = 0.0
        if halted:
            reason = "KILL_SWITCH_OR_DRAWDOWN_LIMIT"
        elif item["edge"] <= 0:
            reason = "COSTS_OVERWHELM_EXPECTED_EDGE"
        elif remaining <= 0:
            reason = "PORTFOLIO_RISK_BUDGET_EXHAUSTED"
        else:
            max_notional = equity * max_position_pct / 100
            units = min(remaining / item["risk_per_unit"], max_notional / item["entry"])
            risk_amount = units * item["risk_per_unit"]
            notional = units * item["entry"]
            if units <= 0:
                reason = "NO_AFFORDABLE_POSITION"
            else:
                remaining -= risk_amount
        allocations.append({
            "symbol": item["symbol"],
            "decision": "NO_TRADE" if reason else "PAPER_SIZING_CANDIDATE",
            "reason": reason or "WITHIN_SHARED_STOP_RISK_AND_NOTIONAL_CAPS",
            "entry_price": item["entry"], "stop_price": item["stop"],
            "risk_per_unit": round(item["risk_per_unit"], 8),
            "units": round(units, 8), "notional": round(notional, 2),
            "risk_amount": round(risk_amount, 2),
            "net_expected_edge_bps": round(item["edge"], 4),
            "confidence": item["confidence"],
        })
    allocated = budget - open_risk - remaining
    return {
        "status": "HALTED" if halted else "ALLOCATED",
        "live_execution": False,
        "account_equity": equity,
        "portfolio_risk_budget": round(budget, 2),
        "existing_open_risk": round(open_risk, 2),
        "new_risk_allocated": round(max(0.0, allocated), 2),
        "remaining_risk_budget": round(remaining, 2),
        "allocations": allocations,
        "assumptions": [
            "Risk is approximated as absolute entry-to-stop distance times units; gaps and slippage can exceed this amount.",
            "Candidates are ranked by net expected edge after caller-estimated costs, then confidence and symbol.",
            "Correlation, sector/issuer concentration, borrow, margin, contract multipliers, taxes and venue rules are not inferred.",
            "A zero max_drawdown_percent disables the optional drawdown threshold; a positive threshold halts at or above the threshold.",
            "This is a sizing aid for research/paper workflows, not a trade recommendation or broker order.",
        ],
        "disclaimer": "No live orders are created. Revalidate data, liquidity, correlation, costs and instrument-specific constraints before paper trading.",
    }
}