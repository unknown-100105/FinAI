"""Deterministic target-weight rebalancing planner for supplied holdings."""
from __future__ import annotations
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

MAX_POSITIONS = 100
MAX_NAME = 80
MAX_AMOUNT = Decimal("1000000000000")
WEIGHT_TOLERANCE = Decimal("0.0001")
CENT = Decimal("0.01")
UNIT = Decimal("0.00000001")
BPS = Decimal("10000")
COST_KEYS = ("commission_bps", "slippage_bps", "sell_tax_bps")
MAX_COST_BPS = Decimal("1000")

def _decimal(value: Any, field: str) -> Decimal:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"{field} must be finite numeric data.") from None
    if not number.is_finite():
        raise ValueError(f"{field} must be finite numeric data.")
    return number

def _round(value: Decimal, quantum: Decimal) -> Decimal:
    return value.quantize(quantum, rounding=ROUND_HALF_UP)

def _cost_rates(raw: dict[str, Any] | None) -> dict[str, Decimal]:
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValueError("cost_assumptions must be an object.")
    extra = set(raw) - set(COST_KEYS)
    if extra:
        raise ValueError("Unknown cost assumptions: " + ", ".join(sorted(extra)) + ".")
    rates = {}
    for key in COST_KEYS:
        value = _decimal(raw.get(key, 0), f"cost_assumptions.{key}")
        if value < 0 or value > MAX_COST_BPS:
            raise ValueError(f"cost_assumptions.{key} must be between 0 and 1000 basis points.")
        rates[key] = value
    return rates


def plan_rebalance(assets: list[dict[str, Any]], target_weights: dict[str, Any], cost_assumptions: dict[str, Any] | None = None) -> dict[str, Any]:
    """Calculate target values, drift and indicative trades. Never executes orders"""
    if not isinstance(assets, list) or not assets or len(assets) > MAX_POSITIONS:
        raise ValueError(f"Provide 1 to {MAX_POSITIONS} holdings.")
    if not isinstance(target_weights, dict) or not target_weights or len(target_weights) > MAX_POSITIONS:
        raise ValueError(f"Provide target weights for 1 to {MAX_POSITIONS} holdings.")

    holdings: dict[str, dict[str, Any]] = {}
    for index, asset in enumerate(assets):
        if not isinstance(asset, dict):
            raise ValueError(f"assets[{index}] must be an object.")
        name = asset.get("name")
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > MAX_NAME:
            raise ValueError(f"assets[{index}].name must be non-empty and at most {MAX_NAME} characters.")
        name = name.strip()
        key = name.casefold()
        quantity = _decimal(asset.get("quantity"), f"assets[{index}].quantity")
        price = _decimal(asset.get("current_price"), f"assets[{index}].current_price")
        if quantity < 0 or quantity > MAX_AMOUNT:
            raise ValueError(f"assets[{index}].quantity must be non-negative and within range.")
        if price <= 0 or price > MAX_AMOUNT:
            raise ValueError(f"assets[{index}].current_price must be positive and within range.")
        value = quantity * price
        if key in holdings:
            prior = holdings[key]
            prior["quantity"] += quantity
            prior["value"] += value
            prior["price"] = prior["value"] / prior["quantity"] if prior["quantity"] else price
        else:
            holdings[key] = {"name": name, "quantity": quantity, "price": price, "value": value}

    targets: dict[str, Decimal] = {}
    target_names: dict[str, str] = {}
    for name, raw_weight in target_weights.items():
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > MAX_NAME:
            raise ValueError("Target names must be non-empty and at most 80 characters.")
        key = name.strip().casefold()
        if key in targets:
            raise ValueError(f"Duplicate target holding '{name}' (case-insensitive).")
        weight = _decimal(raw_weight, f"target_weights[{name}]")
        if weight < 0 or weight > 100:
            raise ValueError(f"Target weight for '{name}' must be between 0 and 100.")
        targets[key] = weight
        target_names[key] = name.strip()

    holding_keys, target_keys = set(holdings), set(targets)
    if holding_keys != target_keys:
        missing = sorted(holdings[k]["name"] for k in holding_keys-target_keys)
        unknown = sorted(target_names[k] for k in target_keys-holding_keys)
        details = []
        if missing:
            details.append("missing targets: " + ", ".join(missing))
        if unknown:
            details.append("unknown targets: " + ", ".join(unknown))
        raise ValueError("Target weights must match all unique holdings exactly (" + "; ".join(details) + ").")
    weight_sum = sum(targets.values(), Decimal("0"))
    if abs(weight_sum-Decimal("100")) > WEIGHT_TOLERANCE:
        raise ValueError("Target weights must sum to 100 percent.")

    rates = _cost_rates(cost_assumptions)
    total = sum((h["value"] for h in holdings.values()), Decimal("0"))
    if total <= 0:
        raise ValueError("Portfolio total market value must be greater than zero.")

    rows, buy_total, sell_total = [], Decimal("0"), Decimal("0")
    buy_cost_total, sell_cost_total, estimated_cost_total = Decimal("0"), Decimal("0"), Decimal("0")
    for key, holding in holdings.items():
        current_value = holding["value"]
        current_weight = current_value/total*Decimal("100")
        target_weight = targets[key]
        target_value = total*target_weight/Decimal("100")
        delta = target_value-current_value
        notional = _round(abs(delta), CENT)
        if notional == 0:
            action, units, trade_value = "HOLD", Decimal("0"), Decimal("0")
        else:
            action = "BUY" if delta > 0 else "SELL"
            units, trade_value = _round(notional/holding["price"], UNIT), notional
        commission = _round(trade_value * rates["commission_bps"] / BPS, CENT)
        slippage = _round(trade_value * rates["slippage_bps"] / BPS, CENT)
        sell_tax = _round(trade_value * rates["sell_tax_bps"] / BPS, CENT) if action == "SELL" else Decimal("0")
        trade_cost = commission + slippage + sell_tax
        estimated_cost_total += trade_cost
        if action == "BUY":
            buy_total += trade_value
            buy_cost_total += trade_cost
        elif action == "SELL":
            sell_total += trade_value
            sell_cost_total += trade_cost
        rows.append({
            "name": holding["name"], "quantity": float(_round(holding["quantity"], UNIT)),
            "current_price": float(_round(holding["price"], UNIT)),
            "current_market_value": float(_round(current_value, CENT)),
            "current_weight_percent": float(_round(current_weight, Decimal("0.0001"))),
            "target_weight_percent": float(_round(target_weight, Decimal("0.0001"))),
            "target_market_value": float(_round(target_value, CENT)),
            "weight_drift_percent": float(_round(current_weight-target_weight, Decimal("0.0001"))),
            "action": action, "indicative_trade_value": float(trade_value),
            "indicative_trade_units": float(units),
            "estimated_commission": float(commission), "estimated_slippage": float(slippage),
            "estimated_sell_tax": float(sell_tax), "estimated_total_cost": float(trade_cost),
        })
    rows.sort(key=lambda r: (-r["current_market_value"], r["name"].casefold()))
    net_cash_outflow = buy_total + buy_cost_total - sell_total + sell_cost_total
    cash_required = max(net_cash_outflow, Decimal("0"))
    cash_released = max(-net_cash_outflow, Decimal("0"))
    return {
        "status": "PLANNED", "total_market_value": float(_round(total, CENT)),
        "target_weight_total_percent": float(_round(weight_sum, Decimal("0.0001"))),
        "buy_notional_total": float(buy_total), "sell_notional_total": float(sell_total),
        "gross_trade_notional": float(buy_total+sell_total), "net_buy_notional": float(buy_total-sell_total),
        "cost_assumptions_bps": {key: float(value) for key, value in rates.items()},
        "estimated_buy_cost_total": float(buy_cost_total), "estimated_sell_cost_total": float(sell_cost_total),
        "estimated_cost_total": float(estimated_cost_total),
        "estimated_net_cash_outflow": float(net_cash_outflow),
        "estimated_cash_required": float(cash_required), "estimated_cash_released": float(cash_released),
        "positions": rows,
        "xai": {
            "method": "current market value versus user-entered target weights; arithmetic uses Decimal",
            "rounding": "notionals and each estimated cost component to cents per position; indicative quantities to 8 decimals",
            "cost_model": "flat user-entered basis-point rates applied to rounded gross trade notional; buy costs add to cash outflow and sell costs reduce proceeds",
            "assumptions": ["All prices and quantities are user supplied.", "Targets apply to the entire supplied portfolio.", "Cash is included only when entered as a holding.", "Duplicate names are aggregated case-insensitively.", "Cost rates are estimates, not exchange, broker or tax schedules."],
            "limitations": ["No order execution.", "Costs are approximate; minimum fees, GST, stamp duty, exchange charges, regulatory fees, actual taxes, liquidity and lot sizes are not modeled.", "Targets are not recommendations.", "Prices may be stale or inaccurate.", "Rounding can leave small buy/sell notional differences."],
        },
        "disclaimer": "Informational rebalancing plan only. Estimated costs are simplified and user supplied; review actual charges, taxes, liquidity, lot sizes and cash constraints before acting.",
    }
