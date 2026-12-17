"""Deterministic summaries for the manually maintained local portfolio.

This module only aggregates user-entered holdings. It never fetches prices,
converts currencies, or claims broker/account reconciliation.
"""
from __future__ import annotations

from math import fsum, isfinite
from typing import Any, Mapping, Sequence


def _safe_fsum(values: Sequence[float], label: str) -> float:
    """Sum finite inputs without allowing aggregate overflow into API output."""
    try:
        total = fsum(values)
    except OverflowError:
        raise ValueError(f"{label} exceeds the finite numeric range") from None
    if not isfinite(total):
        raise ValueError(f"{label} exceeds the finite numeric range")
    return total


def _group_totals(holdings: Sequence[Mapping[str, Any]], field: str) -> list[dict[str, Any]]:
    buckets: dict[str, list[float]] = {}
    for holding in holdings:
        label = holding.get(field)
        key = label.strip() if isinstance(label, str) and label.strip() else "Unclassified"
        value = float(holding["quantity"]) * float(holding["current_price"])
        buckets.setdefault(key, []).append(value)
    bucket_totals = {label: _safe_fsum(values, f"{field} allocation") for label, values in buckets.items()}
    total = _safe_fsum(list(bucket_totals.values()), f"{field} allocation total")
    return [
        {
            "label": label,
            "market_value": round(value, 2),
            "allocation_percent": round(value / total * 100, 4) if total > 0 else 0.0,
        }
        for label, value in sorted(bucket_totals.items(), key=lambda item: (-item[1], item[0].casefold()))
    ]


def _concentration_summary(groups: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Summarize supplied-label concentration, not portfolio risk.

    A non-empty collection of zero-value groups is not a measurable allocation:
    returning HHI=0 would incorrectly imply a perfectly dispersed portfolio.
    """
    if not groups:
        return {
            "group_count": 0,
            "largest_group": None,
            "largest_allocation_percent": None,
            "herfindahl_index": None,
            "effective_group_count": None,
        }
    shares = [float(item["allocation_percent"]) / 100.0 for item in groups]
    hhi = _safe_fsum([share * share for share in shares], "Concentration index")
    if hhi <= 0:
        return {
            "group_count": len(groups),
            "largest_group": None,
            "largest_allocation_percent": None,
            "herfindahl_index": None,
            "effective_group_count": None,
        }
    largest = max(groups, key=lambda item: float(item["allocation_percent"]))
    return {
        "group_count": len(groups),
        "largest_group": largest["label"],
        "largest_allocation_percent": largest["allocation_percent"],
        "herfindahl_index": round(hhi, 6),
        "effective_group_count": round(1.0 / hhi, 4),
    }


def summarize_manual_holdings(holdings: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Return an explicitly user-supplied, INR-assumed valuation snapshot."""
    if isinstance(holdings, (str, bytes)) or not isinstance(holdings, Sequence):
        raise ValueError("holdings must be a sequence of holding objects")
    market_values: list[float] = []
    known_costs: list[float] = []
    known_market_values: list[float] = []
    for index, holding in enumerate(holdings, start=1):
        if not isinstance(holding, Mapping):
            raise ValueError(f"Holding {index} must be an object")
        try:
            quantity = float(holding["quantity"])
            price = float(holding["current_price"])
            cost = holding.get("cost_basis")
        except (KeyError, TypeError, ValueError, OverflowError):
            raise ValueError(f"Holding {index} has invalid valuation fields") from None
        if isinstance(holding.get("quantity"), bool) or isinstance(holding.get("current_price"), bool):
            raise ValueError(f"Holding {index} quantity and price must be numeric, not boolean")
        if not isfinite(quantity) or quantity <= 0 or not isfinite(price) or price < 0:
            raise ValueError(f"Holding {index} has invalid quantity or price")
        value = quantity * price
        if not isfinite(value):
            raise ValueError(f"Holding {index} market value is not finite")
        market_values.append(value)
        if cost is not None:
            if isinstance(cost, bool):
                raise ValueError(f"Holding {index} cost basis must be numeric")
            try:
                parsed_cost = float(cost)
            except (TypeError, ValueError, OverflowError):
                raise ValueError(f"Holding {index} cost basis must be numeric") from None
            if not isfinite(parsed_cost) or parsed_cost < 0:
                raise ValueError(f"Holding {index} cost basis must be finite and non-negative")
            known_costs.append(parsed_cost)
            known_market_values.append(value)

    market_total = _safe_fsum(market_values, "Portfolio market value")
    cost_total = _safe_fsum(known_costs, "Known cost basis")
    known_market_total = _safe_fsum(known_market_values, "Market value with known cost basis")
    known_count = len(known_costs)
    pnl = known_market_total - cost_total
    if not isfinite(pnl):
        raise ValueError("Portfolio unrealized P&L exceeds the finite numeric range")
    return_percent = pnl / cost_total * 100 if known_count and cost_total > 0 else None
    if return_percent is not None and not isfinite(return_percent):
        raise ValueError("Portfolio return exceeds the finite numeric range")
    asset_class_allocation = _group_totals(holdings, "asset_class")
    sector_allocation = _group_totals(holdings, "sector")
    return {
        "status": "READY" if holdings else "EMPTY",
        "valuation_source": "USER_SUPPLIED",
        "currency_assumption": "INR",
        "holding_count": len(holdings),
        "cost_basis_known_count": known_count,
        "cost_basis_missing_count": len(holdings) - known_count,
        "cost_basis_coverage_percent": round(known_count / len(holdings) * 100, 2) if holdings else None,
        "market_value": round(market_total, 2),
        "known_cost_basis": round(cost_total, 2),
        "unrealized_pnl_on_known_cost_basis": round(pnl, 2) if known_count else None,
        "unrealized_return_percent_on_known_cost_basis": round(return_percent, 4) if return_percent is not None else None,
        "asset_class_allocation": asset_class_allocation,
        "sector_allocation": sector_allocation,
        "concentration": {
            "asset_class": _concentration_summary(asset_class_allocation),
            "sector": _concentration_summary(sector_allocation),
            "interpretation": (
                "Descriptive concentration of user-supplied labels only. "
                "Not correlation-adjusted risk, issuer look-through, or an order gate."
            ),
        },
        "live_prices": False,
        "broker_reconciled": False,
        "limitations": [
            "Prices, quantities and cost basis are manually supplied and may be stale or incomplete.",
            "All values are assumed to be INR; foreign-currency conversion is not performed.",
            "Unrealized P&L includes only holdings with a supplied total cost basis.",
            "Taxes, fees, corporate actions, cash, derivatives margin and financing are excluded.",
        ],
    }
